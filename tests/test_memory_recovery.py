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
