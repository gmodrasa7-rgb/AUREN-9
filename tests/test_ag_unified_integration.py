import sqlite3
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"


class UnifiedIntegrationTests(unittest.TestCase):
    def test_v3_database_upgrades_to_v4_without_losing_existing_records(self):
        schema = SCHEMA.read_text(encoding="utf-8")
        marker = "\nCREATE TABLE IF NOT EXISTS candidate_promotions"
        self.assertIn(marker, schema, "v4 migration marker must remain explicit")
        schema_v3 = schema.split(marker, 1)[0]

        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "upgrade.sqlite"
            with sqlite3.connect(db) as con:
                con.execute("PRAGMA foreign_keys=ON")
                con.executescript(schema_v3)
                con.execute(
                    "INSERT INTO sources(source_id,canonical_url,title,status) VALUES(?,?,?,?)",
                    ("legacy-source", "https://example.org/legacy", "Legacy source", "ACTIVE"),
                )
                con.execute(
                    "INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES(?,?,?)",
                    ("legacy-claim", "Legacy claim survives migration", "HYPOTHESIS"),
                )

            with sqlite3.connect(db) as con:
                con.execute("PRAGMA foreign_keys=ON")
                con.executescript(schema)
                versions = [row[0] for row in con.execute(
                    "SELECT version FROM schema_migrations ORDER BY version"
                )]
                self.assertEqual(versions, [1, 2, 3, 4])
                self.assertEqual(
                    con.execute("SELECT title FROM sources WHERE source_id='legacy-source'").fetchone()[0],
                    "Legacy source",
                )
                self.assertEqual(
                    con.execute("SELECT claim_text FROM claims WHERE claim_id='legacy-claim'").fetchone()[0],
                    "Legacy claim survives migration",
                )
                self.assertIsNotNone(con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='candidate_promotions'"
                ).fetchone())
                self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
