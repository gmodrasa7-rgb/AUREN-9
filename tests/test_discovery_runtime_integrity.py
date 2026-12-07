import contextlib
import io
import json
import os
import sqlite3
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest.mock import patch

from tools import auren_discovery as discovery


class DiscoveryRuntimeIntegrityTests(unittest.TestCase):
    def _args(self, db, provider="openalex"):
        return type("Args", (), {
            "db": db,
            "provider": provider,
            "query": "integrity test",
            "limit": 5,
            "timeout": 5,
        })()

    def test_malformed_candidate_is_recorded_as_partial_not_success(self):
        with tempfile.TemporaryDirectory() as temp:
            db = str(Path(temp) / "auren.sqlite")
            valid = {
                "provider": "openalex",
                "provider_id": "https://openalex.org/W1",
                "doi": None,
                "title": "A valid result",
                "url": "https://openalex.org/W1",
                "year": "2026",
                "authors": "",
                "abstract": "",
                "raw": {},
            }
            items = [valid, {"provider": "openalex", "provider_id": "W2"}]
            with patch.object(discovery, "openalex", return_value=items), contextlib.redirect_stdout(io.StringIO()):
                discovery.run(self._args(db))
            with sqlite3.connect(db) as con:
                status, fetched, inserted, error = con.execute(
                    "SELECT status,fetched_count,inserted_count,error FROM ingestion_runs"
                ).fetchone()
                count = con.execute("SELECT COUNT(*) FROM source_candidates").fetchone()[0]
            self.assertEqual(status, "PARTIAL")
            self.assertEqual((fetched, inserted, count), (2, 1, 1))
            self.assertIn("1 malformed", error)

    def test_provider_error_redacts_api_key_from_audit_record(self):
        with tempfile.TemporaryDirectory() as temp:
            db = str(Path(temp) / "auren.sqlite")
            secret = "test-secret-key-123"
            message = "request failed: https://api.openalex.org/works?api_key=" + secret
            with patch.dict(os.environ, {"OPENALEX_API_KEY": secret}), \
                 patch.object(discovery, "openalex", side_effect=RuntimeError(message)), \
                 contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit):
                    discovery.run(self._args(db))
            with sqlite3.connect(db) as con:
                status, error = con.execute("SELECT status,error FROM ingestion_runs").fetchone()
            self.assertEqual(status, "FAILED")
            self.assertNotIn(secret, error)
            self.assertIn("[REDACTED]", urllib.parse.unquote(error))

    def test_provider_response_with_wrong_shape_is_failed(self):
        with tempfile.TemporaryDirectory() as temp:
            db = str(Path(temp) / "auren.sqlite")
            with patch.object(discovery, "openalex", return_value={"results": []}), \
                 contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit):
                    discovery.run(self._args(db))
            with sqlite3.connect(db) as con:
                status, error = con.execute("SELECT status,error FROM ingestion_runs").fetchone()
            self.assertEqual(status, "FAILED")
            self.assertIn("must be a list", error)

    def test_redacted_url_preserves_nonsecret_query_and_hides_key(self):
        result = discovery._redacted_url(
            "https://api.openalex.org/works?search=agents&api_key=secret#fragment"
        )
        self.assertIn("search=agents", result)
        self.assertIn("api_key=%5BREDACTED%5D", result)
        self.assertNotIn("secret", result)
        self.assertNotIn("fragment", result)


if __name__ == "__main__":
    unittest.main()
