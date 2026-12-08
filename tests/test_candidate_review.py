import contextlib
import hashlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tools.auren_kb import review_candidate


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"


class CandidateReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "test.sqlite")
        with sqlite3.connect(self.db) as con:
            con.execute("PRAGMA foreign_keys=ON")
            con.executescript(SCHEMA.read_text(encoding="utf-8"))
        self.insert_candidate()

    def tearDown(self):
        self.tmp.cleanup()

    def insert_candidate(self, candidate_id="cand-1", url="https://stackoverflow.com/questions/17/checkpoint"):
        body = "A bounded reproducible checkpoint issue"
        raw = {
            "site": "stackoverflow",
            "question_id": 17,
            "content_license": "CC BY-SA 4.0",
            "body_sha256": hashlib.sha256(body.encode()).hexdigest(),
            "last_activity_at": "2026-11-20T10:00:00+00:00",
        }
        provider = "stackexchange" if candidate_id == "cand-1" else "github"
        provider_id = "stackoverflow:question:17" if provider == "stackexchange" else "owner/repo#17"
        with sqlite3.connect(self.db) as con:
            con.execute(
                """INSERT INTO source_candidates
                (candidate_id,provider,provider_id,title,landing_url,published_at,authors,abstract,raw_json)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (candidate_id, provider, provider_id, "Checkpoint recovery",
                 url, "2026-11-19T10:00:00+00:00", "Example Author", body,
                 json.dumps(raw)),
            )

    def review(self, decision="ACCEPTED", reason="Human reviewed source provenance and scope.", candidate_id="cand-1"):
        args = SimpleNamespace(db=self.db, id=candidate_id, decision=decision, reason=reason)
        with contextlib.redirect_stdout(io.StringIO()):
            return review_candidate(args)

    def test_accept_promotes_source_and_preserves_license_attribution(self):
        result = self.review()
        self.assertEqual(result["decision"], "ACCEPTED")
        with sqlite3.connect(self.db) as con:
            source = con.execute(
                "SELECT source_type,license,authors,publisher,content_hash,status FROM sources"
            ).fetchone()
            candidate_status = con.execute(
                "SELECT review_status FROM source_candidates WHERE candidate_id='cand-1'"
            ).fetchone()[0]
            promotion = con.execute(
                "SELECT source_id,revision_hash FROM candidate_promotions WHERE candidate_id='cand-1'"
            ).fetchone()
            claims = con.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
            events = con.execute("SELECT COUNT(*) FROM change_events").fetchone()[0]
        self.assertEqual(source[0], "community")
        self.assertEqual(source[1], "CC BY-SA 4.0")
        self.assertEqual(source[2], "Example Author")
        self.assertEqual(source[3], "Stack Exchange (stackoverflow)")
        self.assertEqual(source[5], "ACTIVE")
        self.assertEqual(candidate_status, "ACCEPTED")
        self.assertEqual(promotion[0], result["source_id"])
        self.assertEqual(claims, 0)
        self.assertEqual(events, 1)

    def test_reject_does_not_create_source(self):
        self.review("REJECTED", "The source is out of scope.")
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT review_status FROM source_candidates").fetchone()[0], "REJECTED")

    def test_duplicate_does_not_create_source(self):
        self.review("DUPLICATE", "A canonical equivalent candidate already exists.")
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT review_status FROM source_candidates").fetchone()[0], "DUPLICATE")

    def test_accept_is_idempotent_for_same_revision(self):
        first = self.review()
        second = self.review()
        self.assertFalse(first["idempotent"])
        self.assertTrue(second["idempotent"])
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 1)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM change_events").fetchone()[0], 1)

    def test_reaccepted_revision_updates_source_and_preserves_event_history(self):
        self.review()
        new_body = "Corrected body after upstream edit"
        new_hash = hashlib.sha256(new_body.encode()).hexdigest()
        raw = {
            "site": "stackoverflow",
            "question_id": 17,
            "content_license": "CC BY-SA 4.0",
            "body_sha256": new_hash,
            "last_activity_at": "2026-11-20T11:00:00+00:00",
        }
        with sqlite3.connect(self.db) as con:
            con.execute(
                "UPDATE source_candidates SET abstract=?,raw_json=?,review_status='PENDING' WHERE candidate_id='cand-1'",
                (new_body, json.dumps(raw)),
            )
        result = self.review()
        self.assertFalse(result["idempotent"])
        with sqlite3.connect(self.db) as con:
            source = con.execute("SELECT content_hash,abstract_or_summary,status FROM sources").fetchone()
            promotion = con.execute("SELECT revision_hash FROM candidate_promotions").fetchone()[0]
            actions = [r[0] for r in con.execute("SELECT action FROM change_events ORDER BY created_at,event_id")]
        self.assertEqual(source[0], new_hash)
        self.assertEqual(source[1], new_body)
        self.assertEqual(source[2], "ACTIVE")
        self.assertEqual(promotion, new_hash)
        self.assertIn("SOURCE_REVISION_ACCEPTED", actions)
        self.assertEqual(len(actions), 3)

    def test_rejecting_new_revision_marks_old_source_corrected(self):
        self.review()
        with sqlite3.connect(self.db) as con:
            con.execute(
                "UPDATE source_candidates SET abstract='new upstream version',review_status='PENDING' WHERE candidate_id='cand-1'"
            )
        self.review("REJECTED", "The revised content no longer meets the evidence threshold.")
        with sqlite3.connect(self.db) as con:
            status = con.execute("SELECT status FROM sources").fetchone()[0]
        self.assertEqual(status, "CORRECTED")

    def test_retracted_source_cannot_be_reactivated_by_candidate_acceptance(self):
        self.review()
        with sqlite3.connect(self.db) as con:
            con.execute("UPDATE sources SET status='RETRACTED'")
            con.execute("UPDATE source_candidates SET review_status='PENDING',abstract='new version' ")
        with self.assertRaises(SystemExit):
            self.review()
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT status FROM sources").fetchone()[0], "RETRACTED")
            self.assertEqual(con.execute("SELECT review_status FROM source_candidates").fetchone()[0], "PENDING")

    def test_non_https_candidate_url_is_rejected(self):
        with sqlite3.connect(self.db) as con:
            con.execute("UPDATE source_candidates SET landing_url='http://example.com/post'")
        with self.assertRaises(SystemExit):
            self.review()
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 0)

    def test_idempotent_accept_refuses_nonactive_source(self):
        self.review()
        with sqlite3.connect(self.db) as con:
            con.execute("UPDATE sources SET status='RETRACTED'")
        with self.assertRaises(SystemExit):
            self.review()

    def test_explicit_accept_can_reaffirm_a_corrected_source(self):
        first = self.review()
        with sqlite3.connect(self.db) as con:
            con.execute("UPDATE sources SET status='CORRECTED'")
        second = self.review()
        self.assertFalse(first["idempotent"])
        self.assertFalse(second["idempotent"])
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT status FROM sources").fetchone()[0], "ACTIVE")

    def test_same_canonical_url_reuses_existing_source(self):
        self.review()
        self.insert_candidate(
            candidate_id="cand-2",
            url="https://stackoverflow.com/questions/17/checkpoint",
        )
        second = self.review(candidate_id="cand-2")
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 1)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM candidate_promotions").fetchone()[0], 2)
        self.assertEqual(second["source_id"], "src_" + hashlib.sha256(
            "https://stackoverflow.com/questions/17/checkpoint".encode()
        ).hexdigest()[:20])

    def test_stackexchange_license_is_revalidated_at_promotion(self):
        for license_value in (None, "CC BY-NC-SA 4.0", "unknown"):
            with self.subTest(license_value=license_value):
                with sqlite3.connect(self.db) as con:
                    raw = json.loads(con.execute(
                        "SELECT raw_json FROM source_candidates WHERE candidate_id='cand-1'"
                    ).fetchone()[0])
                    raw["content_license"] = license_value
                    con.execute(
                        "UPDATE source_candidates SET raw_json=? WHERE candidate_id='cand-1'",
                        (json.dumps(raw),),
                    )
                with self.assertRaises(SystemExit):
                    self.review()
                with sqlite3.connect(self.db) as con:
                    self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 0)
                    self.assertEqual(con.execute("SELECT review_status FROM source_candidates WHERE candidate_id='cand-1'").fetchone()[0], "PENDING")
                raw["content_license"] = "CC BY-SA 4.0"
                with sqlite3.connect(self.db) as con:
                    con.execute(
                        "UPDATE source_candidates SET raw_json=? WHERE candidate_id='cand-1'",
                        (json.dumps(raw),),
                    )

    def test_missing_full_body_hash_cannot_be_promoted(self):
        with sqlite3.connect(self.db) as con:
            con.execute("UPDATE source_candidates SET raw_json='{}' WHERE candidate_id='cand-1'")
        with self.assertRaises(SystemExit):
            self.review()
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT review_status FROM source_candidates").fetchone()[0], "PENDING")

    def test_reason_is_required(self):
        with self.assertRaises(SystemExit):
            self.review(reason="   ")


if __name__ == "__main__":
    unittest.main()
