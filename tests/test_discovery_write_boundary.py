import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import auren_discovery, auren_community_discovery


class DiscoveryWriteBoundaryTests(unittest.TestCase):
    def _db(self, root):
        return str(Path(root) / "discovery.sqlite")

    def test_academic_connect_does_not_create_schema(self):
        with tempfile.TemporaryDirectory() as root:
            db = self._db(root)
            con = auren_discovery.connect(db)
            try:
                tables = {row[0] for row in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )}
                self.assertEqual(tables, set())
            finally:
                con.close()

    def test_community_connect_does_not_create_schema(self):
        with tempfile.TemporaryDirectory() as root:
            db = self._db(root)
            con = auren_community_discovery.connect(db)
            try:
                tables = {row[0] for row in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )}
                self.assertEqual(tables, set())
            finally:
                con.close()

    def test_academic_ingestion_denial_precedes_database_mutation(self):
        with tempfile.TemporaryDirectory() as root:
            db = self._db(root)
            args = type("Args", (), {
                "db": db, "provider": "openalex", "query": "test",
                "limit": 2, "timeout": 5
            })()
            with patch.object(auren_discovery, "authorize_action",
                              side_effect=PermissionError("DENY injected")):
                with self.assertRaisesRegex(PermissionError, "DENY injected"):
                    auren_discovery.run(args)
            with sqlite3.connect(db) as con:
                self.assertEqual(con.execute(
                    "SELECT COUNT(*) FROM ingestion_runs"
                ).fetchone()[0], 0)

    def test_community_ingestion_denial_precedes_database_mutation(self):
        with tempfile.TemporaryDirectory() as root:
            db = self._db(root)
            args = type("Args", (), {
                "db": db, "provider": "hackernews", "query": "test",
                "limit": 2, "timeout": 5, "output": ""
            })()
            with patch.object(auren_community_discovery, "authorize_action",
                              side_effect=PermissionError("DENY injected")):
                with self.assertRaisesRegex(PermissionError, "DENY injected"):
                    auren_community_discovery.run(args)
            with sqlite3.connect(db) as con:
                self.assertEqual(con.execute(
                    "SELECT COUNT(*) FROM ingestion_runs"
                ).fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
