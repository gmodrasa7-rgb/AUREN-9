import json
import hashlib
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

    def test_adjudication_manifest_seals_all_inputs_and_only_allows_review_transition(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "kb.sqlite"
            run_cli(db, "init")
            source = run_cli(db, "add-source", "--url", "https://example.org/sealed-source", "--title", "Source at adjudication")["source_id"]
            claim = run_cli(db, "add-claim", "--text", "Sealed claim", "--scope", "Defined scope", "--status", "HYPOTHESIS")["claim_id"]
            evidence = run_cli(db, "add-evidence", "--claim", claim, "--source", source, "--direction", "SUPPORTS", "--locator", "p. 4", "--summary", "Evidence text")["evidence_id"]
            proposal = run_cli(db, "adjudicate", "--claim", claim)
            aid = proposal["adjudication_id"]
            with sqlite3.connect(db) as con:
                seal = con.execute("SELECT manifest_json,manifest_sha256 FROM adjudication_seals WHERE adjudication_id=?", (aid,)).fetchone()
                self.assertIsNotNone(seal)
                self.assertEqual(hashlib.sha256(seal[0].encode("utf-8")).hexdigest(), seal[1])
                manifest = json.loads(seal[0])
                self.assertEqual(manifest["evidence_inputs"][0]["evidence_id"], evidence)
                self.assertEqual(manifest["evidence_inputs"][0]["source"]["title"], "Source at adjudication")
                source_snapshot = con.execute("SELECT title,source_status_at_adjudication FROM adjudication_source_snapshots WHERE adjudication_id=? AND evidence_id=?", (aid,evidence)).fetchone()
                self.assertEqual(source_snapshot, ("Source at adjudication", "ACTIVE"))
                with self.assertRaises(sqlite3.IntegrityError):
                    con.execute("UPDATE adjudications SET verdict='CONTRADICTS' WHERE adjudication_id=?", (aid,))
                with self.assertRaises(sqlite3.IntegrityError):
                    con.execute("UPDATE adjudication_seals SET manifest_json='{}' WHERE adjudication_id=?", (aid,))
                con.execute("UPDATE sources SET title='Changed later',status='RETRACTED' WHERE source_id=?", (source,))
                after_source = con.execute("SELECT title,source_status_at_adjudication FROM adjudication_source_snapshots WHERE adjudication_id=? AND evidence_id=?", (aid,evidence)).fetchone()
                self.assertEqual(after_source, source_snapshot)
                con.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,excerpt_or_summary) VALUES('late-evidence',?,?,?,?)", (claim,source,"CONTRADICTS","Added after adjudication"))
                with self.assertRaises(sqlite3.IntegrityError):
                    con.execute("INSERT INTO adjudication_evidence_links(adjudication_id,evidence_id,direction_at_adjudication,source_status_at_adjudication,included_in_tally) VALUES(?,?,?,?,?)", (aid,"late-evidence","CONTRADICTS","RETRACTED",0))
            report = run_cli(db, "check")
            self.assertEqual(report["seal_integrity"], "ok")
            self.assertEqual(report["unsealed_adjudications"], 0)
            # A privileged edit to a snapshot row must be detected against the sealed manifest.
            with sqlite3.connect(db) as con:
                con.execute("DROP TRIGGER adjudication_source_snapshots_no_update")
                con.execute("UPDATE adjudication_source_snapshots SET title='tampered source title' WHERE adjudication_id=? AND evidence_id=?", (aid,evidence))
            inconsistent = subprocess.run([sys.executable, str(CLI), "check", "--db", str(db)], cwd=ROOT, text=True, capture_output=True)
            self.assertNotEqual(inconsistent.returncode, 0)
            self.assertIn("source_snapshot_mismatch", inconsistent.stdout)
            with sqlite3.connect(db) as con:
                con.execute("UPDATE adjudication_source_snapshots SET title='Source at adjudication' WHERE adjudication_id=? AND evidence_id=?", (aid,evidence))
            self.assertEqual(run_cli(db, "check")["seal_integrity"], "ok")
            reviewed = run_cli(db, "review-adjudication", "--id", aid, "--decision", "ACCEPTED", "--reason", "Human review completed")
            self.assertEqual(reviewed["review_state"], "ACCEPTED")
            with sqlite3.connect(db) as con:
                state = con.execute("SELECT review_state,verdict FROM adjudications WHERE adjudication_id=?", (aid,)).fetchone()
                self.assertEqual(state, ("ACCEPTED","SUPPORTS"))
                self.assertEqual(con.execute("SELECT COUNT(*) FROM change_events WHERE entity_id=?", (aid,)).fetchone()[0], 2)
                # Simulate privileged file-level tampering after disabling the DB guard.
                con.execute("DROP TRIGGER adjudication_seals_no_update")
                con.execute("UPDATE adjudication_seals SET manifest_json='{}' WHERE adjudication_id=?", (aid,))
            tampered = subprocess.run([sys.executable, str(CLI), "check", "--db", str(db)], cwd=ROOT, text=True, capture_output=True)
            self.assertNotEqual(tampered.returncode, 0)
            self.assertIn('"seal_integrity": "failed"', tampered.stdout)

    def test_check_recomputes_tally_even_when_manifest_hash_is_resealed(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "kb.sqlite"
            run_cli(db, "init")
            source = run_cli(db, "add-source", "--url", "https://example.org/tally-check", "--title", "Tally source")["source_id"]
            claim = run_cli(db, "add-claim", "--text", "Tally must match frozen evidence")["claim_id"]
            run_cli(db, "add-evidence", "--claim", claim, "--source", source, "--direction", "SUPPORTS", "--summary", "One supporting record")
            proposal = run_cli(db, "adjudicate", "--claim", claim)
            aid = proposal["adjudication_id"]
            self.assertEqual(proposal["verdict"], "SUPPORTS")
            # Simulate a privileged, coordinated edit: alter both the stored result
            # and the manifest, then recompute the hash so hash-only checks pass.
            with sqlite3.connect(db) as con:
                con.execute("DROP TRIGGER adjudications_core_immutable")
                con.execute("UPDATE adjudications SET verdict='CONTRADICTS',support_count=0,contradict_count=1 WHERE adjudication_id=?", (aid,))
                raw = con.execute("SELECT manifest_json FROM adjudication_seals WHERE adjudication_id=?", (aid,)).fetchone()[0]
                manifest = json.loads(raw)
                manifest["result"]["verdict"] = "CONTRADICTS"
                manifest["result"]["support_count"] = 0
                manifest["result"]["contradict_count"] = 1
                forged = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                digest = hashlib.sha256(forged.encode("utf-8")).hexdigest()
                con.execute("DROP TRIGGER adjudication_seals_no_update")
                con.execute("UPDATE adjudication_seals SET manifest_json=?,manifest_sha256=? WHERE adjudication_id=?", (forged,digest,aid))
            checked = subprocess.run([sys.executable, str(CLI), "check", "--db", str(db)], cwd=ROOT, text=True, capture_output=True)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("manifest_tally_mismatch:verdict", checked.stdout)
            self.assertIn("manifest_tally_mismatch:support_count", checked.stdout)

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

    def test_schema_v7_migration_preserves_records_without_fabricating_old_claim_snapshots_v9(self):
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
                self.assertEqual(con.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0], 9)
                self.assertEqual(con.execute("SELECT COUNT(*) FROM adjudications").fetchone()[0], 1)
                self.assertEqual(con.execute("SELECT COUNT(*) FROM adjudication_claim_snapshots").fetchone()[0], 0)
                self.assertIsNotNone(con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='adjudication_claim_snapshots'").fetchone())

    def test_schema_v6_database_migrates_to_v9_without_losing_records(self):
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
                self.assertEqual(con.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0], 9)
                self.assertIsNotNone(con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='adjudication_evidence_links'").fetchone())


if __name__ == "__main__":
    unittest.main()
