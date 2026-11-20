import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "auren_kb.py"


class SourceDeduplicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "sources.sqlite"
        result = subprocess.run(
            [sys.executable, str(CLI), "init", "--db", str(self.db)],
            cwd=ROOT, text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def tearDown(self):
        self.temp.cleanup()

    def add_source(self, url, doi=None, title="Test source"):
        command = [sys.executable, str(CLI), "add-source", "--db", str(self.db),
                   "--url", url, "--title", title]
        if doi is not None:
            command.extend(["--doi", doi])
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def test_same_doi_different_url_returns_existing_source(self):
        first = self.add_source("https://publisher.example/paper", "10.1234/ABC", "Original")
        second = self.add_source("https://doi.org/10.1234/abc", "10.1234/abc", "Duplicate")
        self.assertTrue(first["created"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(second["duplicate_by"], "doi")
        self.assertEqual(first["source_id"], second["source_id"])
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 1)

    def test_same_url_is_idempotent(self):
        first = self.add_source("https://publisher.example/same", "10.1234/same")
        second = self.add_source("https://publisher.example/same", "10.1234/same")
        self.assertTrue(first["created"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(second["duplicate_by"], "canonical_url")
        self.assertEqual(first["source_id"], second["source_id"])

    def test_doi_conflict_is_reported_without_overwriting_existing_source(self):
        first = self.add_source("https://publisher.example/conflict", "10.1234/old")
        second = self.add_source("https://publisher.example/conflict", "10.1234/new")
        self.assertTrue(second["duplicate"])
        self.assertTrue(second["doi_conflict"])
        self.assertEqual(first["doi"], second["doi"])
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
