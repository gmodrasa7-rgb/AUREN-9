import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import auren_community_discovery as discovery

ROOT = Path(__file__).resolve().parents[1]


class CommunityDiscoveryTests(unittest.TestCase):
    def test_provider_parsers_normalize_candidates(self):
        with patch.object(discovery, "get_json", return_value={
            "hits": [{"objectID": "123", "title": "Agent memory", "url": "https://example.org/post",
                      "created_at": "2026-01-01T00:00:00Z", "author": "tester", "points": 5}]
        }):
            rows = discovery.hackernews("agent memory", 5, 5)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["provider"], "hackernews")
        self.assertEqual(rows[0]["provider_id"], "123")
        self.assertEqual(rows[0]["title"], "Agent memory")

    def test_github_issue_search_excludes_pull_requests_and_marks_incomplete(self):
        with patch.object(discovery, "get_json", return_value={
            "incomplete_results": True,
            "items": [{"number": 7, "title": "Memory issue", "html_url": "https://github.com/o/r/issues/7",
                       "repository_url": "https://api.github.com/repos/o/r",
                       "updated_at": "2026-01-01T00:00:00Z", "user": {"login": "author"}}]
        }) as mocked:
            rows = discovery.github_issues("agent memory", 5, 5)
        self.assertEqual(len(rows), 1)
        self.assertIn("is%3Aissue+-is%3Apull-request", mocked.call_args.args[0])
        self.assertTrue(rows.warnings)

    def test_incomplete_github_results_are_recorded_as_partial(self):
        with tempfile.TemporaryDirectory() as temp:
            db = str(Path(temp) / "auren.sqlite")
            args = type("Args", (), {
                "db": db, "provider": "github_issues", "query": "agent memory",
                "limit": 5, "timeout": 5, "output": ""
            })()
            rows = discovery.DiscoveryResults([], ["GitHub Search API marked results incomplete"])
            with patch.dict(discovery.PROVIDERS, {"github_issues": lambda *a: rows}):
                discovery.run(args)
            with sqlite3.connect(db) as con:
                status, error = con.execute("SELECT status,error FROM ingestion_runs").fetchone()
            self.assertEqual(status, "PARTIAL")
            self.assertIn("incomplete", error)

    def test_discovery_inserts_pending_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as temp:
            db = str(Path(temp) / "auren.sqlite")
            output = str(Path(temp) / "run.json")
            items = [{
                "provider": "hackernews", "provider_id": "456", "doi": None,
                "title": "AG memory systems", "url": "https://news.ycombinator.com/item?id=456",
                "published": "2026-01-01", "authors": "tester", "abstract": "discussion",
                "raw": {"points": 3}
            }]
            args = type("Args", (), {
                "db": db, "provider": "hackernews", "query": "AG memory",
                "limit": 5, "timeout": 5, "discourse_url": "", "output": output
            })()
            with patch.dict(discovery.PROVIDERS, {"hackernews": lambda *a: items}):
                discovery.run(args)
                discovery.run(args)
            with sqlite3.connect(db) as con:
                self.assertEqual(con.execute("SELECT COUNT(*) FROM source_candidates").fetchone()[0], 1)
                self.assertEqual(con.execute("SELECT review_status FROM source_candidates").fetchone()[0], "PENDING")
                self.assertEqual(con.execute("SELECT COUNT(*) FROM ingestion_runs").fetchone()[0], 2)
            self.assertEqual(json.loads(Path(output).read_text())["runs"][0]["status"], "SUCCEEDED")


    def test_discourse_is_disabled_until_transport_is_hardened(self):
        self.assertNotIn("discourse", discovery.PROVIDERS)

    def test_discourse_rejects_non_https_and_ip_literal(self):
        for url in ("http://meta.discourse.org", "https://127.0.0.1", "https://user:pass@example.org"):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    discovery.discourse("test", 5, 5, url)

    def test_failed_provider_is_audited(self):
        with tempfile.TemporaryDirectory() as temp:
            db = str(Path(temp) / "auren.sqlite")
            args = type("Args", (), {
                "db": db, "provider": "hackernews", "query": "x",
                "limit": 2, "timeout": 5, "discourse_url": "", "output": ""
            })()
            with patch.dict(discovery.PROVIDERS, {"hackernews": lambda *a: (_ for _ in ()).throw(TimeoutError("offline"))}):
                with self.assertRaises(SystemExit):
                    discovery.run(args)
            with sqlite3.connect(db) as con:
                row = con.execute("SELECT status,error FROM ingestion_runs").fetchone()
            self.assertEqual(row[0], "FAILED")
            self.assertIn("TimeoutError", row[1])


if __name__ == "__main__":
    unittest.main()
