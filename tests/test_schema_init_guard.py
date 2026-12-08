import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tools.auren_kb import init_db


class SchemaInitializationGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "existing.sqlite"

    def tearDown(self):
        self.tmp.cleanup()

    def test_unversioned_existing_database_blocks_before_schema_mutation(self):
        con = sqlite3.connect(self.db)
        con.execute("CREATE TABLE legacy_data(value TEXT)")
        con.execute("INSERT INTO legacy_data VALUES('preserve')")
        con.commit()
        before = list(con.iterdump())
        con.close()
        with self.assertRaisesRegex(SystemExit, "SCHEMA_HISTORY_UNKNOWN"):
            init_db(SimpleNamespace(db=str(self.db)))
        check = sqlite3.connect(self.db)
        self.assertEqual(list(check.iterdump()), before)
        check.close()

    def test_conflicting_version_marker_blocks_before_schema_mutation(self):
        con = sqlite3.connect(self.db)
        con.execute(
            "CREATE TABLE schema_migrations "
            "(version INTEGER PRIMARY KEY, description TEXT NOT NULL)"
        )
        con.executemany(
            "INSERT INTO schema_migrations(version,description) VALUES(?,?)",
            [
                (1, "Initial AUREN schema: provenance, claims, evidence, memory, task state, evaluation and FTS5"),
                (2, "Add bounded source discovery candidates and ingestion run audit records"),
                (3, "Add auditable claim-evidence adjudication proposals; no automatic truth promotion"),
                (4, "different feature owns version 4"),
            ],
        )
        con.commit()
        con.close()

        with self.assertRaisesRegex(SystemExit, "SCHEMA_HISTORY_CONFLICT"):
            init_db(SimpleNamespace(db=str(self.db)))

        check = sqlite3.connect(self.db)
        tables = {
            row[0] for row in check.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        self.assertEqual(tables, {"schema_migrations"})
        self.assertEqual(
            check.execute(
                "SELECT description FROM schema_migrations WHERE version=4"
            ).fetchone()[0],
            "different feature owns version 4",
        )
        check.close()


if __name__ == "__main__":
    unittest.main()
