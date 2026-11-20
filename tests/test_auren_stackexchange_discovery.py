import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from tools.auren_stackexchange_discovery import discover, list_candidates


class StackExchangeDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "test.sqlite")

    def tearDown(self):
        self.tmp.cleanup()

    def sample(self, question_id=17, body="A reproducible LangGraph issue"):
        return {
            "question_id": question_id,
            "title": "How should a LangGraph checkpoint be recovered?",
            "body": body,
            "link": f"https://stackoverflow.com/questions/{question_id}/checkpoint-recovery",
            "content_license": "CC BY-SA 4.0",
            "creation_date": 1795132800,
            "last_activity_date": 1795136400,
            "last_edit_date": 1795135000,
            "score": 12,
            "answer_count": 3,
            "accepted_answer_id": 88,
            "is_answered": True,
            "tags": ["langgraph", "python", "checkpoint"],
            "owner": {
                "display_name": "Example Author",
                "user_id": 123,
                "link": "https://stackoverflow.com/users/123/example-author",
            },
        }

    def test_imports_question_with_license_and_attribution_as_pending(self):
        seen = {}
        def fake(url, timeout):
            seen["url"] = url
            seen["timeout"] = timeout
            return {"items": [self.sample()], "quota_remaining": 9990, "has_more": False}
        result = discover(self.db, "LangGraph checkpoint", limit=3, request_json=fake)
        self.assertEqual(result["status"], "SUCCEEDED")
        self.assertEqual(result["new_candidates"], 1)
        self.assertEqual(result["quota_remaining"], 9990)
        params = parse_qs(urlsplit(seen["url"]).query)
        self.assertEqual(params["site"], ["stackoverflow"])
        self.assertEqual(params["pagesize"], ["3"])
        self.assertEqual(params["filter"], ["withbody"])
        rows = list_candidates(self.db)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["review_status"], "PENDING")
        self.assertEqual(rows[0]["provider_id"], "stackoverflow:question:17")
        with sqlite3.connect(self.db) as con:
            raw = json.loads(con.execute("SELECT raw_json FROM source_candidates").fetchone()[0])
        self.assertEqual(raw["content_license"], "CC BY-SA 4.0")
        self.assertEqual(raw["author_display_name"], "Example Author")
        self.assertEqual(raw["accepted_answer_id"], 88)

    def test_duplicate_question_is_not_inserted_twice(self):
        def fake(url, timeout):
            return {"items": [self.sample()]}
        first = discover(self.db, "LangGraph", request_json=fake)
        second = discover(self.db, "LangGraph", request_json=fake)
        self.assertEqual(first["new_candidates"], 1)
        self.assertEqual(second["new_candidates"], 0)
        self.assertEqual(len(list_candidates(self.db)), 1)

    def test_changed_question_invalidates_previous_review_and_records_history(self):
        version = {"body": "Original report", "last_activity_date": 1795136400}
        def fake(url, timeout):
            item = self.sample(body=version["body"])
            item["last_activity_date"] = version["last_activity_date"]
            return {"items": [item]}
        discover(self.db, "LangGraph", request_json=fake)
        with sqlite3.connect(self.db) as con:
            row = con.execute(
                "SELECT candidate_id,landing_url,title,raw_json FROM source_candidates"
            ).fetchone()
            raw = json.loads(row[3])
            con.execute("""CREATE TABLE candidate_promotions(
                candidate_id TEXT PRIMARY KEY,source_id TEXT,revision_hash TEXT,rationale TEXT,
                promoted_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
            con.execute(
                "INSERT INTO sources(source_id,canonical_url,title,content_hash,status) VALUES(?,?,?,?, 'ACTIVE')",
                ("src1", row[1], row[2], raw["body_sha256"]),
            )
            con.execute(
                "INSERT INTO candidate_promotions(candidate_id,source_id,revision_hash,rationale) VALUES(?,?,?,?)",
                (row[0], "src1", raw["body_sha256"], "accepted original version"),
            )
            con.execute("UPDATE source_candidates SET review_status='ACCEPTED'")
        version["body"] = "Corrected report with new reproduction"
        version["last_activity_date"] += 60
        result = discover(self.db, "LangGraph", request_json=fake)
        self.assertEqual(result["refreshed_candidates"], 1)
        self.assertEqual(list_candidates(self.db)[0]["review_status"], "PENDING")
        with sqlite3.connect(self.db) as con:
            event = con.execute(
                "SELECT action,before_json,after_json FROM change_events WHERE entity_type='source_candidate'"
            ).fetchone()
        self.assertEqual(event[0], "SOURCE_REVISION_REFRESHED")
        self.assertIn("Original report", event[1])
        self.assertIn("Corrected report", event[2])
        with sqlite3.connect(self.db) as con:
            source_status = con.execute("SELECT status FROM sources WHERE source_id='src1'").fetchone()[0]
            source_event = con.execute(
                "SELECT action FROM change_events WHERE entity_type='source' AND entity_id='src1'"
            ).fetchone()[0]
        self.assertEqual(source_status, "CORRECTED")
        self.assertEqual(source_event, "SOURCE_MARKED_CORRECTED")

    def test_unchanged_question_does_not_create_revision_event(self):
        def fake(url, timeout):
            return {"items": [self.sample()]}
        discover(self.db, "LangGraph", request_json=fake)
        result = discover(self.db, "LangGraph", request_json=fake)
        self.assertEqual(result["refreshed_candidates"], 0)
        with sqlite3.connect(self.db) as con:
            count = con.execute(
                "SELECT COUNT(*) FROM change_events WHERE entity_type='source_candidate'"
            ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_missing_or_unknown_license_is_skipped(self):
        item = self.sample()
        item.pop("content_license")
        def fake(url, timeout):
            return {"items": [item]}
        result = discover(self.db, "LangGraph", request_json=fake)
        self.assertEqual(result["status"], "SUCCEEDED")
        self.assertEqual(result["skipped_items"], 1)
        self.assertEqual(list_candidates(self.db), [])

    def test_noncanonical_host_is_skipped(self):
        item = self.sample()
        item["link"] = "https://example.com/questions/17/fake"
        def fake(url, timeout):
            return {"items": [item]}
        result = discover(self.db, "LangGraph", request_json=fake)
        self.assertEqual(result["skipped_items"], 1)
        self.assertEqual(list_candidates(self.db), [])

    def test_non_object_response_is_recorded_as_failure(self):
        def malformed(url, timeout):
            return []
        result = discover(self.db, "LangGraph", request_json=malformed)
        self.assertEqual(result["status"], "FAILED")
        self.assertIn("must be a JSON object", result["error"])
        with sqlite3.connect(self.db) as con:
            row = con.execute("SELECT status,error FROM ingestion_runs").fetchone()
        self.assertEqual(row[0], "FAILED")
        self.assertIn("ValueError", row[1])

    def test_response_cannot_exceed_requested_limit(self):
        def oversized(url, timeout):
            return {"items": [self.sample(question_id=i) for i in range(1, 4)]}
        result = discover(self.db, "LangGraph", limit=2, request_json=oversized)
        self.assertEqual(result["status"], "FAILED")
        self.assertIn("exceeded the requested result limit", result["error"])
        self.assertEqual(list_candidates(self.db), [])

    def test_backoff_and_quota_metadata_are_returned(self):
        def fake(url, timeout):
            return {"items": [self.sample()], "quota_remaining": 42, "backoff": 7, "has_more": True}
        result = discover(self.db, "LangGraph", request_json=fake)
        self.assertEqual(result["status"], "SUCCEEDED")
        self.assertEqual(result["quota_remaining"], 42)
        self.assertEqual(result["backoff_seconds"], 7)
        self.assertTrue(result["has_more"])

    def test_truncates_body_and_preserves_full_body_hash(self):
        body = "x" * 2000
        def fake(url, timeout):
            return {"items": [self.sample(body=body)]}
        discover(self.db, "LangGraph", request_json=fake)
        with sqlite3.connect(self.db) as con:
            raw = json.loads(con.execute("SELECT raw_json FROM source_candidates").fetchone()[0])
        self.assertLessEqual(len(raw["body_excerpt"]), 1250)
        self.assertNotEqual(raw["body_excerpt"], body)
        self.assertEqual(len(raw["body_sha256"]), 64)

    def test_invalid_site_and_limit_are_rejected(self):
        with self.assertRaises(ValueError):
            discover(self.db, "LangGraph", site="../stackoverflow")
        with self.assertRaises(ValueError):
            discover(self.db, "LangGraph", limit=11)


if __name__ == "__main__":
    unittest.main()
