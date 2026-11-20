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

    def test_invalid_limits_are_rejected(self):
        with self.assertRaises(ValueError):
            discover(self.db, "agent memory", limit=11)


if __name__ == "__main__":
    unittest.main()
