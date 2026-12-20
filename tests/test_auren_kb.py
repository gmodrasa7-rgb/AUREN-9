import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "auren_kb.py"


class KnowledgeBaseRegressionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "auren.sqlite"
        self.run_cli("init")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        result = subprocess.run(
            [sys.executable, str(CLI), *args, "--db", str(self.db)],
            cwd=ROOT, text=True, capture_output=True
        )
        if result.returncode:
            self.fail(f"CLI failed ({result.returncode}): {result.stderr}\n{result.stdout}")
        return result.stdout.strip()

    def test_same_doi_different_url_returns_existing_source(self):
        first = json.loads(self.run_cli(
            "add-source", "--url", "https://publisher.example/paper",
            "--title", "Original title", "--doi", "10.1234/ABC"
        ))
        second = json.loads(self.run_cli(
            "add-source", "--url", "https://doi.org/10.1234/abc",
            "--title", "Duplicate title", "--doi", "10.1234/abc"
        ))
        self.assertTrue(first["created"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(first["source_id"], second["source_id"])
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 1)

    def test_multiple_excerpts_from_one_source_do_not_inflate_support(self):
        source = json.loads(self.run_cli(
            "add-source", "--url", "https://publisher.example/one",
            "--title", "One source"
        ))
        claim = json.loads(self.run_cli(
            "add-claim", "--text", "A testable claim", "--status", "HYPOTHESIS"
        ))
        for locator in ("page 1", "page 2"):
            self.run_cli(
                "add-evidence", "--claim", claim["claim_id"],
                "--source", source["source_id"], "--direction", "SUPPORTS",
                "--locator", locator, "--summary", "Supporting excerpt"
            )
        result = json.loads(self.run_cli("adjudicate", "--claim", claim["claim_id"]))
        self.assertEqual(result["support"], 1)
        self.assertEqual(result["active_evidence"], 2)
        self.assertTrue(any("distinct active sources" in x for x in result["limitations"]))
        with sqlite3.connect(self.db) as con:
            row = con.execute(
                "SELECT support_count,evidence_count FROM adjudications WHERE adjudication_id=?",
                (result["adjudication_id"],)
            ).fetchone()
        self.assertEqual(row, (1, 2))

    def test_integrity_check_reports_clean_database(self):
        output = json.loads(self.run_cli("check"))
        self.assertEqual(output["integrity_check"], "ok")
        self.assertEqual(output["foreign_key_violations"], [])


if __name__ == "__main__":
    unittest.main()
