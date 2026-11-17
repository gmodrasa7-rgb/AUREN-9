import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "auren_kb.py"
SCHEMA = ROOT / "database" / "schema.sql"


def run_cli(db, *args):
    result = subprocess.run(
        [sys.executable, str(CLI), "--help"] if False else
        [sys.executable, str(CLI), *args, "--db", str(db)],
        cwd=ROOT, text=True, capture_output=True
    )
    if result.returncode:
        raise AssertionError(result.stderr or result.stdout)
    return json.loads(result.stdout)


class AdjudicationLineageTests(unittest.TestCase):
    def test_exact_evidence_set_and_source_status_are_snapshotted(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "kb.sqlite"
            run_cli(db, "init")
            source = run_cli(db, "add-source", "--url", "https://example.org/active", "--title", "Active source")["source_id"]
            retracted = run_cli(db, "add-source", "--url", "https://example.org/retracted", "--title", "Retracted source")["source_id"]
            claim = run_cli(db, "add-claim", "--text", "A testable claim")["claim_id"]
            support = run_cli(db, "add-evidence", "--claim", claim, "--source", source, "--direction", "SUPPORTS", "--summary", "Support summary")["evidence_id"]
            contradict = run_cli(db, "add-evidence", "--claim", claim, "--source", retracted, "--direction", "CONTRADICTS", "--summary", "Counter summary")["evidence_id"]
            with sqlite3.connect(db) as con:
                con.execute("UPDATE sources SET status='RETRACTED' WHERE source_id=?", (retracted,))
            proposal = run_cli(db, "adjudicate", "--claim", claim)
            self.assertEqual(proposal["verdict"], "SUPPORTS")
            self.assertEqual({x["evidence_id"] for x in proposal["evidence_refs"]}, {support, contradict})
            with sqlite3.connect(db) as con:
                links = con.execute(
                    "SELECT evidence_id,direction_at_adjudication,source_status_at_adjudication,included_in_tally "
                    "FROM adjudication_evidence_links WHERE adjudication_id=? ORDER BY evidence_id",
                    (proposal["adjudication_id"],)
                ).fetchall()
                self.assertEqual(len(links), 2)
                self.assertIn((contradict, "CONTRADICTS", "RETRACTED", 0), links)
                self.assertIn((support, "SUPPORTS", "ACTIVE", 1), links)
                with self.assertRaises(sqlite3.IntegrityError):
                    con.execute("UPDATE evidence SET direction='CONTRADICTS' WHERE evidence_id=?", (support,))
                with self.assertRaises(sqlite3.IntegrityError):
                    con.execute("DELETE FROM evidence WHERE evidence_id=?", (support,))
                with self.assertRaises(sqlite3.IntegrityError):
                    con.execute("DELETE FROM adjudication_evidence_links WHERE adjudication_id=?", (proposal["adjudication_id"],))
            # Re-running initialization must be idempotent.
            run_cli(db, "init")

    def test_claim_definition_is_frozen_even_after_live_claim_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "kb.sqlite"
            run_cli(db, "init")
            source = run_cli(db, "add-source", "--url", "https://example.org/claim-snapshot", "--title", "Snapshot source")["source_id"]
            claim = run_cli(db, "add-claim", "--text", "Original claim wording", "--scope", "Original population and conditions", "--status", "HYPOTHESIS", "--confidence", "0.25")["claim_id"]
            run_cli(db, "add-evidence", "--claim", claim, "--source", source, "--direction", "SUPPORTS", "--summary", "Evidence summary")
            proposal = run_cli(db, "adjudicate", "--claim", claim)
            aid = proposal["adjudication_id"]
            with sqlite3.connect(db) as con:
                before = con.execute("SELECT claim_text_at_adjudication,scope_at_adjudication,epistemic_status_at_adjudication,confidence_at_adjudication,claim_fingerprint FROM adjudication_claim_snapshots WHERE adjudication_id=?", (aid,)).fetchone()
                self.assertEqual(before[:4], ("Original claim wording", "Original population and conditions", "HYPOTHESIS", 0.25))
                con.execute("UPDATE claims SET claim_text='Rewritten claim',scope='Changed population',epistemic_status='CONFIRMED',confidence=0.95 WHERE claim_id=?", (claim,))
                after = con.execute("SELECT claim_text_at_adjudication,scope_at_adjudication,epistemic_status_at_adjudication,confidence_at_adjudication,claim_fingerprint FROM adjudication_claim_snapshots WHERE adjudication_id=?", (aid,)).fetchone()
                self.assertEqual(after, before)
                con.commit()
                listed = run_cli(db, "adjudications", "--state", "ALL")
                self.assertEqual(listed[0]["claim_text"], "Original claim wording")
                self.assertEqual(listed[0]["current_claim_text"], "Rewritten claim")
                self.assertEqual(listed[0]["claim_snapshot_available"], 1)
                self.assertEqual(listed[0]["claim_text_source"], "SNAPSHOT")
                with self.assertRaises(sqlite3.IntegrityError):
                    con.execute("UPDATE adjudication_claim_snapshots SET claim_text_at_adjudication='tampered' WHERE adjudication_id=?", (aid,))
                with self.assertRaises(sqlite3.IntegrityError):
                    con.execute("DELETE FROM adjudication_claim_snapshots WHERE adjudication_id=?", (aid,))

    def test_schema_v7_migration_preserves_records_without_fabricating_old_claim_snapshots(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "v7.sqlite"
            schema = SCHEMA.read_text(encoding="utf-8")
            marker = "-- Schema v8:"
            self.assertIn(marker, schema)
            with sqlite3.connect(db) as con:
                con.executescript(schema.split(marker, 1)[0])
                con.execute("INSERT INTO claims(claim_id,claim_text,scope,epistemic_status) VALUES('legacy-claim','Current wording only','Current scope','HYPOTHESIS')")
                con.execute("INSERT INTO adjudications(adjudication_id,claim_id,verdict,rationale) VALUES('legacy-adj','legacy-claim','SUPPORTS','legacy proposal')")
            run_cli(db, "init")
            with sqlite3.connect(db) as con:
                self.assertEqual(con.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0], 8)
                self.assertEqual(con.execute("SELECT COUNT(*) FROM adjudications").fetchone()[0], 1)
                self.assertEqual(con.execute("SELECT COUNT(*) FROM adjudication_claim_snapshots").fetchone()[0], 0)
                self.assertIsNotNone(con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='adjudication_claim_snapshots'").fetchone())

    def test_schema_v6_database_migrates_to_v8_without_losing_records(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "v6.sqlite"
            schema = SCHEMA.read_text(encoding="utf-8")
            marker = "-- Schema v7:"
            self.assertIn(marker, schema)
            v6_schema = schema.split(marker, 1)[0]
            with sqlite3.connect(db) as con:
                con.executescript(v6_schema)
                con.execute("INSERT INTO research_sessions(session_id,research_question) VALUES('session-old','old session')")
                con.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('claim-old','old claim','HYPOTHESIS')")
            run_cli(db, "init")
            with sqlite3.connect(db) as con:
                self.assertEqual(con.execute("SELECT research_question FROM research_sessions WHERE session_id='session-old'").fetchone()[0], "old session")
                self.assertEqual(con.execute("SELECT claim_text FROM claims WHERE claim_id='claim-old'").fetchone()[0], "old claim")
                self.assertEqual(con.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0], 8)
                self.assertIsNotNone(con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='adjudication_evidence_links'").fetchone())


if __name__ == "__main__":
    unittest.main()
