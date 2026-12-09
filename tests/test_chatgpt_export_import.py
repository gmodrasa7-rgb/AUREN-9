import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import import_chatgpt_export as importer

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"
SCRIPT = ROOT / "tools" / "import_chatgpt_export.py"


def fixture_conversation():
    return {
        "id": "conv-001",
        "title": "Continuity test",
        "current_node": "assistant-current",
        "mapping": {
            "root": {
                "parent": None,
                "message": {
                    "author": {"role": "user"},
                    "create_time": 1796800000,
                    "content": {"parts": ["Question from user"]}
                }
            },
            "assistant-current": {
                "parent": "root",
                "message": {
                    "author": {"role": "assistant"},
                    "create_time": 1796800001,
                    "content": {"parts": ["Current answer"]}
                }
            },
            "assistant-alt": {
                "parent": "root",
                "message": {
                    "author": {"role": "assistant"},
                    "create_time": 1796800002,
                    "content": {"parts": ["Alternative branch must not be imported"]}
                }
            },
            "tool-node": {
                "parent": "assistant-current",
                "message": {
                    "author": {"role": "python"},
                    "create_time": 1796800003,
                    "content": {"parts": ["Tool output"]}
                }
            }
        }
    }


class ChatGPTExportImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = self.tmp / "auren.sqlite"
        with sqlite3.connect(self.db) as con:
            con.executescript(SCHEMA.read_text(encoding="utf-8"))

    def test_extracts_only_current_user_assistant_path(self):
        record = importer.extract_conversation(fixture_conversation())
        self.assertIn("Question from user", record["body"])
        self.assertIn("Current answer", record["body"])
        self.assertNotIn("Alternative branch", record["body"])
        self.assertNotIn("Tool output", record["body"])
        self.assertEqual(record["path_mode"], "CURRENT_NODE_ANCESTRY")

    def test_import_is_idempotent_and_private_source_type(self):
        record = importer.extract_conversation(fixture_conversation())
        first = importer.import_records(self.db, [record])
        second = importer.import_records(self.db, [record])
        self.assertEqual(first, {"inserted": 1, "already_present": 0})
        self.assertEqual(second, {"inserted": 0, "already_present": 1})
        with sqlite3.connect(self.db) as con:
            row = con.execute(
                "SELECT source_type, license, content_hash FROM sources"
            ).fetchone()
        self.assertEqual(row[0], "chatgpt_export_private")
        self.assertEqual(row[1], "PRIVATE_USER_EXPORT")
        self.assertEqual(row[2], record["digest"])

    def test_allowlist_selects_only_exact_conversation_ids(self):
        records, errors, missing = importer.selected_records(
            [fixture_conversation()], {"conv-001", "conv-missing"}
        )
        self.assertEqual([r["conversation_id"] for r in records], ["conv-001"])
        self.assertEqual(missing, ["conv-missing"])
        self.assertEqual(errors, [])

    def test_apply_without_allowlist_is_rejected(self):
        export = self.tmp / "conversations.json"
        export.write_text(json.dumps([fixture_conversation()]), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--conversations", str(export),
             "--db", str(self.db), "--apply"],
            capture_output=True, text=True
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--allowlist", result.stderr)
        with sqlite3.connect(self.db) as con:
            count = con.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
