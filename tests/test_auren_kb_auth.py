import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools import auren_kb


class KnowledgeBaseAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "kb.sqlite")

    def tearDown(self):
        self.tmp.cleanup()

    def test_connect_has_no_implicit_schema_write(self):
        with auren_kb.connect(self.db) as conn:
            tables = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
        self.assertEqual(tables, set())

    def test_init_explicitly_creates_core_and_sync_schema(self):
        from argparse import Namespace
        auren_kb.init_db(Namespace(db=self.db))
        with auren_kb.connect(self.db) as conn:
            tables = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
        self.assertIn("claims", tables)
        self.assertIn("sync_outbox", tables)

    def test_write_capability_denies_unknown_action(self):
        conn = sqlite3.connect(":memory:")
        try:
            with self.assertRaisesRegex(PermissionError, "allowlist"):
                auren_kb.authorize_kb_write(
                    conn, "shell.root", "host", {"command": "no"}
                )
        finally:
            conn.close()

    def test_allowed_write_capability_is_checked_before_mutation(self):
        conn = sqlite3.connect(":memory:")
        try:
            conn.execute("CREATE TABLE claims(value TEXT)")
            with patch.object(auren_kb, "authorize_action",
                              side_effect=PermissionError("DENY injected")):
                with self.assertRaisesRegex(PermissionError, "DENY injected"):
                    auren_kb.authorize_kb_write(
                        conn, "kb.claim.write", "local-db", {"text": "x"}
                    )
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
