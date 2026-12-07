import json
import sqlite3
import tempfile
import time
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from tools import auren_discovery as discovery

ROOT = Path(__file__).resolve().parents[1]


class ProviderLeaseIntegrityTests(unittest.TestCase):
    def _db(self, temp):
        path = str(Path(temp) / "auren.sqlite")
        with sqlite3.connect(path) as con:
            con.executescript((ROOT / "database" / "schema.sql").read_text(encoding="utf-8"))
        return path

    def test_schema_v8_migration_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            db = self._db(temp)
            with sqlite3.connect(db) as con:
                con.executescript((ROOT / "database" / "schema_v8.sql").read_text(encoding="utf-8"))
                con.executescript((ROOT / "database" / "schema_v8.sql").read_text(encoding="utf-8"))
                columns = {row[1] for row in con.execute("PRAGMA table_info(provider_request_state_v2)")}
                version = con.execute("SELECT COUNT(*) FROM schema_migrations WHERE version=8").fetchone()[0]
            self.assertTrue({"provider", "next_allowed_at", "lease_until", "lease_token"} <= columns)
            self.assertEqual(version, 1)

    def test_stale_request_cannot_release_newer_lease(self):
        with tempfile.TemporaryDirectory() as temp:
            db = self._db(temp)
            token_a = discovery._acquire_provider_slot(db, "openalex", 0, 5)
            with sqlite3.connect(db) as con:
                con.execute(
                    "UPDATE provider_request_state_v2 SET lease_token=?,lease_until=? WHERE provider=?",
                    ("request-b", time.time() + 60, "openalex"),
                )
            discovery._release_provider_slot(db, "openalex", token_a)
            with sqlite3.connect(db) as con:
                token, lease = con.execute(
                    "SELECT lease_token,lease_until FROM provider_request_state_v2 WHERE provider=?",
                    ("openalex",),
                ).fetchone()
            self.assertEqual(token, "request-b")
            self.assertGreater(lease, time.time())

    def test_http_429_retry_after_updates_shared_provider_backoff(self):
        with tempfile.TemporaryDirectory() as temp:
            db = self._db(temp)
            headers = Message()
            headers["Retry-After"] = "20"
            error = HTTPError("https://api.openalex.org/works", 429, "rate limited", headers, None)
            before = time.time()
            with patch.object(discovery.urllib.request, "urlopen", side_effect=error):
                with self.assertRaises(HTTPError):
                    discovery.get_json(
                        "https://api.openalex.org/works?search=test",
                        timeout=5,
                        max_attempts=1,
                        db_path=db,
                        provider="openalex",
                    )
            with sqlite3.connect(db) as con:
                next_allowed = con.execute(
                    "SELECT next_allowed_at FROM provider_request_state_v2 WHERE provider=?",
                    ("openalex",),
                ).fetchone()[0]
            self.assertGreaterEqual(next_allowed, before + 19)

    def test_openalex_cursor_responses_are_not_cached(self):
        with tempfile.TemporaryDirectory() as temp:
            db = self._db(temp)
            def response(payload):
                item = MagicMock()
                item.__enter__.return_value.read.return_value = json.dumps(payload).encode()
                return item
            url = "https://api.openalex.org/works?cursor=%2A&per-page=10"
            with patch.object(discovery, "_acquire_provider_slot", return_value="lease"), \
                 patch.object(discovery, "_release_provider_slot"), \
                 patch.object(discovery.urllib.request, "urlopen",
                              side_effect=[response({"page": 1}), response({"page": 2})]) as request:
                first = discovery.get_json(url, 5, db_path=db, provider="openalex")
                second = discovery.get_json(url, 5, db_path=db, provider="openalex")
            self.assertNotEqual(first, second)
            self.assertEqual(request.call_count, 2)
            with sqlite3.connect(db) as con:
                cached = con.execute(
                    "SELECT COUNT(*) FROM provider_http_cache WHERE provider='openalex'"
                ).fetchone()[0]
            self.assertEqual(cached, 0)


if __name__ == "__main__":
    unittest.main()
