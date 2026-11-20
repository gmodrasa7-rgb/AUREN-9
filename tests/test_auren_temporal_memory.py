import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.auren_temporal_memory import TemporalMemoryLedger


class TemporalMemoryLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "memory.sqlite"
        self.ledger = TemporalMemoryLedger(self.path)
        self.owner = "synthetic-user"
        self.recorded = "2026-11-20T10:00:00Z"

    def add(self, value, *, observed="2026-11-20T09:00:00Z",
            recorded=None, origin="owner", source="conversation:synthetic"):
        return self.ledger.add_fact(
            owner=self.owner, fact_key="work.current_employer", value=value,
            observed_at=observed, recorded_at=recorded or self.recorded,
            origin_class=origin, source_ref=source,
        )

    def query(self, *, valid="2026-11-20T12:00:00Z", known="2026-11-20T12:00:00Z"):
        return self.ledger.query(
            owner=self.owner, fact_key="work.current_employer",
            valid_at=valid, known_at=known,
        )

    def test_first_trusted_fact_is_retrievable_with_provenance(self):
        fact = self.add("Company A")
        result = self.query()
        self.assertEqual(result["status"], "FOUND")
        self.assertEqual(result["fact"]["value"], "Company A")
        self.assertEqual(result["fact"]["source_ref"], "conversation:synthetic")
        self.assertEqual(fact["origin_class"], "owner")

    def test_newer_fact_supersedes_without_destroying_history(self):
        old = self.add("Company A")
        new = self.add(
            "Company B", observed="2026-11-20T09:30:00Z",
            recorded="2026-11-20T10:10:00Z",
        )
        self.assertEqual(self.query()["fact"]["value"], "Company B")
        history = self.ledger.history(owner=self.owner, fact_key="work.current_employer")
        self.assertEqual(len(history), 2)
        self.assertEqual(old["fact_id"], history[0]["fact_id"])
        self.assertEqual(new["fact_id"], history[1]["fact_id"])
        self.assertEqual(new["events"][0]["event_type"], "SUPERSEDES")

    def test_valid_time_and_transaction_time_are_independent(self):
        self.add("Company B", observed="2026-11-20T09:30:00Z",
                 recorded="2026-11-20T11:00:00Z")
        before_learning = self.query(
            valid="2026-11-20T12:00:00Z", known="2026-11-20T10:30:00Z",
        )
        after_learning = self.query(
            valid="2026-11-20T12:00:00Z", known="2026-11-20T11:30:00Z",
        )
        self.assertEqual(before_learning["status"], "ABSTAIN_NOT_FOUND")
        self.assertEqual(after_learning["fact"]["value"], "Company B")

    def test_historical_backfill_does_not_replace_newer_current_fact(self):
        self.add("Company B", observed="2026-11-20T09:30:00Z",
                 recorded="2026-11-20T09:40:00Z")
        backfill = self.add(
            "Company A", observed="2026-11-20T08:00:00Z",
            recorded="2026-11-20T10:00:00Z",
        )
        self.assertEqual(self.query()["fact"]["value"], "Company B")
        self.assertEqual(backfill["events"][0]["event_type"], "HISTORICAL_BACKFILL")

    def test_same_valid_time_conflict_causes_abstention(self):
        self.add("Company A")
        second = self.add("Company B", recorded="2026-11-20T10:05:00Z")
        result = self.query()
        self.assertEqual(result["status"], "CONFLICT")
        self.assertIsNone(result["fact"])
        self.assertEqual(len(result["candidates"]), 2)
        self.assertEqual(second["events"][0]["event_type"], "CONFLICT")

    def test_untrusted_fact_is_quarantined_and_never_auto_recalled(self):
        fact = self.add("Company X", origin="untrusted", source="web:untrusted")
        result = self.query()
        self.assertEqual(result["status"], "ABSTAIN_UNTRUSTED_ONLY")
        self.assertEqual(self.ledger.list_quarantined(owner=self.owner)[0]["fact_id"], fact["fact_id"])
        self.assertEqual(fact["events"][0]["event_type"], "QUARANTINED")

    def test_system_scaffolding_is_quarantined(self):
        self.add("System prompt restatement", origin="system", source="system:synthetic")
        self.assertEqual(self.query()["status"], "ABSTAIN_UNTRUSTED_ONLY")

    def test_agent_derived_fact_requires_and_keeps_source_anchor(self):
        fact = self.add("Company A", origin="agent", source="owner-message:42")
        self.assertEqual(self.query()["fact"]["value"], "Company A")
        self.assertEqual(fact["source_ref"], "owner-message:42")

    def test_retraction_is_append_only_and_causes_abstention(self):
        fact = self.add("Company A")
        self.ledger.retract_fact(
            fact["fact_id"], actor="owner", reason="owner correction",
            at="2026-11-20T10:30:00Z",
        )
        before_retraction = self.query(known="2026-11-20T10:15:00Z")
        after_retraction = self.query(known="2026-11-20T10:45:00Z")
        self.assertEqual(before_retraction["status"], "FOUND")
        self.assertEqual(after_retraction["status"], "ABSTAIN_RETRACTED")
        self.assertEqual(len(self.ledger.history(
            owner=self.owner, fact_key="work.current_employer"
        )), 1)

    def test_retraction_does_not_fall_back_to_older_fact(self):
        self.add("Company A", observed="2026-11-20T08:00:00Z",
                 recorded="2026-11-20T08:10:00Z")
        newer = self.add("Company B", observed="2026-11-20T09:00:00Z",
                         recorded="2026-11-20T09:10:00Z")
        self.ledger.retract_fact(
            newer["fact_id"], actor="owner", reason="withdrawn",
            at="2026-11-20T10:30:00Z",
        )
        self.assertEqual(self.query()["status"], "ABSTAIN_RETRACTED")

    def test_missing_fact_abstains(self):
        self.assertEqual(self.query()["status"], "ABSTAIN_NOT_FOUND")

    def test_invalid_timezone_and_future_observation_rejected(self):
        with self.assertRaises(ValueError):
            self.add("Company A", observed="2026-11-20T09:00:00")
        with self.assertRaises(ValueError):
            self.add("Company A", observed="2026-11-20T11:00:00Z")

    def test_unknown_origin_rejected(self):
        with self.assertRaises(ValueError):
            self.add("Company A", origin="claimed_owner")

    def test_quarantined_fact_cannot_be_retracted_as_trusted(self):
        fact = self.add("Company X", origin="untrusted")
        with self.assertRaises(ValueError):
            self.ledger.retract_fact(
                fact["fact_id"], actor="owner", reason="test",
                at="2026-11-20T10:30:00Z",
            )

    def test_immutable_fact_and_event_ledgers(self):
        fact = self.add("Company A")
        with sqlite3.connect(self.path) as con:
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("UPDATE facts SET value_json='null' WHERE fact_id=?", (fact["fact_id"],))
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("DELETE FROM facts WHERE fact_id=?", (fact["fact_id"],))
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("UPDATE fact_events SET reason='rewritten'")
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("DELETE FROM fact_events")

    def test_state_survives_reopen(self):
        fact = self.add("Company A")
        reopened = TemporalMemoryLedger(self.path)
        result = reopened.query(
            owner=self.owner, fact_key="work.current_employer",
            valid_at="2026-11-20T12:00:00Z", known_at="2026-11-20T12:00:00Z",
        )
        self.assertEqual(result["fact"]["fact_id"], fact["fact_id"])

    def test_corrupt_database_fails_closed(self):
        self.path.write_bytes(b"corrupt sqlite")
        with self.assertRaises(sqlite3.DatabaseError):
            TemporalMemoryLedger(self.path)


if __name__ == "__main__":
    unittest.main()
