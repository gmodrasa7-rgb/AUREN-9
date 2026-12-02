import json
import tempfile
import unittest
from pathlib import Path

from tools.validate_migration_registry import audit_registry


class MigrationRegistryGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "migrations").mkdir()
        (self.root / "migrations" / "V004.sql").write_text("SELECT 1;\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def valid_registry(self):
        import hashlib
        body = b"SELECT 1;\n"
        return {
            "policy": {
                "version_is_not_migration_identity": True,
                "require_sha256_checksum": True,
                "never_silently_ignore_version_collision": True,
                "production_migration_authorized": False,
            },
            "provisional_migrations": [
                {"canonical_version": 1, "migration_id": "base.one", "source": "main", "status": "EXISTING_BASELINE"},
                {"canonical_version": 2, "migration_id": "base.two", "source": "main", "status": "EXISTING_BASELINE"},
                {"canonical_version": 3, "migration_id": "base.three", "source": "main", "status": "EXISTING_BASELINE"},
                {"canonical_version": 4, "migration_id": "feature.four", "source_prs": [99],
                 "status": "PROPOSED", "migration_file": "migrations/V004.sql",
                 "sha256": hashlib.sha256(body).hexdigest()},
            ],
            "known_v4_collisions": [{"source_pr": 99, "original_version": 4}],
        }

    def test_valid_complete_registry_has_no_blockers(self):
        self.assertEqual(audit_registry(self.valid_registry(), self.root), [])

    def test_duplicate_version_is_blocked(self):
        data = self.valid_registry()
        data["provisional_migrations"].append(dict(data["provisional_migrations"][-1], migration_id="feature.other"))
        self.assertIn("DUPLICATE_CANONICAL_VERSION:4", audit_registry(data, self.root))

    def test_checksum_drift_is_blocked(self):
        data = self.valid_registry()
        data["provisional_migrations"][-1]["sha256"] = "0" * 64
        self.assertIn("MIGRATION_CHECKSUM_MISMATCH:4", audit_registry(data, self.root))

    def test_missing_source_mapping_is_blocked(self):
        data = self.valid_registry()
        data["provisional_migrations"][-1]["source_prs"] = []
        self.assertIn("UNMAPPED_V4_SOURCE_PR:99", audit_registry(data, self.root))

    def test_current_proposal_is_not_ready(self):
        registry_path = Path(__file__).resolve().parents[1] / "database" / "migration_registry.proposed.json"
        if registry_path.exists():
            data = json.loads(registry_path.read_text(encoding="utf-8"))
            blockers = audit_registry(data, Path(__file__).resolve().parents[1])
            self.assertTrue(blockers)
            self.assertIn("MIGRATION_FILE_NOT_FOUND:14:migrations/004_life_os_v1.sql", blockers)
            self.assertIn("MISSING_OR_INVALID_SHA256:14", blockers)


if __name__ == "__main__":
    unittest.main()
