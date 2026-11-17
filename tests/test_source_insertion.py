import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SourceInsertionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "auren.sqlite"
        with sqlite3.connect(self.db) as con:
            con.executescript((ROOT / "database" / "schema.sql").read_text(encoding="utf-8"))

    def tearDown(self):
        self.temp.cleanup()

    def add_source(self, url, title, doi=None):
        command = [
            sys.executable,
            str(ROOT / "tools" / "auren_kb.py"),
            "add-source",
            "--db",
            str(self.db),
            "--url",
            url,
            "--title",
            title,
        ]
        if doi is not None:
            command.extend(["--doi", doi])
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    def test_duplicate_doi_with_different_url_returns_existing_source(self):
        first = self.add_source("https://publisher.example/article-a", "Original title", "10.1234/Example")
        second = self.add_source("https://repository.example/record-a", "Alternate title", "10.1234/example")

        self.assertEqual(first["source_id"], second["source_id"])
        self.assertFalse(first["duplicate"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(second["canonical_url"], "https://publisher.example/article-a")
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 1)

    def test_duplicate_canonical_url_without_doi_returns_existing_source(self):
        first = self.add_source("https://publisher.example/article-b", "Original title")
        second = self.add_source("https://publisher.example/article-b", "Changed title")

        self.assertEqual(first["source_id"], second["source_id"])
        self.assertFalse(first["duplicate"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(second["title"], "Original title")
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 1)

    def test_new_doi_source_is_inserted(self):
        result = self.add_source("https://doi.org/10.1234/new", "New source", "10.1234/new")

        self.assertFalse(result["duplicate"])
        self.assertEqual(result["doi"], "10.1234/new")
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
