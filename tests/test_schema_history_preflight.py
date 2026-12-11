import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tools.auren_db import preflight_schema_history
from tools import auren_kb, auren_discovery, auren_community_discovery

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"


class SchemaHistoryPreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = self.root / "existing.sqlite"

    def tearDown(self):
        self.tmp.cleanup()

    def digest(self):
        return hashlib.sha256(self.db.read_bytes()).hexdigest()

    def test_new_and_empty_database_are_allowed(self):
        self.assertEqual(preflight_schema_history(self.db)["status"], "NEW_OR_EMPTY")
        self.db.touch()
        self.assertEqual(preflight_schema_history(self.db)["status"], "NEW_OR_EMPTY")

    def test_current_main_schema_history_v1_through_v5_is_allowed(self):
        with sqlite3.connect(self.db) as con:
            con.executescript(SCHEMA.read_text(encoding="utf-8"))
        result = preflight_schema_history(self.db)
        self.assertEqual(result, {"status": "KNOWN", "versions": [1, 2, 3, 4, 5]})

    def make_history(self, rows):
        with sqlite3.connect(self.db) as con:
            con.execute(
                "CREATE TABLE schema_migrations "
                "(version INTEGER, description TEXT)"
            )
            con.executemany(
                "INSERT INTO schema_migrations(version, description) VALUES(?, ?)",
                rows,
            )

    def test_conflicting_v4_is_rejected_without_mutation(self):
        self.make_history([(1, "Initial AUREN schema: provenance, claims, evidence, memory, task state, evaluation and FTS5"),
                           (2, "Add bounded source discovery candidates and ingestion run audit records"),
                           (3, "Add auditable claim-evidence adjudication proposals; no automatic truth promotion"),
                           (4, "different feature owns v4")])
        before = self.digest()
        with self.assertRaisesRegex(SystemExit, "SCHEMA_HISTORY_CONFLICT"):
            preflight_schema_history(self.db)
        self.assertEqual(self.digest(), before)

    def test_unknown_future_version_is_rejected(self):
        self.make_history([(1, EXPECTED[1]), (2, EXPECTED[2]), (3, EXPECTED[3]),
                           (4, EXPECTED[4]), (5, EXPECTED[5]), (6, "unknown")])
        with self.assertRaisesRegex(SystemExit, "SCHEMA_HISTORY_UNSUPPORTED_VERSION"):
            preflight_schema_history(self.db)

    def test_version_gap_is_rejected(self):
        self.make_history([(1, EXPECTED[1]), (3, EXPECTED[3])])
        with self.assertRaisesRegex(SystemExit, "SCHEMA_HISTORY_GAP"):
            preflight_schema_history(self.db)

    def test_existing_unversioned_database_is_rejected(self):
        with sqlite3.connect(self.db) as con:
            con.execute("CREATE TABLE legacy_data(value TEXT)")
            con.execute("INSERT INTO legacy_data VALUES('preserve')")
        before = self.digest()
        with self.assertRaisesRegex(SystemExit, "SCHEMA_HISTORY_UNKNOWN"):
            preflight_schema_history(self.db)
        self.assertEqual(self.digest(), before)

    def test_corrupt_database_is_rejected(self):
        self.db.write_bytes(b"not a sqlite database")
        with self.assertRaisesRegex(SystemExit, "SCHEMA_HISTORY_UNREADABLE"):
            preflight_schema_history(self.db)

    def test_all_schema_initializers_preflight_before_writing(self):
        entry_points = (
            lambda: auren_kb.init_db(SimpleNamespace(db=str(self.db))),
            lambda: auren_discovery.ensure_db(str(self.db)),
            lambda: auren_community_discovery.ensure_db(str(self.db)),
        )
        for initialize in entry_points:
            with self.subTest(entry_point=initialize):
                if self.db.exists():
                    self.db.unlink()
                with sqlite3.connect(self.db) as con:
                    con.execute("CREATE TABLE legacy_data(value TEXT)")
                    con.execute("INSERT INTO legacy_data VALUES('preserve')")
                before = self.digest()
                with self.assertRaisesRegex(SystemExit, "SCHEMA_HISTORY_UNKNOWN"):
                    initialize()
                self.assertEqual(self.digest(), before)


EXPECTED = {
    1: "Initial AUREN schema: provenance, claims, evidence, memory, task state, evaluation and FTS5",
    2: "Add bounded source discovery candidates and ingestion run audit records",
    3: "Add auditable claim-evidence adjudication proposals; no automatic truth promotion",
    4: "Add idempotent execution tasks, append-only state events and SHA-256 evidence receipts; preserve legacy tasks table",
    5: "Persist exact resume stage for blocked tasks and enforce it in the database transition trigger",
}


if __name__ == "__main__":
    unittest.main()
