import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.auren_session_start import load_pinned_manifest, run_bootstrap


class SessionStartEntryPointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.manifest = self.root / "manifest.json"
        self.database = self.root / "durable" / "sessions.sqlite"
        self.data = {
            "schema_version": "1.0.0",
            "repository": "owner/repo",
            "default_branch": "main",
            "required_artifacts": [],
            "recovery_state": {},
        }
        self.raw = json.dumps(self.data, sort_keys=True).encode()
        self.manifest.write_bytes(self.raw)
        self.sha = hashlib.sha256(self.raw).hexdigest()

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_external_manifest_pin_blocks(self):
        with self.assertRaises(RuntimeError):
            load_pinned_manifest(self.manifest, None)

    def test_wrong_manifest_pin_blocks(self):
        with self.assertRaises(RuntimeError):
            load_pinned_manifest(self.manifest, "0" * 64)

    def test_valid_manifest_pin_loads(self):
        self.assertEqual(load_pinned_manifest(self.manifest, self.sha), self.data)

    @patch("tools.auren_session_start.collect_github_snapshot")
    def test_entrypoint_persists_ready_session(self, collect):
        collect.return_value = {
            "repository": "owner/repo", "default_branch": "main",
            "branch": "main", "head_sha": "head", "base_sha": "base",
            "state_version": "v1", "ci_status": "success", "files": {},
            "pull_requests": [], "known_failures": [], "open_tasks": [],
            "conflicts": [],
            "permissions": {"read": True, "write": False, "execute": False},
        }
        result = run_bootstrap(
            manifest_path=self.manifest, database_path=self.database,
            expected_manifest_sha256=self.sha, session_id="S-ENTRY",
            at="2026-11-20T04:00:00Z",
        )
        self.assertEqual(result["status"], "READY")
        self.assertTrue(self.database.exists())
        collect.assert_called_once()

    @patch("tools.auren_session_start.collect_github_snapshot")
    def test_invalid_manifest_pin_prevents_network_adapter_call(self, collect):
        with self.assertRaises(RuntimeError):
            run_bootstrap(
                manifest_path=self.manifest, database_path=self.database,
                expected_manifest_sha256="f" * 64, session_id="S-BLOCKED",
                at="2026-11-20T04:00:00Z",
            )
        collect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
