import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.ag_knowledge_adapter import KnowledgeAdapter, KnowledgeAdapterError
from tools.ag_experience_extractor import extract_candidates

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")


class KnowledgeAdapterTests(unittest.TestCase):
    def make_db(self, path):
        with sqlite3.connect(path) as con:
            con.executescript(SCHEMA)

    def test_read_only_snapshot_and_query_only_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "knowledge.sqlite"
            self.make_db(path)
            with sqlite3.connect(path) as con:
                con.execute("INSERT INTO memory_items(memory_id,memory_type,title,body) VALUES('m1','PROCEDURAL','Retry safely','Use bounded retries')")
                con.execute("INSERT INTO tasks(task_id,title,status,checkpoint,next_action) VALUES('t1','Test failure recovery','FAILED','step-2','inspect error')")
            with KnowledgeAdapter(path) as adapter:
                data = adapter.read_experiences()
                self.assertEqual(len(data["memories"]), 1)
                self.assertEqual(data["tasks"][0]["status"], "FAILED")
                with self.assertRaises(sqlite3.OperationalError):
                    adapter.connection.execute("DELETE FROM memory_items WHERE memory_id='m1'")
            with sqlite3.connect(path) as con:
                self.assertEqual(con.execute("SELECT COUNT(*) FROM memory_items").fetchone()[0], 1)

    def test_missing_database_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(KnowledgeAdapterError):
                KnowledgeAdapter(Path(tmp) / "missing.sqlite")

    def test_schema_drift_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "drift.sqlite"
            with sqlite3.connect(path) as con:
                con.execute("CREATE TABLE schema_migrations(version INTEGER, description TEXT)")
                con.execute("INSERT INTO schema_migrations VALUES(3,'partial')")
            with self.assertRaises(KnowledgeAdapterError):
                KnowledgeAdapter(path)

    def test_invalid_limit_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "knowledge.sqlite"
            self.make_db(path)
            with KnowledgeAdapter(path) as adapter:
                with self.assertRaises(ValueError):
                    adapter.read_experiences(0)


class ExperienceExtractorTests(unittest.TestCase):
    def test_extracts_only_reviewable_candidates_and_never_promotes(self):
        snapshot = {
            "memories": [
                {"memory_id": "p1", "memory_type": "PROCEDURAL", "title": "Safe retry",
                 "body": "Retry only transient errors, at most twice.", "scope": "network",
                 "confidence": 0.8, "valid_from": None, "valid_until": None, "updated_at": "2026-11-20"},
                {"memory_id": "n1", "memory_type": "NEGATIVE", "title": "Unsafe pattern",
                 "body": "Do not replay non-idempotent writes.", "scope": "execution",
                 "confidence": 0.9, "valid_from": None, "valid_until": None, "updated_at": "2026-11-20"},
                {"memory_id": "s1", "memory_type": "SEMANTIC", "title": "Fact",
                 "body": "A fact, not a procedure.", "scope": "", "confidence": 1.0},
            ],
            "tasks": [
                {"task_id": "t1", "title": "Recovery test", "status": "FAILED",
                 "checkpoint": "step 2", "next_action": "inspect timeout", "updated_at": "2026-11-20"},
            ],
            "decisions": [
                {"decision_id": "d1", "subject": "Keep adapter read-only", "decision": "KEEP",
                 "rationale": "Prevent accidental mutation.", "evidence_refs": "test-1", "created_at": "2026-11-20"}
            ],
            "evaluations": [], "change_events": [], "adjudications": []
        }
        candidates = extract_candidates(snapshot)
        self.assertEqual(len(candidates), 4)
        self.assertEqual({x["candidate_status"] for x in candidates}, {"UNVERIFIED"})
        self.assertTrue(all(x["review_required"] for x in candidates))
        self.assertTrue(all(x["promotion_authorized"] is False for x in candidates))
        self.assertEqual({x["lesson_kind"] for x in candidates}, {
            "PROCEDURE_CANDIDATE", "FAILURE_CONSTRAINT_CANDIDATE",
            "FAILURE_EPISODE_CANDIDATE", "DECISION_PATTERN_CANDIDATE"
        })
        self.assertEqual(len({x["candidate_id"] for x in candidates}), len(candidates))

    def test_empty_and_irrelevant_records_do_not_create_candidates(self):
        self.assertEqual(extract_candidates({
            "memories": [{"memory_id": "x", "memory_type": "PROCEDURAL", "title": "Empty", "body": " "}],
            "tasks": [{"task_id": "r", "status": "RUNNING", "title": "Active"}],
            "decisions": [{"decision_id": "d", "rationale": ""}],
        }), [])


if __name__ == "__main__":
    unittest.main()
