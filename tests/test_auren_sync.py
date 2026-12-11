import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from tools.auren_sync import (
    acknowledge, claim_batch, compute_retry_available_at, defer_event, enqueue_event,
    get_receipt, make_event, receive_event, verify_sync_state, payload_hash,
    enqueue_domain_event, register_event_targets, claim_target_batch,
    acknowledge_target, defer_target_event, verify_target_deliveries,
    replay_quarantined_gaps,
)


SCHEMA = """
CREATE TABLE sync_outbox(
 event_id TEXT PRIMARY KEY,event_type TEXT NOT NULL,schema_version INTEGER NOT NULL,
 aggregate_type TEXT NOT NULL,aggregate_id TEXT NOT NULL,aggregate_version INTEGER NOT NULL,
 event_json TEXT NOT NULL,payload_sha256 TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('PENDING','IN_FLIGHT','RETRY_WAIT','ACKNOWLEDGED','QUARANTINED')),
 attempts INTEGER NOT NULL DEFAULT 0,available_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 target_id TEXT,lease_token TEXT,lease_until TEXT,acknowledged_at TEXT,receiver_receipt_json TEXT,receiver_receipt_sha256 TEXT,last_error TEXT NOT NULL DEFAULT '',
 UNIQUE(aggregate_type,aggregate_id,aggregate_version)
);
CREATE TABLE sync_inbox(
 consumer_id TEXT NOT NULL,event_id TEXT NOT NULL,payload_sha256 TEXT NOT NULL,event_json TEXT NOT NULL,
 received_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(consumer_id,event_id)
);
CREATE TABLE sync_receipts(
 consumer_id TEXT NOT NULL,event_id TEXT NOT NULL,payload_sha256 TEXT NOT NULL,
 outcome TEXT NOT NULL CHECK(outcome='APPLIED'),
 committed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(consumer_id,event_id)
);
CREATE TABLE sync_quarantine(
 quarantine_id INTEGER PRIMARY KEY,consumer_id TEXT NOT NULL,event_id TEXT NOT NULL,
 payload_sha256 TEXT NOT NULL,event_json TEXT NOT NULL,reason TEXT NOT NULL,
 quarantined_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 UNIQUE(consumer_id,event_id,payload_sha256)
);
CREATE TABLE sync_aggregate_versions(
 aggregate_type TEXT NOT NULL,aggregate_id TEXT NOT NULL,
 last_version INTEGER NOT NULL CHECK(last_version>=1),
 PRIMARY KEY(aggregate_type,aggregate_id)
);
CREATE TABLE sync_aggregate_cursors(
 consumer_id TEXT NOT NULL,aggregate_type TEXT NOT NULL,aggregate_id TEXT NOT NULL,
 last_version INTEGER NOT NULL CHECK(last_version>=1),last_event_id TEXT NOT NULL,
 updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(consumer_id,aggregate_type,aggregate_id)
);
CREATE TABLE effects(event_id TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE sync_outbox_deliveries(
 event_id TEXT NOT NULL,target_id TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'PENDING',
 attempts INTEGER NOT NULL DEFAULT 0,
 available_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 lease_token TEXT,lease_until TEXT,acknowledged_at TEXT,
 receiver_receipt_json TEXT,receiver_receipt_sha256 TEXT,last_error TEXT NOT NULL DEFAULT '',
 PRIMARY KEY(event_id,target_id)
);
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

    def test_domain_event_requires_active_domain_transaction(self):
        with self.assertRaisesRegex(RuntimeError, "active domain transaction"):
            enqueue_domain_event(
                self.source, event_type="CLAIM_UPSERT",
                aggregate_type="claim", aggregate_id="clm-1",
                payload={"claim_id": "clm-1", "claim_text": "test"})

    def test_domain_event_versions_increment_and_rollback_together(self):
        self.source.execute("CREATE TABLE domain_rows(id TEXT PRIMARY KEY, body TEXT NOT NULL)")
        with self.source:
            self.source.execute("INSERT INTO domain_rows VALUES('clm-1','v1')")
            first_id = enqueue_domain_event(
                self.source, event_type="CLAIM_UPSERT",
                aggregate_type="claim", aggregate_id="clm-1",
                payload={"claim_id": "clm-1", "claim_text": "v1"})
        first = self.source.execute(
            "SELECT aggregate_version FROM sync_outbox WHERE event_id=?", (first_id,)).fetchone()[0]
        self.assertEqual(first, 1)
        with self.assertRaises(RuntimeError):
            with self.source:
                self.source.execute("UPDATE domain_rows SET body='v2' WHERE id='clm-1'")
                second_id = enqueue_domain_event(
                    self.source, event_type="CLAIM_UPSERT",
                    aggregate_type="claim", aggregate_id="clm-1",
                    payload={"claim_id": "clm-1", "claim_text": "v2"})
                raise RuntimeError("simulated rollback")
        self.assertEqual(self.source.execute("SELECT body FROM domain_rows").fetchone()[0], "v1")
        self.assertEqual(self.source.execute("SELECT COUNT(*) FROM sync_outbox").fetchone()[0], 1)
        self.assertEqual(self.source.execute(
            "SELECT last_version FROM sync_aggregate_versions WHERE aggregate_type='claim' AND aggregate_id='clm-1'"
        ).fetchone()[0], 1)
        with self.source:
            self.source.execute("UPDATE domain_rows SET body='v2' WHERE id='clm-1'")
            second_id = enqueue_domain_event(
                self.source, event_type="CLAIM_UPSERT",
                aggregate_type="claim", aggregate_id="clm-1",
                payload={"claim_id": "clm-1", "claim_text": "v2"})
        second = self.source.execute(
            "SELECT aggregate_version FROM sync_outbox WHERE event_id=?", (second_id,)).fetchone()[0]
        self.assertEqual(second, 2)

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

    def test_sync_schema_is_additive_and_idempotent_over_core_v5(self):
        root = Path(__file__).resolve().parents[1]
        core_schema = (root / "database" / "schema.sql").read_text(encoding="utf-8")
        sync_schema = (root / "database" / "sync_schema.sql").read_text(encoding="utf-8")
        con = sqlite3.connect(":memory:")
        try:
            con.execute("PRAGMA foreign_keys=ON")
            con.executescript(core_schema)
            core_version_before = con.execute(
                "SELECT MAX(version) FROM schema_migrations"
            ).fetchone()[0]
            self.assertEqual(core_version_before, 5)

            con.executescript(sync_schema)
            sync_version = con.execute(
                "SELECT MAX(version) FROM sync_schema_migrations"
            ).fetchone()[0]
            self.assertEqual(sync_version, 4)

            core_tables_before = {
                row[0] for row in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' "
                    "AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'sync_%'"
                )
            }
            sync_tables_before = {
                row[0] for row in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'sync_%'"
                )
            }

            # Reapplying the isolated extension must be safe and must not
            # silently advance or mutate the core schema migration ledger.
            con.executescript(sync_schema)
            self.assertEqual(
                con.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0],
                core_version_before,
            )
            self.assertEqual(
                con.execute("SELECT MAX(version) FROM sync_schema_migrations").fetchone()[0],
                sync_version,
            )
            self.assertEqual(
                {row[0] for row in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' "
                    "AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'sync_%'"
                )},
                core_tables_before,
            )
            self.assertEqual(
                {row[0] for row in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'sync_%'"
                )},
                sync_tables_before,
            )
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
        finally:
            con.close()

    def test_sync_schema_migrates_as_isolated_extension(self):
        schema = Path(__file__).resolve().parents[1] / "database" / "sync_schema.sql"
        con = sqlite3.connect(":memory:")
        try:
            con.executescript(schema.read_text(encoding="utf-8"))
            version = con.execute("SELECT MAX(version) FROM sync_schema_migrations").fetchone()[0]
            self.assertEqual(version, 4)
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertTrue({"sync_outbox", "sync_inbox", "sync_receipts",
                             "sync_quarantine", "sync_aggregate_cursors",
                             "sync_aggregate_versions", "sync_outbox_deliveries"} <= tables)
        finally:
            con.close()

    def test_claimed_event_can_be_received_with_lease_metadata(self):
        enqueue_event(self.source, self.event)
        self.source.commit()
        claimed = claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z")[0]
        result = receive_event(self.target, claimed, consumer_id="replica-A", apply=lambda conn, body: None)
        self.assertEqual(result["status"], "ACCEPTED")

    def test_legacy_claim_cannot_steal_registered_fanout_event(self):
        enqueue_event(self.source, self.event)
        register_event_targets(self.source, event_id="evt-1",
                               target_ids=["replica-A", "replica-B"])
        self.source.commit()

        # The legacy single-target queue must not race or consume an event
        # already assigned to the independent per-target delivery ledger.
        self.assertEqual(
            claim_batch(self.source, target_id="legacy-target",
                        now="2099-11-17T00:00:00Z"),
            [],
        )
        claimed = claim_target_batch(
            self.source, target_id="replica-A", now="2099-11-17T00:00:00Z")
        self.assertEqual([event["event_id"] for event in claimed], ["evt-1"])
        sibling = self.source.execute(
            "SELECT status FROM sync_outbox_deliveries "
            "WHERE event_id='evt-1' AND target_id='replica-B'"
        ).fetchone()
        self.assertEqual(sibling["status"], "PENDING")

    def test_domain_event_registers_targets_in_same_transaction(self):
        self.source.execute("BEGIN IMMEDIATE")
        event_id = enqueue_domain_event(
            self.source, event_type="CLAIM_UPSERT",
            aggregate_type="claim", aggregate_id="clm-fanout",
            payload={"claim_id": "clm-fanout", "claim_text": "v1"},
            target_ids=["replica-A", "replica-B"],
        )
        rows = self.source.execute(
            "SELECT target_id,status FROM sync_outbox_deliveries "
            "WHERE event_id=? ORDER BY target_id", (event_id,)
        ).fetchall()
        self.assertEqual(
            [(row["target_id"], row["status"]) for row in rows],
            [("replica-A", "PENDING"), ("replica-B", "PENDING")],
        )
        self.source.commit()
        self.assertEqual(
            self.source.execute(
                "SELECT COUNT(*) FROM sync_outbox WHERE event_id=?", (event_id,)
            ).fetchone()[0],
            1,
        )

    def test_claim_batch_creates_lease(self):
        enqueue_event(self.source, self.event)
        self.source.commit()
        claimed = claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z")
        self.assertEqual(len(claimed), 1)
        row = self.source.execute("SELECT status,attempts,target_id FROM sync_outbox").fetchone()
        self.assertEqual(tuple(row), ("IN_FLIGHT", 1, "replica-A"))

    def test_new_event_requires_apply_before_receipt(self):
        with self.assertRaises(ValueError):
            receive_event(self.target, self.event, consumer_id="replica-A")
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_inbox").fetchone()[0], 0)
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_receipts").fetchone()[0], 0)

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
        receive_event(self.target, self.event, consumer_id="replica-A", apply=lambda conn, body: None)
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
        self.source.commit()
        claimed = claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z")
        with self.assertRaises(ValueError):
            get_receipt(self.target, consumer_id="replica-A", event_id="evt-1",
                        lease_token=claimed[0]["lease_token"])

    def test_ack_after_receiver_receipt(self):
        enqueue_event(self.source, self.event)
        self.source.commit()
        claimed = claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z")
        receive_event(self.target, claimed[0], consumer_id="replica-A", apply=lambda conn, body: None)
        receipt = get_receipt(self.target, consumer_id="replica-A", event_id="evt-1",
                              lease_token=claimed[0]["lease_token"])
        self.assertEqual(receipt["outcome"], "APPLIED")
        acknowledge(self.source, receipt=receipt, now="2099-11-17T00:00:30Z")
        acknowledge(self.source, receipt=receipt, now="2099-11-17T00:00:30Z")
        row = self.source.execute(
            "SELECT acknowledged_at,receiver_receipt_json FROM sync_outbox WHERE event_id='evt-1'"
        ).fetchone()
        stored_receipt = json.loads(row["receiver_receipt_json"])
        self.assertEqual(row["acknowledged_at"], "2099-11-17T00:00:30.000000Z")
        self.assertNotEqual(row["acknowledged_at"], stored_receipt["committed_at"])
        self.assertEqual(verify_sync_state(self.source), [])
        self.assertEqual(self.source.execute("SELECT status FROM sync_outbox").fetchone()[0], "ACKNOWLEDGED")
        self.assertEqual(verify_sync_state(self.source), [])

    def test_stale_receipt_cannot_acknowledge_reclaimed_lease(self):
        enqueue_event(self.source, self.event)
        self.source.commit()
        first = claim_batch(self.source, target_id="replica-A",
                            now="2099-11-17T00:00:00Z", lease_seconds=1)[0]
        receive_event(self.target, first, consumer_id="replica-A",
                      apply=lambda conn, body: conn.execute(
                          "INSERT INTO effects VALUES(?,?)", (body["event_id"], "done")))
        stale_receipt = get_receipt(
            self.target, consumer_id="replica-A", event_id="evt-1",
            lease_token=first["lease_token"])
        second = claim_batch(self.source, target_id="replica-A",
                             now="2099-11-17T00:00:02Z", lease_seconds=60)[0]
        self.assertNotEqual(first["lease_token"], second["lease_token"])
        duplicate = receive_event(self.target, second, consumer_id="replica-A",
                                  apply=lambda conn, body: self.fail("duplicate event reapplied"))
        self.assertEqual(duplicate["status"], "DUPLICATE")
        with self.assertRaisesRegex(ValueError, "stale receipt"):
            acknowledge(self.source, receipt=stale_receipt,
                        now="2099-11-17T00:00:03Z")
        current_receipt = get_receipt(
            self.target, consumer_id="replica-A", event_id="evt-1",
            lease_token=second["lease_token"])
        acknowledge(self.source, receipt=current_receipt,
                    now="2099-11-17T00:00:03Z")
        self.assertEqual(
            self.source.execute("SELECT status FROM sync_outbox WHERE event_id='evt-1'").fetchone()[0],
            "ACKNOWLEDGED")
        self.assertEqual(
            self.target.execute("SELECT COUNT(*) FROM effects WHERE event_id='evt-1'").fetchone()[0],
            1)

    def test_ack_rejects_expired_lease_even_before_reclaim(self):
        enqueue_event(self.source, self.event)
        self.source.commit()
        claimed = claim_batch(self.source, target_id="replica-A",
                              now="2099-11-17T00:00:00Z", lease_seconds=1)[0]
        receive_event(self.target, claimed, consumer_id="replica-A",
                      apply=lambda conn, body: None)
        receipt = get_receipt(
            self.target, consumer_id="replica-A", event_id="evt-1",
            lease_token=claimed["lease_token"])
        with self.assertRaisesRegex(ValueError, "expired delivery lease"):
            acknowledge(self.source, receipt=receipt, now="2099-11-17T00:00:02Z")
        self.assertEqual(
            self.source.execute("SELECT status FROM sync_outbox WHERE event_id='evt-1'").fetchone()[0],
            "IN_FLIGHT")

    def test_receiver_rejects_malformed_aggregate_version_even_with_valid_hash(self):
        malformed = dict(self.event)
        malformed["aggregate_version"] = "2"
        body = {k: v for k, v in malformed.items() if k != "payload_sha256"}
        malformed["payload_sha256"] = payload_hash(body)
        with self.assertRaisesRegex(ValueError, "aggregate_version must be a positive integer"):
            receive_event(self.target, malformed, consumer_id="replica-A",
                          apply=lambda conn, event: self.fail("malformed event must not apply"))
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_inbox").fetchone()[0], 0)
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_aggregate_cursors").fetchone()[0], 0)

    def test_receiver_rejects_gap_then_accepts_replay_after_predecessor(self):
        second = make_event(
            event_id="evt-2", event_type="CLAIM_UPDATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-1", aggregate_version=2,
            payload={"claim_text": "updated"}, recorded_at="2099-11-17T00:00:01Z",
        )
        gap = receive_event(self.target, second, consumer_id="replica-A",
                            apply=lambda conn, body: conn.execute(
                                "INSERT INTO effects VALUES(?,?)", (body["event_id"], "done")))
        self.assertEqual(gap["status"], "GAP")
        self.assertEqual(gap["expected_version"], "1")
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_inbox").fetchone()[0], 0)
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_receipts").fetchone()[0], 0)

        first = receive_event(self.target, self.event, consumer_id="replica-A",
                              apply=lambda conn, body: conn.execute(
                                  "INSERT INTO effects VALUES(?,?)", (body["event_id"], "done")))
        self.assertEqual(first["status"], "ACCEPTED")
        replay = receive_event(self.target, second, consumer_id="replica-A",
                               apply=lambda conn, body: conn.execute(
                                   "INSERT INTO effects VALUES(?,?)", (body["event_id"], "done")))
        self.assertEqual(replay["status"], "ACCEPTED")
        cursor = self.target.execute(
            """SELECT last_version,last_event_id FROM sync_aggregate_cursors
               WHERE consumer_id='replica-A' AND aggregate_type='claim' AND aggregate_id='clm-1'"""
        ).fetchone()
        self.assertEqual(tuple(cursor), (2, "evt-2"))
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM effects").fetchone()[0], 2)
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_quarantine").fetchone()[0], 1)
        self.assertEqual(verify_sync_state(self.target), [])

    def test_receiver_quarantines_stale_aggregate_version(self):
        receive_event(self.target, self.event, consumer_id="replica-A",
                      apply=lambda conn, body: None)
        stale = make_event(
            event_id="evt-old", event_type="CLAIM_CREATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-1", aggregate_version=1,
            payload={"claim_text": "older competing event"},
            recorded_at="2099-11-16T00:00:00Z",
        )
        result = receive_event(self.target, stale, consumer_id="replica-A",
                               apply=lambda conn, body: self.fail("stale event must not apply"))
        self.assertEqual(result["status"], "STALE")
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_inbox").fetchone()[0], 1)
        self.assertEqual(self.target.execute("SELECT COUNT(*) FROM sync_receipts").fetchone()[0], 1)

    def test_existing_inbox_without_receipt_is_quarantined(self):
        receive_event(self.target, self.event, consumer_id="replica-A", apply=lambda conn, body: None)
        self.target.execute("DELETE FROM sync_receipts WHERE consumer_id='replica-A' AND event_id='evt-1'")
        result = receive_event(self.target, self.event, consumer_id="replica-A")
        self.assertEqual(result["status"], "QUARANTINED")

    def test_sync_audit_detects_aggregate_cursor_mismatch(self):
        receive_event(self.target, self.event, consumer_id="replica-A",
                      apply=lambda conn, body: None)
        self.target.execute(
            """UPDATE sync_aggregate_cursors SET last_version=9
               WHERE consumer_id='replica-A' AND aggregate_type='claim' AND aggregate_id='clm-1'"""
        )
        errors = verify_sync_state(self.target)
        self.assertIn("aggregate_cursor_event_mismatch", [e["reason"] for e in errors])

    def test_sync_audit_detects_outbox_payload_tampering(self):
        enqueue_event(self.source, self.event)
        self.source.execute("UPDATE sync_outbox SET event_json='{}' WHERE event_id='evt-1'")
        errors = verify_sync_state(self.source)
        self.assertIn("outbox_payload_hash_mismatch", [e["reason"] for e in errors])

    def test_sync_audit_detects_missing_receipt(self):
        receive_event(self.target, self.event, consumer_id="replica-A", apply=lambda conn, body: None)
        self.target.execute("DELETE FROM sync_receipts WHERE consumer_id='replica-A' AND event_id='evt-1'")
        errors = verify_sync_state(self.target)
        self.assertIn("inbox_receipt_missing_or_mismatched", [e["reason"] for e in errors])

    def test_retry_backoff_uses_capped_exponential_full_jitter(self):
        first = compute_retry_available_at(
            attempt=1, now="2099-11-17T00:00:00Z",
            base_delay_seconds=2, max_delay_seconds=10, random_value=0.5)
        third = compute_retry_available_at(
            attempt=3, now="2099-11-17T00:00:00Z",
            base_delay_seconds=2, max_delay_seconds=10, random_value=0.5)
        capped = compute_retry_available_at(
            attempt=8, now="2099-11-17T00:00:00Z",
            base_delay_seconds=2, max_delay_seconds=10, random_value=0.5)
        self.assertEqual(first, "2099-11-17T00:00:01.000000Z")
        self.assertEqual(third, "2099-11-17T00:00:04.000000Z")
        self.assertEqual(capped, "2099-11-17T00:00:05.000000Z")

    def test_retry_after_is_a_minimum_for_seconds_and_http_date(self):
        seconds = compute_retry_available_at(
            attempt=1, now="2099-11-17T00:00:00Z",
            base_delay_seconds=1, max_delay_seconds=10,
            retry_after="20", random_value=0.5)
        http_date = compute_retry_available_at(
            attempt=1, now="2099-11-17T00:00:00Z",
            base_delay_seconds=1, max_delay_seconds=10,
            retry_after="Tue, 17 Nov 2099 00:00:30 GMT", random_value=0.5)
        self.assertEqual(seconds, "2099-11-17T00:00:20.000000Z")
        self.assertEqual(http_date, "2099-11-17T00:00:30.000000Z")

    def test_defer_event_schedules_retry_and_rejects_stale_lease(self):
        enqueue_event(self.source, self.event)
        self.source.commit()
        first = claim_batch(self.source, target_id="replica-A",
                            now="2099-11-17T00:00:00Z", lease_seconds=1)[0]
        second = claim_batch(self.source, target_id="replica-A",
                             now="2099-11-17T00:00:02Z", lease_seconds=60)[0]
        with self.assertRaisesRegex(ValueError, "active, unexpired lease"):
            defer_event(self.source, event_id="evt-1", lease_token=first["lease_token"],
                        error="late worker", now="2099-11-17T00:00:03Z")
        status = defer_event(
            self.source, event_id="evt-1", lease_token=second["lease_token"],
            error="temporary error", base_delay_seconds=2, max_delay_seconds=20,
            random_value=0.5, now="2099-11-17T00:00:03Z")
        self.assertEqual(status, "RETRY_WAIT")
        available = self.source.execute(
            "SELECT available_at FROM sync_outbox WHERE event_id='evt-1'").fetchone()[0]
        self.assertEqual(available, "2099-11-17T00:00:05.000000Z")

    def test_retry_after_validation_rejects_invalid_values(self):
        with self.assertRaises(ValueError):
            compute_retry_available_at(attempt=0, now="2099-11-17T00:00:00Z")
        with self.assertRaises(ValueError):
            compute_retry_available_at(
                attempt=1, now="2099-11-17T00:00:00Z", retry_after="not-a-date")

    def test_retry_budget_quarantines_after_limit(self):
        enqueue_event(self.source, self.event)
        self.source.commit()
        first = claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z")[0]
        status = defer_event(self.source, event_id="evt-1", lease_token=first["lease_token"], error="network down", max_attempts=1)
        self.assertEqual(status, "QUARANTINED")
        self.assertEqual(self.source.execute("SELECT status FROM sync_outbox").fetchone()[0], "QUARANTINED")

    def test_expired_lease_can_be_retried(self):
        enqueue_event(self.source, self.event)
        self.source.commit()
        claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:00Z", lease_seconds=1)
        claimed = claim_batch(self.source, target_id="replica-A", now="2099-11-17T00:00:02Z")
        self.assertEqual(len(claimed), 1)
        self.assertEqual(claimed[0]["event_id"], "evt-1")
        self.assertEqual(self.source.execute("SELECT attempts FROM sync_outbox").fetchone()[0], 2)

    def test_claim_batch_serializes_aggregate_versions(self):
        second = make_event(
            event_id="evt-2", event_type="CLAIM_UPDATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-1", aggregate_version=2,
            payload={"claim_text": "updated"}, recorded_at="2099-11-17T00:00:01Z",
        )
        enqueue_event(self.source, self.event)
        enqueue_event(self.source, second)
        self.source.commit()
        first_claim = claim_batch(self.source, target_id="replica-A", limit=10,
                                  now="2099-11-17T00:00:00Z")
        self.assertEqual([e["event_id"] for e in first_claim], ["evt-1"])
        self.source.execute(
            "UPDATE sync_outbox SET status='ACKNOWLEDGED',lease_token=NULL,lease_until=NULL WHERE event_id='evt-1'"
        )
        self.source.commit()
        second_claim = claim_batch(self.source, target_id="replica-A", limit=10,
                                   now="2099-11-17T00:00:02Z")
        self.assertEqual([e["event_id"] for e in second_claim], ["evt-2"])

    def test_two_connections_cannot_claim_the_same_event(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = str(Path(directory) / "race.sqlite3")
            setup = sqlite3.connect(db_path)
            setup.row_factory = sqlite3.Row
            setup.executescript(SCHEMA)
            enqueue_event(setup, self.event)
            setup.commit()
            setup.close()
            barrier = threading.Barrier(2)
            results, errors = [], []

            def worker(target):
                conn = sqlite3.connect(db_path, timeout=10)
                conn.row_factory = sqlite3.Row
                try:
                    barrier.wait(timeout=5)
                    results.append(claim_batch(conn, target_id=target, now="2099-11-17T00:00:00Z"))
                except Exception as exc:
                    errors.append(exc)
                finally:
                    conn.close()

            a = threading.Thread(target=worker, args=("replica-A",))
            b = threading.Thread(target=worker, args=("replica-B",))
            a.start(); b.start(); a.join(15); b.join(15)
            self.assertFalse(a.is_alive() or b.is_alive(), "claim workers did not finish")
            self.assertEqual(errors, [])
            claimed_ids = [event["event_id"] for batch in results for event in batch]
            self.assertEqual(claimed_ids, ["evt-1"])
            check = sqlite3.connect(db_path)
            try:
                row = check.execute("SELECT status,attempts FROM sync_outbox WHERE event_id='evt-1'").fetchone()
                self.assertEqual(tuple(row), ("IN_FLIGHT", 1))
            finally:
                check.close()


    def _apply_and_ack_target(self, claimed):
        received = receive_event(
            self.target, claimed, consumer_id=claimed["target_id"],
            apply=lambda conn, body: conn.execute(
                "INSERT OR IGNORE INTO effects(event_id,value) VALUES(?,?)",
                (body["event_id"], body["payload"]["claim_text"])))
        self.assertEqual(received["status"], "ACCEPTED")
        receipt = get_receipt(
            self.target, consumer_id=claimed["target_id"],
            event_id=claimed["event_id"], lease_token=claimed["lease_token"])
        acknowledge_target(self.source, receipt=receipt,
                           now="2099-11-17T00:00:10Z")

    def test_multi_target_ack_is_independent(self):
        enqueue_event(self.source, self.event)
        register_event_targets(self.source, event_id="evt-1",
                               target_ids=["replica-A", "replica-B"])
        self.source.commit()
        a = claim_target_batch(self.source, target_id="replica-A",
                               now="2099-11-17T00:00:00Z")[0]
        b = claim_target_batch(self.source, target_id="replica-B",
                               now="2099-11-17T00:00:00Z")[0]
        self._apply_and_ack_target(a)
        rows = self.source.execute(
            "SELECT target_id,status FROM sync_outbox_deliveries ORDER BY target_id").fetchall()
        self.assertEqual([(r["target_id"], r["status"]) for r in rows],
                         [("replica-A", "ACKNOWLEDGED"), ("replica-B", "IN_FLIGHT")])
        self._apply_and_ack_target(b)
        self.assertEqual(verify_target_deliveries(self.source), [])

    def test_retry_of_one_target_does_not_change_other_target(self):
        enqueue_event(self.source, self.event)
        register_event_targets(self.source, event_id="evt-1",
                               target_ids=["replica-A", "replica-B"])
        self.source.commit()
        a = claim_target_batch(self.source, target_id="replica-A",
                               now="2099-11-17T00:00:00Z")[0]
        claim_target_batch(self.source, target_id="replica-B",
                           now="2099-11-17T00:00:00Z")
        status = defer_target_event(
            self.source, event_id="evt-1", target_id="replica-A",
            lease_token=a["lease_token"], error="temporary",
            now="2099-11-17T00:00:01Z", random_value=0.5)
        self.assertEqual(status, "RETRY_WAIT")
        rows = self.source.execute(
            "SELECT target_id,status,attempts FROM sync_outbox_deliveries ORDER BY target_id").fetchall()
        self.assertEqual([(r["target_id"], r["status"], r["attempts"]) for r in rows],
                         [("replica-A", "RETRY_WAIT", 1), ("replica-B", "IN_FLIGHT", 1)])

    def test_target_aggregate_order_is_independent(self):
        second = make_event(
            event_id="evt-2", event_type="CLAIM_UPDATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-1", aggregate_version=2,
            payload={"claim_text": "updated"}, recorded_at="2099-11-17T00:00:01Z")
        enqueue_event(self.source, self.event)
        enqueue_event(self.source, second)
        for event_id in ("evt-1", "evt-2"):
            register_event_targets(self.source, event_id=event_id,
                                   target_ids=["replica-A", "replica-B"])
        self.source.commit()
        for target in ("replica-A", "replica-B"):
            claimed = claim_target_batch(self.source, target_id=target,
                                          limit=10, now="2099-11-17T00:00:00Z")
            self.assertEqual([e["event_id"] for e in claimed], ["evt-1"])
        for target in ("replica-A", "replica-B"):
            row = self.source.execute(
                "SELECT * FROM sync_outbox_deliveries WHERE event_id='evt-1' AND target_id=?",
                (target,)).fetchone()
            receipt = {
                "consumer_id": target, "event_id": "evt-1",
                "payload_sha256": self.event["payload_sha256"],
                "outcome": "APPLIED", "committed_at": "2099-11-17T00:00:05Z",
                "lease_token": row["lease_token"]}
            acknowledge_target(self.source, receipt=receipt, now="2099-11-17T00:00:06Z")
        for target in ("replica-A", "replica-B"):
            claimed = claim_target_batch(self.source, target_id=target,
                                          limit=10, now="2099-11-17T00:00:07Z")
            self.assertEqual([e["event_id"] for e in claimed], ["evt-2"])

    def test_expired_target_lease_rejects_old_ack(self):
        enqueue_event(self.source, self.event)
        register_event_targets(self.source, event_id="evt-1", target_ids=["replica-A"])
        self.source.commit()
        first = claim_target_batch(self.source, target_id="replica-A",
                                   lease_seconds=1, now="2099-11-17T00:00:00Z")[0]
        second = claim_target_batch(self.source, target_id="replica-A",
                                    now="2099-11-17T00:00:02Z")[0]
        stale_receipt = {
            "consumer_id": "replica-A", "event_id": "evt-1",
            "payload_sha256": self.event["payload_sha256"],
            "outcome": "APPLIED", "committed_at": "2099-11-17T00:00:01Z",
            "lease_token": first["lease_token"]}
        with self.assertRaisesRegex(ValueError, "stale receipt"):
            acknowledge_target(self.source, receipt=stale_receipt,
                               now="2099-11-17T00:00:03Z")
        self.assertNotEqual(first["lease_token"], second["lease_token"])


    def test_quarantined_gap_replays_missing_predecessors_in_order(self):
        first = make_event(
            event_id="evt-replay-1", event_type="CLAIM_CREATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-replay", aggregate_version=1,
            payload={"claim_text": "first"}, recorded_at="2099-11-17T00:00:00Z")
        second = make_event(
            event_id="evt-replay-2", event_type="CLAIM_UPDATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-replay", aggregate_version=2,
            payload={"claim_text": "second"}, recorded_at="2099-11-17T00:00:01Z")

        gap = receive_event(
            self.target, second, consumer_id="replica-A",
            apply=lambda conn, body: conn.execute(
                "INSERT INTO effects(event_id,value) VALUES(?,?)",
                (body["event_id"], body["payload"]["claim_text"])))
        self.assertEqual(gap["status"], "GAP")
        self.assertEqual(self.target.execute(
            "SELECT COUNT(*) FROM sync_receipts").fetchone()[0], 0)

        fetched = []
        def fetch_event(aggregate_type, aggregate_id, version):
            fetched.append((aggregate_type, aggregate_id, version))
            return first if version == 1 else None

        def apply(conn, body):
            conn.execute(
                "INSERT INTO effects(event_id,value) VALUES(?,?)",
                (body["event_id"], body["payload"]["claim_text"]))

        results = replay_quarantined_gaps(
            self.target, consumer_id="replica-A", apply=apply,
            fetch_event=fetch_event, max_events=5)

        self.assertEqual(fetched, [("claim", "clm-replay", 1)])
        self.assertEqual(results[0]["status"], "ACCEPTED")
        self.assertEqual(results[0]["replayed_events"], 1)
        self.assertEqual(self.target.execute(
            "SELECT last_version FROM sync_aggregate_cursors "
            "WHERE consumer_id='replica-A' AND aggregate_type='claim' "
            "AND aggregate_id='clm-replay'").fetchone()[0], 2)
        self.assertEqual(
            [tuple(row) for row in self.target.execute(
                "SELECT event_id,value FROM effects ORDER BY rowid").fetchall()],
            [("evt-replay-1", "first"), ("evt-replay-2", "second")])
        self.assertEqual(self.target.execute(
            "SELECT COUNT(*) FROM sync_receipts").fetchone()[0], 2)

    def test_quarantined_gap_remains_blocked_when_predecessor_missing(self):
        second = make_event(
            event_id="evt-replay-blocked", event_type="CLAIM_UPDATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-blocked", aggregate_version=2,
            payload={"claim_text": "second"}, recorded_at="2099-11-17T00:00:01Z")
        receive_event(
            self.target, second, consumer_id="replica-A",
            apply=lambda conn, body: None)

        results = replay_quarantined_gaps(
            self.target, consumer_id="replica-A", apply=lambda conn, body: None,
            fetch_event=lambda aggregate_type, aggregate_id, version: None,
            max_events=5)

        self.assertEqual(results[0]["status"], "BLOCKED")
        self.assertEqual(results[0]["expected_version"], 1)
        self.assertEqual(self.target.execute(
            "SELECT COUNT(*) FROM sync_receipts").fetchone()[0], 0)


    def test_gap_replay_rejects_predecessor_from_wrong_aggregate(self):
        gap = make_event(
            event_id="evt-gap-wrong", event_type="CLAIM_UPDATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-expected", aggregate_version=2,
            payload={"claim_text": "gap"}, recorded_at="2099-11-17T00:00:01Z")
        receive_event(self.target, gap, consumer_id="replica-A", apply=lambda conn, body: None)
        wrong = make_event(
            event_id="evt-wrong-aggregate", event_type="CLAIM_CREATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-other", aggregate_version=1,
            payload={"claim_text": "wrong"}, recorded_at="2099-11-17T00:00:00Z")
        with self.assertRaisesRegex(ValueError, "does not match requested"):
            replay_quarantined_gaps(
                self.target, consumer_id="replica-A", apply=lambda conn, body: None,
                fetch_event=lambda aggregate_type, aggregate_id, version: wrong,
                max_events=5)
        self.assertEqual(self.target.execute(
            "SELECT COUNT(*) FROM sync_receipts").fetchone()[0], 0)

    def test_gap_replay_rejects_predecessor_hash_tampering(self):
        gap = make_event(
            event_id="evt-gap-hash", event_type="CLAIM_UPDATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-hash", aggregate_version=2,
            payload={"claim_text": "gap"}, recorded_at="2099-11-17T00:00:01Z")
        receive_event(self.target, gap, consumer_id="replica-A", apply=lambda conn, body: None)
        predecessor = make_event(
            event_id="evt-hash-predecessor", event_type="CLAIM_CREATED", schema_version=1,
            aggregate_type="claim", aggregate_id="clm-hash", aggregate_version=1,
            payload={"claim_text": "first"}, recorded_at="2099-11-17T00:00:00Z")
        predecessor["payload"]["claim_text"] = "tampered"
        with self.assertRaisesRegex(ValueError, "payload hash mismatch"):
            replay_quarantined_gaps(
                self.target, consumer_id="replica-A", apply=lambda conn, body: None,
                fetch_event=lambda aggregate_type, aggregate_id, version: predecessor,
                max_events=5)
        self.assertEqual(self.target.execute(
            "SELECT COUNT(*) FROM sync_receipts").fetchone()[0], 0)

    def test_gap_replay_event_limit_is_resumable(self):
        events = [
            make_event(
                event_id=f"evt-limit-{version}",
                event_type="CLAIM_CREATED" if version == 1 else "CLAIM_UPDATED",
                schema_version=1, aggregate_type="claim", aggregate_id="clm-limit",
                aggregate_version=version, payload={"version": version},
                recorded_at=f"2099-11-17T00:00:0{version}Z")
            for version in (1, 2, 3)
        ]
        receive_event(self.target, events[2], consumer_id="replica-A", apply=lambda conn, body: None)
        def fetch(aggregate_type, aggregate_id, version):
            return events[version - 1] if 1 <= version <= 2 else None
        first = replay_quarantined_gaps(
            self.target, consumer_id="replica-A", apply=lambda conn, body: None,
            fetch_event=fetch, max_events=1)
        self.assertEqual(first[0]["status"], "LIMIT_REACHED")
        self.assertEqual(self.target.execute(
            "SELECT last_version FROM sync_aggregate_cursors "
            "WHERE consumer_id='replica-A' AND aggregate_type='claim' "
            "AND aggregate_id='clm-limit'").fetchone()[0], 1)
        second = replay_quarantined_gaps(
            self.target, consumer_id="replica-A", apply=lambda conn, body: None,
            fetch_event=fetch, max_events=2)
        self.assertEqual(second[0]["status"], "ACCEPTED")
        self.assertEqual(self.target.execute(
            "SELECT last_version FROM sync_aggregate_cursors "
            "WHERE consumer_id='replica-A' AND aggregate_type='claim' "
            "AND aggregate_id='clm-limit'").fetchone()[0], 3)


    def test_target_retry_exhaustion_quarantines_only_that_destination(self):
        enqueue_event(self.source, self.event)
        register_event_targets(self.source, event_id="evt-1", target_ids=["replica-A", "replica-B"])
        self.source.commit()
        claimed = claim_target_batch(
            self.source, target_id="replica-A", now="2099-11-17T00:00:00Z"
        )[0]
        status = defer_target_event(
            self.source, event_id="evt-1", target_id="replica-A",
            lease_token=claimed["lease_token"], error="permanent test failure",
            max_attempts=1, now="2099-11-17T00:00:01Z", random_value=0.5,
        )
        self.assertEqual(status, "QUARANTINED")
        rows = self.source.execute(
            "SELECT target_id,status FROM sync_outbox_deliveries ORDER BY target_id"
        ).fetchall()
        self.assertEqual(
            [(r["target_id"], r["status"]) for r in rows],
            [("replica-A", "QUARANTINED"), ("replica-B", "PENDING")],
        )

    def test_target_ack_rejects_forged_payload_digest(self):
        enqueue_event(self.source, self.event)
        register_event_targets(self.source, event_id="evt-1", target_ids=["replica-A"])
        self.source.commit()
        claimed = claim_target_batch(
            self.source, target_id="replica-A", now="2099-11-17T00:00:00Z"
        )[0]
        forged = {
            "consumer_id": "replica-A", "event_id": "evt-1",
            "payload_sha256": "0" * 64, "outcome": "APPLIED",
            "committed_at": "2099-11-17T00:00:01Z",
            "lease_token": claimed["lease_token"],
        }
        with self.assertRaisesRegex(ValueError, "payload does not match"):
            acknowledge_target(self.source, receipt=forged, now="2099-11-17T00:00:02Z")
        status = self.source.execute(
            "SELECT status FROM sync_outbox_deliveries WHERE event_id='evt-1' AND target_id='replica-A'"
        ).fetchone()[0]
        self.assertEqual(status, "IN_FLIGHT")



if __name__ == "__main__":
    unittest.main()
