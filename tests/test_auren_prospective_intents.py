import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.auren_prospective_intents import ProspectiveIntentRegistry


class ProspectiveIntentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "intents.sqlite"
        self.registry = ProspectiveIntentRegistry(self.path)
        self.now = "2026-11-20T10:00:00Z"

    def state_intent(self, **overrides):
        values = {
            "owner": "test-user", "trigger_type": "STATE", "scope": "synthetic",
            "created_at": self.now, "predicate": {"path": "tasks.0.status", "equals": "OVERDUE"},
        }
        values.update(overrides)
        return self.registry.create_intent(**values)

    def test_time_intent_fires_once(self):
        item = self.registry.create_intent(
            owner="test-user", trigger_type="TIME", scope="synthetic",
            created_at=self.now, scheduled_at="2026-11-20T10:05:00Z",
        )
        early = self.registry.evaluate(evaluation_id="tick-1", now="2026-11-20T10:04:59Z")
        self.assertEqual(early["fired_candidates"], [])
        due = self.registry.evaluate(evaluation_id="tick-2", now="2026-11-20T10:05:00Z")
        self.assertEqual(len(due["fired_candidates"]), 1)
        again = self.registry.evaluate(evaluation_id="tick-3", now="2026-11-20T10:06:00Z")
        self.assertEqual(again["fired_candidates"], [])
        self.assertEqual(self.registry.get_intent(item["intent_id"], now="2026-11-20T10:06:00Z")["status"], "FIRED")

    def test_duplicate_evaluation_is_suppressed(self):
        self.state_intent()
        state = {"tasks": [{"status": "OVERDUE"}]}
        first = self.registry.evaluate(evaluation_id="event-7", now=self.now, state=state)
        second = self.registry.evaluate(evaluation_id="event-7", now=self.now, state=state)
        self.assertEqual(len(first["fired_candidates"]), 1)
        self.assertEqual(second["suppressed"][0]["reason"], "DUPLICATE_EVALUATION")

    def test_cancelled_intent_never_fires(self):
        item = self.state_intent()
        self.registry.cancel_intent(item["intent_id"], actor="user", reason="no longer needed", at=self.now)
        result = self.registry.evaluate(
            evaluation_id="event-cancelled", now=self.now,
            state={"tasks": [{"status": "OVERDUE"}]},
        )
        self.assertEqual(result["fired_candidates"], [])
        self.assertEqual(result["suppressed"][0]["reason"], "CANCELLED")

    def test_expired_intent_never_fires_and_is_audited(self):
        item = self.state_intent(created_at="2026-11-20T09:00:00Z", expires_at="2026-11-20T09:59:59Z")
        result = self.registry.evaluate(
            evaluation_id="event-expired", now=self.now,
            state={"tasks": [{"status": "OVERDUE"}]},
        )
        self.assertEqual(result["fired_candidates"], [])
        self.assertEqual(result["suppressed"][0]["reason"], "EXPIRED")
        self.assertEqual(self.registry.get_intent(item["intent_id"], now=self.now)["status"], "EXPIRED")
        with sqlite3.connect(self.path) as con:
            kinds = [row[0] for row in con.execute(
                "SELECT event_type FROM intent_events WHERE intent_id=? ORDER BY seq",
                (item["intent_id"],),
            )]
        self.assertEqual(kinds, ["EXPIRED"])

    def test_cooldown_limits_repeated_state_fires(self):
        self.state_intent(max_fires=3, cooldown_seconds=60)
        state = {"tasks": [{"status": "OVERDUE"}]}
        first = self.registry.evaluate(evaluation_id="state-1", now=self.now, state=state)
        second = self.registry.evaluate(
            evaluation_id="state-2", now="2026-11-20T10:00:30Z", state=state,
        )
        third = self.registry.evaluate(
            evaluation_id="state-3", now="2026-11-20T10:01:00Z", state=state,
        )
        self.assertEqual(len(first["fired_candidates"]), 1)
        self.assertEqual(second["suppressed"][0]["reason"], "COOLDOWN")
        self.assertEqual(len(third["fired_candidates"]), 1)

    def test_max_fire_budget_is_enforced_and_audited(self):
        item = self.state_intent(max_fires=2)
        state = {"tasks": [{"status": "OVERDUE"}]}
        self.registry.evaluate(evaluation_id="budget-1", now=self.now, state=state)
        second = self.registry.evaluate(
            evaluation_id="budget-2", now="2026-11-20T10:00:01Z", state=state,
        )
        third = self.registry.evaluate(
            evaluation_id="budget-3", now="2026-11-20T10:00:02Z", state=state,
        )
        self.assertEqual(len(second["fired_candidates"]), 1)
        self.assertEqual(third["suppressed"][0]["reason"], "EXHAUSTED")
        readback = self.registry.get_intent(item["intent_id"], now="2026-11-20T10:00:02Z")
        self.assertEqual(readback["fire_count"], 2)
        self.assertEqual(readback["status"], "EXHAUSTED")
        with sqlite3.connect(self.path) as con:
            kinds = [row[0] for row in con.execute(
                "SELECT event_type FROM intent_events WHERE intent_id=? ORDER BY seq",
                (item["intent_id"],),
            )]
        self.assertEqual(kinds, ["FIRED", "FIRED", "EXHAUSTED"])

    def test_irrelevant_state_is_suppressed(self):
        self.state_intent()
        result = self.registry.evaluate(
            evaluation_id="state-irrelevant", now=self.now,
            state={"tasks": [{"status": "OPEN"}]},
        )
        self.assertEqual(result["fired_candidates"], [])
        self.assertEqual(result["suppressed"][0]["reason"], "TRIGGER_NOT_MATCHED")

    def test_missing_evidence_blocks_fire(self):
        self.state_intent(required_evidence=["source:verified"])
        result = self.registry.evaluate(
            evaluation_id="no-evidence", now=self.now,
            state={"tasks": [{"status": "OVERDUE"}]},
        )
        self.assertEqual(result["suppressed"][0]["reason"], "REQUIRED_EVIDENCE_MISSING")
        accepted = self.registry.evaluate(
            evaluation_id="with-evidence", now=self.now,
            state={"tasks": [{"status": "OVERDUE"}]},
            evidence_refs=["source:verified"],
        )
        self.assertEqual(len(accepted["fired_candidates"]), 1)

    def test_permission_is_metadata_not_execution_authority(self):
        self.state_intent(permission_level="EXECUTE_BOUNDED")
        result = self.registry.evaluate(
            evaluation_id="permission-test", now=self.now,
            state={"tasks": [{"status": "OVERDUE"}]},
        )
        self.assertEqual(result["fired_candidates"][0]["response"], "READ_ONLY_CANDIDATE_ONLY")
        self.assertEqual(result["external_actions_executed"], 0)
        self.assertEqual(result["notifications_sent"], 0)

    def test_state_survives_reopen(self):
        item = self.state_intent()
        reopened = ProspectiveIntentRegistry(self.path)
        result = reopened.evaluate(
            evaluation_id="reopened-state", now=self.now,
            state={"tasks": [{"status": "OVERDUE"}]},
        )
        self.assertEqual(result["fired_candidates"][0]["intent_id"], item["intent_id"])

    def test_deduplication_key_rejects_duplicate_intent(self):
        self.state_intent(dedupe_key="same-intent")
        with self.assertRaises(sqlite3.IntegrityError):
            self.state_intent(dedupe_key="same-intent")

    def test_invalid_timezone_and_trigger_shape_rejected(self):
        with self.assertRaises(ValueError):
            self.state_intent(created_at="2026-11-20T10:00:00")
        with self.assertRaises(ValueError):
            self.registry.create_intent(
                owner="test-user", trigger_type="TIME", scope="synthetic",
                created_at=self.now, scheduled_at=self.now, max_fires=2,
            )
        with self.assertRaises(ValueError):
            self.registry.create_intent(
                owner="test-user", trigger_type="STATE", scope="synthetic",
                created_at=self.now, predicate={"path": "", "equals": "x"},
            )

    def test_corrupt_database_fails_closed(self):
        self.path.write_bytes(b"not a sqlite database")
        with self.assertRaises(sqlite3.DatabaseError):
            ProspectiveIntentRegistry(self.path)

    def test_cancellation_is_audited(self):
        item = self.state_intent()
        self.registry.cancel_intent(item["intent_id"], actor="user", reason="cancel", at=self.now)
        with sqlite3.connect(self.path) as con:
            kinds = [row[0] for row in con.execute(
                "SELECT event_type FROM intent_events WHERE intent_id=? ORDER BY seq",
                (item["intent_id"],),
            )]
        self.assertEqual(kinds, ["CANCELLED"])

    def test_readback_reports_fire_count_and_status(self):
        item = self.state_intent()
        self.registry.evaluate(
            evaluation_id="fire-once", now=self.now,
            state={"tasks": [{"status": "OVERDUE"}]},
        )
        readback = self.registry.get_intent(item["intent_id"], now=self.now)
        self.assertEqual(readback["fire_count"], 1)
        self.assertEqual(readback["status"], "FIRED")


if __name__ == "__main__":
    unittest.main()
