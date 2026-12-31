"""Regression tests for archive manifest validation."""
import copy
import json
import unittest
from pathlib import Path

from tools.validate_archive_manifest import validate_manifest


ROOT = Path(__file__).resolve().parents[1]


class ArchiveManifestValidatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads((ROOT / "archive/archive_manifest.schema.json").read_text(encoding="utf-8"))
        cls.manifest = json.loads((ROOT / "archive/snapshots/2026-12-20.open-pull-requests.json").read_text(encoding="utf-8"))

    def test_checked_in_snapshot_is_valid(self):
        self.assertEqual(validate_manifest(self.manifest, self.schema), [])

    def test_duplicate_pull_request_identity_is_rejected(self):
        broken = copy.deepcopy(self.manifest)
        broken["pull_requests"].append(copy.deepcopy(broken["pull_requests"][0]))
        broken["inventory_summary"]["total_open_pull_requests"] += 1
        broken["inventory_summary"]["by_repository"][broken["pull_requests"][0]["repository"]] += 1
        self.assertIn("pull_requests: duplicate (repository, number) identity", validate_manifest(broken, self.schema))

    def test_repository_count_mismatch_is_rejected(self):
        broken = copy.deepcopy(self.manifest)
        broken["inventory_summary"]["by_repository"][broken["repositories"][0]["full_name"]] += 1
        self.assertIn("inventory_summary.by_repository does not match actual repository counts", validate_manifest(broken, self.schema))

    def test_unknown_repository_is_rejected(self):
        broken = copy.deepcopy(self.manifest)
        broken["pull_requests"][0]["repository"] = "unknown/repository"
        errors = validate_manifest(broken, self.schema)
        self.assertTrue(any("unknown repositories" in error for error in errors))

    def test_unexpected_record_property_is_rejected(self):
        broken = copy.deepcopy(self.manifest)
        broken["pull_requests"][0]["unreviewed_note"] = "unexpected"
        errors = validate_manifest(broken, self.schema)
        self.assertTrue(any("Additional properties are not allowed" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
