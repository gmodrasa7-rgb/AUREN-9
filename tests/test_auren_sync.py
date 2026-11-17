import json
import sqlite3
import unittest
from pathlib import Path

from tools.auren_sync import (
    acknowledge, claim_batch, defer_event, enqueue_event, make_event,
    receive_event, verify_sync_state,
)


SCHEMA = """
CREATE TABLE sync_outbox(
 event_id TEXT PRIMARY KEY,event_type TEXT NOT NULL,schema_version INTEGER NOT NULL,
 aggregate_type TEXT NOT NULL,aggregate_id TEXT NOT NULL,aggregate_version INTEGER NOT NULL,
 event_json TEXT NOT NULL,payload_sha256 TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('PENDING','IN_FLIGHT','RETRY_WAIT','ACKNOWLEDGED','QUARANTINED')),
 attempts INTEGER NOT NULL DEFAULT 0,available_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 target_id TEXT,lease_token TEXT,lease_until TEXT,acknowledged_at TEXT,last_error TEXT NOT NULL DEFAULT '',
 UNIQUE(aggregate_type,aggregate_id,aggregate_version)
);
CREATE TABLE sync_inbox(
 consumer_id TEXT NOT NULL,event_id TEXT NOT NULL,payload_sha256 TEXT NOT NULL,event_json TEXT NOT NULL,
 received_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(consumer_id,event_id)
);
CREATE TABLE sync_receipts(
 consumer_id TEXT NOT NULL,event_id TEXT NOT NULL,payload_sha256 TEXT NOT NULL,
 outcome TEXT NOT NULL CHECK(outcome='COMMITTED'),
 committed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(consumer_id,event_id)
);
CREATE TABLE sync_quarantine(
 quarantine_id INTEGER PRIMARY KEY,consumer_id TEXT NOT NULL,event_id TEXT NOT NULL,
 payload_sha256 TEXT NOT NULL,event_json TEXT NOT NULL,reason TEXT NOT NULL,
 quarantined_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 UNIQUE(consumer_id,event_id,payload_sha256)
);
CREATE TABLE effects(event_id TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.source = sqlite3.connect(":memory:")
        self.source.row_factory = sqlite3.Row
        self.source.executescript(SCHEMA)
        self.target = sqlite3.connect(":memory:")
        self.target.row_factory = sqlite3.Row
        self.target.executescript(SCHEMA)
        self.event = make_event(
            event_id="evt-1", event_type="CLAIM_CREATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-1", aggregate_version=1,
            payload={"claim_text": "example"}, recorded_at="2099-11-17T00:00:00Z",
        )

    def tearDown(self):
        self.source.close()
        self.target.close()

    def test_enqueue_is_idempotent_for_same_event(self):
        self.assertEqual(enqueue_event(self.source, self.event), "evt-1")
        self.assertEqual(enqueue_event(self.source, self.event), "evt-1")
        self.assertEqual(self.source.execute("SELECT COUNT(*) FROM sync_outbox").fetchone()[0], 1)

    def test_event_id_reuse_with_changed_payload_is_rejected(self):
        enqueue_event(self.source, self.event)
        altered = make_event(
            event_id="evt-1", event_type="CLAIM_CREATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-1", aggregate_version=1,
            payload={"claim_text": "changed"}, recorded_at="2099-11-17T00:00:00Z",
        )
        with self.assertRaises(ValueError):
            enqueue_event(self.source, altered)

    def test_payload_tampering_is_rejected(self):
        altered = dict(self.event)
        altered["payload"] = {"claim_text": "tampered"}
        with self.assertRaises(ValueError):
            enqueue_event(self.source, altered)

    def test_domain_change_and_outbox_can_rollback_together(self):
        self.source.execute("CREATE TABLE domain_rows(id TEXT PRIMARY KEY)")
        with self.assertRaises(RuntimeError):
            with self.source:
                self.source.execute("INSERT INTO domain_rows VALUES('x')")
                enqueue_event(self.source, self.event)
                raise RuntimeError("simulated crash before commit")
        self.assertEqual(self.source.execute("SELECT COUNT(*) FROM domain_rows").fetchone()[0], 0)
        self.assertEqual(self.source.execute("SELECT COUNT(*) FROM sync_outbox").fetchone()[0], 0)

    def test_repository_schema_migrates_to_v10(self):
        schema = Path(__file__).resolve().parents[1] / "database" / "schema.sql"
        con = sqlite3.connect(":memory:")
        try:
            con.executescript(schema.read_text(encoding="utf-8"))
            version = con.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
            self.assertEqual(version, 10)
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertTrue({"sync_outbox", "sync_inbox", "sync_receipts", "sync_quarantine"} <= tables)
        finally:
            con.close()

    def test_claimed_event_can_be_received_with_lease_metadata(self):
        enqueue_event(self.source, self.event)
        claimed = claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z")[0]
        result = receive_event(self.target, claimed, consumer_id="replica-A")
        self.assertEqual(result["status"], "ACCEPTED")

    def test_claim_batch_creates_lease(self):
        enqueue_event(self.source, self.event)
        claimed = claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z")
        self.assertEqual(len(claimed), 1)
        row = self.source.execute("SELECT status,attempts,target_id FROM sync_outbox").fetchone()
        self.assertEqual(tuple(row), ("IN_FLIGHT", 1, "replica-A"))

    def test_receiver_duplicate_does_not_repeat_effect(self):
        calls = []
        def apply(conn, body):
            calls.append(body["event_id"])
            conn.execute("INSERT INTO effects VALUES(?,?)", (body["event_id"], "done"))
        first = receive_event(self.target, self.event, consumer_id="replica-A", apply=apply)
        second = receive_event(self.target, self.event, consumer_id="replica-A", apply=apply)
        self.assertEqual(first["status"], "ACCEPTED")
        self.assertEqual(second["status"], "DUPLICATE")
        self.assertEqual(calls, ["evt-1"])
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM effects").fetchone()[0], 1)

    def test_same_event_id_different_hash_is_quarantined(self):
        receive_event(self.target, self.event, consumer_id="replica-A")
        altered = make_event(
            event_id="evt-1", event_type="CLAIM_CREATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-1", aggregate_version=1,
            payload={"claim_text": "different"}, recorded_at="2099-11-17T00:00:00Z",
        )
        result = receive_event(self.target, altered, consumer_id="replica-A")
        self.assertEqual(result["status"], "QUARANTINED")
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_quarantine").fetchone()[0], 1)

    def test_failed_domain_effect_rolls_back_inbox_and_receipt(self):
        def fail(conn, body):
            conn.execute("INSERT INTO effects VALUES(?,?)", (body["event_id"], "partial"))
            raise RuntimeError("simulated apply failure")
        with self.assertRaises(RuntimeError):
            receive_event(self.target, self.event, consumer_id="replica-A", apply=fail)
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_inbox").fetchone()[0], 0)
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_receipts").fetchone()[0], 0)
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM effects").fetchone()[0], 0)

    def test_ack_requires_matching_durable_receipt(self):
        enqueue_event(self.source, self.event)
        claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z")
        with self.assertRaises(ValueError):
            acknowledge(self.source, event_id="evt-1", payload_sha256=self.event["payload_sha256"], consumer_id="replica-A")

    def test_ack_after_receiver_receipt(self):
        enqueue_event(self.source, self.event)
        claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z")
        receive_event(self.target, self.event, consumer_id="replica-A")
        # A receipt must be handed back to the sender; copy only the durable receipt.
        self.source.execute(
            "INSERT INTO sync_receipts(consumer_id,event_id,payload_sha256,outcome) VALUES(?,?,?,'COMMITTED')",
            ("replica-A", "evt-1", self.event["payload_sha256"]),
        )
        acknowledge(self.source, event_id="evt-1", payload_sha256=self.event["payload_sha256"], consumer_id="replica-A")
        acknowledge(self.source, event_id="evt-1", payload_sha256=self.event["payload_sha256"], consumer_id="replica-A")
        self.assertEqual(self.source.execute("SELECT status FROM sync_outbox").fetchone()[0], "ACKNOWLEDGED")

    def test_existing_inbox_without_receipt_is_quarantined(self):
        receive_event(self.target, self.event, consumer_id="replica-A")
        self.target.execute("DELETE FROM sync_receipts WHERE consumer_id='replica-A' AND event_id='evt-1'")
        result = receive_event(self.target, self.event, consumer_id="replica-A")
        self.assertEqual(result["status"], "QUARANTINED")

    def test_sync_audit_detects_outbox_payload_tampering(self):
        enqueue_event(self.source, self.event)
        self.source.execute("UPDATE sync_outbox SET event_json='{}' WHERE event_id='evt-1'")
        errors = verify_sync_state(self.source)
        self.assertIn("outbox_payload_hash_mismatch", [e["reason"] for e in errors])

    def test_sync_audit_detects_missing_receipt(self):
        receive_event(self.target, self.event, consumer_id="replica-A")
        self.target.execute("DELETE FROM sync_receipts WHERE consumer_id='replica-A' AND event_id='evt-1'")
        errors = verify_sync_state(self.target)
        self.assertIn("inbox_receipt_missing_or_mismatched", [e["reason"] for e in errors])

    def test_retry_budget_quarantines_after_limit(self):
        enqueue_event(self.source, self.event)
        first = claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z")[0]
        status = defer_event(self.source, event_id="evt-1", lease_token=first["lease_token"], error="network down", max_attempts=1)
        self.assertEqual(status, "QUARANTINED")
        self.assertEqual(self.source.execute("SELECT status FROM sync_outbox").fetchone()[0], "QUARANTINED")

    def test_expired_lease_can_be_retried(self):
        enqueue_event(self.source, self.event)
        claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z", lease_seconds=1)
        claimed = claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:02Z")
        self.assertEqual(len(claimed), 1)
        self.assertEqual(claimed[0]["event_id"], "evt-1")
        self.assertEqual(self.source.execute("SELECT attempts FROM sync_outbox").fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
