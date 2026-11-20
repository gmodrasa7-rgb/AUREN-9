import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.auren_community_discovery import discover, list_candidates


class CommunityDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "test.sqlite")

    def tearDown(self):
        self.tmp.cleanup()

    def sample(self, number=17, body="A reproducible bug report"):
        return {
            "number": number,
            "title": "Agent memory loses correction",
            "html_url": f"https://github.com/example/project/issues/{number}",
            "repository_url": "https://api.github.com/repos/example/project",
            "created_at": "2026-11-20T00:00:00Z",
            "updated_at": "2026-11-20T01:00:00Z",
            "state": "open",
            "labels": [{"name": "bug"}],
            "body": body,
            "user": {"login": "maintainer"},
        }

    def test_imports_metadata_as_pending_candidate(self):
        seen = {}
        def fake(url, timeout):
            seen["url"] = url
            seen["timeout"] = timeout
            return {"items": [self.sample()]}
        result = discover(self.db, "agent memory", 3, 9, fake)
        self.assertEqual(result["status"], "SUCCEEDED")
        self.assertEqual(result["fetched"], 1)
        self.assertEqual(result["new_candidates"], 1)
        self.assertIn("is%3Aissue", seen["url"])
        rows = list_candidates(self.db)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["review_status"], "PENDING")
        self.assertEqual(rows[0]["provider_id"], "example/project#17")

    def test_duplicate_issue_is_not_inserted_twice(self):
        def fake(url, timeout):
            return {"items": [self.sample()]}
        first = discover(self.db, "agent memory", request_json=fake)
        second = discover(self.db, "agent memory", request_json=fake)
        self.assertEqual(first["new_candidates"], 1)
        self.assertEqual(second["new_candidates"], 0)
        self.assertEqual(len(list_candidates(self.db)), 1)

    def test_changed_issue_invalidates_previous_review_and_records_history(self):
        version = {"body": "Original report", "updated_at": "2026-11-20T01:00:00Z"}
        def fake(url, timeout):
            item = self.sample(body=version["body"])
            item["updated_at"] = version["updated_at"]
            return {"items": [item]}
        discover(self.db, "agent memory", request_json=fake)
        with sqlite3.connect(self.db) as con:
            row = con.execute(
                "SELECT candidate_id,landing_url,title,authors,abstract,raw_json FROM source_candidates"
            ).fetchone()
            raw = json.loads(row[5])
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
        version["updated_at"] = "2026-11-20T02:00:00Z"
        result = discover(self.db, "agent memory", request_json=fake)
        self.assertEqual(result["new_candidates"], 0)
        self.assertEqual(result["refreshed_candidates"], 1)
        rows = list_candidates(self.db)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["review_status"], "PENDING")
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

    def test_unchanged_issue_does_not_create_revision_event(self):
        def fake(url, timeout):
            return {"items": [self.sample()]}
        discover(self.db, "agent memory", request_json=fake)
        result = discover(self.db, "agent memory", request_json=fake)
        self.assertEqual(result["refreshed_candidates"], 0)
        with sqlite3.connect(self.db) as con:
            count = con.execute("SELECT COUNT(*) FROM change_events WHERE entity_type='source_candidate'").fetchone()[0]
        self.assertEqual(count, 0)

    def test_malformed_issue_item_is_skipped(self):
        def fake(url, timeout):
            return {"items": [{"number": True, "repository_url": "bad", "html_url": "bad", "title": "x"}]}
        result = discover(self.db, "agent memory", request_json=fake)
        self.assertEqual(result["status"], "SUCCEEDED")
        self.assertEqual(result["skipped_items"], 1)
        self.assertEqual(result["new_candidates"], 0)

    def test_truncates_body_and_does_not_store_full_body(self):
        long_body = "x" * 2000
        def fake(url, timeout):
            return {"items": [self.sample(body=long_body)]}
        discover(self.db, "agent memory", request_json=fake)
        with sqlite3.connect(self.db) as con:
            raw = con.execute("SELECT raw_json FROM source_candidates").fetchone()[0]
        stored = json.loads(raw)
        self.assertLessEqual(len(stored["body_excerpt"]), 1250)
        self.assertNotEqual(stored["body_excerpt"], long_body)

    def test_failure_is_recorded_and_returns_failed(self):
        def broken(url, timeout):
            raise TimeoutError("test timeout")
        result = discover(self.db, "agent memory", request_json=broken)
        self.assertEqual(result["status"], "FAILED")
        with sqlite3.connect(self.db) as con:
            row = con.execute("SELECT status,error FROM ingestion_runs").fetchone()
        self.assertEqual(row[0], "FAILED")
        self.assertIn("TimeoutError", row[1])

    def test_pull_request_items_are_excluded(self):
        item = self.sample()
        item["pull_request"] = {"url": "https://api.github.com/repos/example/project/pulls/17"}
        def fake(url, timeout):
            return {"items": [item]}
        result = discover(self.db, "agent memory", request_json=fake)
        self.assertEqual(result["fetched"], 1)
        self.assertEqual(result["new_candidates"], 0)
        self.assertEqual(list_candidates(self.db), [])

    def test_non_object_api_response_is_recorded_as_failure(self):
        def malformed(url, timeout):
            return []
        result = discover(self.db, "agent memory", request_json=malformed)
        self.assertEqual(result["status"], "FAILED")
        self.assertIn("must be a JSON object", result["error"])
        with sqlite3.connect(self.db) as con:
            row = con.execute("SELECT status,error FROM ingestion_runs").fetchone()
        self.assertEqual(row[0], "FAILED")
        self.assertIn("ValueError", row[1])

    def test_api_response_cannot_exceed_requested_limit(self):
        def oversized(url, timeout):
            return {"items": [self.sample(number=i) for i in range(1, 4)]}
        result = discover(self.db, "agent memory", limit=2, request_json=oversized)
        self.assertEqual(result["status"], "FAILED")
        self.assertIn("exceeded the requested result limit", result["error"])
        self.assertEqual(list_candidates(self.db), [])

    def test_invalid_limits_are_rejected(self):
        with self.assertRaises(ValueError):
            discover(self.db, "agent memory", limit=11)


if __name__ == "__main__":
    unittest.main()
