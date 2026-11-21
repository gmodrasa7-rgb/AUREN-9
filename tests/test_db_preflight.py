import contextlib
import io
import sqlite3
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

from tools.auren_discovery import ensure_db as ensure_openalex_crossref_db
from tools.auren_community_discovery import ensure_db as ensure_community_db
from tools.auren_stackexchange_discovery import ensure_db as ensure_stackexchange_db
from tools.auren_kb import init_db as init_kb_db


def ensure_kb_db(path):
    return init_kb_db(Namespace(db=str(path)))


ENSURERS = (
    ensure_kb_db,
    ensure_openalex_crossref_db,
    ensure_community_db,
    ensure_stackexchange_db,
)


class SharedDatabasePreflightTests(unittest.TestCase):
    def _conflicting_database(self, path):
        con = sqlite3.connect(path)
        con.execute(
            "CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY, description TEXT NOT NULL)"
        )
        con.execute(
            "INSERT INTO schema_migrations(version, description) VALUES(1, ?)",
            ("Initial AUREN schema: provenance, claims, evidence, memory, task state, evaluation and FTS5",),
        )
        con.execute(
            "INSERT INTO schema_migrations(version, description) VALUES(2, ?)",
            ("Add bounded source discovery candidates and ingestion run audit records",),
        )
        con.execute(
            "INSERT INTO schema_migrations(version, description) VALUES(3, ?)",
            ("Add auditable claim-evidence adjudication proposals; no automatic truth promotion",),
        )
        con.execute(
            "INSERT INTO schema_migrations(version, description) VALUES(4, ?)",
            ("Conflicting migration lineage",),
        )
        con.execute("CREATE TABLE sentinel(value TEXT)")
        con.execute("INSERT INTO sentinel VALUES('preserve-me')")
        con.commit()
        before = list(con.iterdump())
        con.close()
        return before

    def test_every_database_initializer_refuses_conflicting_history_without_writes(self):
        for ensure in ENSURERS:
            with self.subTest(initializer=ensure.__module__ if hasattr(ensure, "__module__") else repr(ensure)):
                with tempfile.TemporaryDirectory() as temp:
                    path = Path(temp) / "conflict.sqlite"
                    before = self._conflicting_database(path)
                    with contextlib.redirect_stdout(io.StringIO()):
                        with self.assertRaises(SystemExit):
                            ensure(path)
                    con = sqlite3.connect(path)
                    self.assertEqual(list(con.iterdump()), before)
                    self.assertEqual(
                        con.execute("SELECT value FROM sentinel").fetchone()[0],
                        "preserve-me",
                    )
                    self.assertIsNone(
                        con.execute(
                            "SELECT name FROM sqlite_master WHERE name='candidate_promotions'"
                        ).fetchone()
                    )
                    con.close()

    def test_every_database_initializer_refuses_unversioned_database_without_writes(self):
        for ensure in ENSURERS:
            with self.subTest(initializer=ensure.__module__ if hasattr(ensure, "__module__") else repr(ensure)):
                with tempfile.TemporaryDirectory() as temp:
                    path = Path(temp) / "legacy.sqlite"
                    con = sqlite3.connect(path)
                    con.execute("CREATE TABLE legacy_data(value TEXT)")
                    con.execute("INSERT INTO legacy_data VALUES('keep')")
                    con.commit()
                    before = list(con.iterdump())
                    con.close()
                    with contextlib.redirect_stdout(io.StringIO()):
                        with self.assertRaises(SystemExit):
                            ensure(path)
                    con = sqlite3.connect(path)
                    self.assertEqual(list(con.iterdump()), before)
                    con.close()


if __name__ == "__main__":
    unittest.main()
