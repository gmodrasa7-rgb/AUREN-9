import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.auren_memory_recovery import recover

ROOT = Path(__file__).resolve().parents[1]


class MemoryRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "memory.sqlite"
        con = sqlite3.connect(self.db)
        con.execute("PRAGMA foreign_keys=ON")
        con.executescript((ROOT / "database" / "schema.sql").read_text(encoding="utf-8"))
        con.execute(
            "INSERT INTO memory_items(memory_id,memory_type,title,body,scope,confidence) "
            "VALUES(?,?,?,?,?,?)",
            ("m1", "SEMANTIC", "AUREN GEAR canonical definition",
             "AG means AUREN GEAR; community-driven research and verified learning.",
             "AUREN project", 1.0),
        )
        con.execute(
            "INSERT INTO claims(claim_id,claim_text,epistemic_status,scope) "
            "VALUES(?,?,?,?)",
            ("c1", "Memory retrieval must precede repeated clarification.",
             "HYPOTHESIS", "conversation continuity"),
        )
        con.execute(
            "INSERT INTO sources(source_id,canonical_url,title,abstract_or_summary) "
            "VALUES(?,?,?,?)",
            ("s1", "https://example.org/memory", "Memory retrieval study",
             "AUREN GEAR memory retrieval benchmark"),
        )
        con.execute(
            "INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) "
            "VALUES(?,?,?,?,?,?)",
            ("e1", "c1", "s1", "SUPPORTS", "section 2", "retrieval-first"),
        )
        con.execute(
            "INSERT INTO decisions(decision_id,subject,decision,rationale,evidence_refs) "
            "VALUES(?,?,?,?,?)",
            ("d1", "AUREN GEAR context decision", "KEEP",
             "Preserve the existing recovery path.", "e1"),
        )
        con.execute(
            "INSERT INTO tasks(task_id,title,status,checkpoint,next_action) "
            "VALUES(?,?,?,?,?)",
            ("t1", "AUREN GEAR context recovery task", "RUNNING",
             "Cross-category retrieval audit", "Recover context after reboot"),
        )
        con.commit()
        con.close()

    def tearDown(self):
        self.temp.cleanup()

    def test_recovers_memory_and_marks_missing_provenance(self):
        result = recover(self.db, "AUREN GEAR")
        self.assertEqual(result["mode"], "read_only")
        self.assertGreaterEqual(result["result_count"], 1)
        memory = next(x for x in result["results"] if x["entity_type"] == "memory")
        self.assertEqual(memory["metadata"]["memory_type"], "SEMANTIC")
        self.assertIn("no source/session pointer", memory["provenance_warning"])

    def test_claim_retrieval_includes_linked_evidence(self):
        result = recover(self.db, "repeated clarification")
        claim = next(x for x in result["results"] if x["entity_type"] == "claim")
        self.assertEqual(claim["metadata"]["epistemic_status"], "HYPOTHESIS")
        self.assertEqual(claim["evidence"][0]["source_id"], "s1")

    def test_unindexed_decisions_and_tasks_are_returned_with_fts_hits(self):
        result = recover(self.db, "AUREN GEAR", limit=10)
        kinds = {item["entity_type"] for item in result["results"]}
        self.assertIn("memory", kinds)
        self.assertIn("decision", kinds)
        self.assertIn("task", kinds)
        decision = next(x for x in result["results"] if x["entity_type"] == "decision")
        task = next(x for x in result["results"] if x["entity_type"] == "task")
        self.assertEqual(decision["retrieval_method"], "bounded_like")
        self.assertEqual(task["retrieval_method"], "bounded_like")

    def test_like_fallback_matches_terms_regardless_of_order(self):
        result = recover(self.db, "context AUREN", limit=10)
        task = next(x for x in result["results"] if x["entity_type"] == "task")
        self.assertEqual(task["entity_id"], "t1")

    def test_searches_task_next_action(self):
        result = recover(self.db, "context reboot", limit=10)
        task = next(x for x in result["results"] if x["entity_type"] == "task")
        self.assertEqual(task["entity_id"], "t1")
        self.assertIn("Recover context after reboot", task["next_action"])

    def test_searches_decision_evidence_refs(self):
        result = recover(self.db, "e1", limit=10)
        decision = next(x for x in result["results"] if x["entity_type"] == "decision")
        self.assertEqual(decision["entity_id"], "d1")
        self.assertEqual(decision["evidence_refs"], "e1")

    def test_does_not_modify_database(self):
        before = self.db.read_bytes()
        recover(self.db, "AUREN GEAR")
        after = self.db.read_bytes()
        self.assertEqual(before, after)

    def test_rejects_empty_query_and_invalid_limit(self):
        with self.assertRaises(ValueError):
            recover(self.db, " ")
        with self.assertRaises(ValueError):
            recover(self.db, "memory", 0)


if __name__ == "__main__":
    unittest.main()
