import copy
import json
import unittest
from pathlib import Path

from tools.validate_migration_lineage import audit_registry
from tools.verify_migration_lineage_remote import verify_candidate, VerificationError

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads((ROOT / "database" / "migration_lineage.v2.json").read_text(encoding="utf-8"))


class MigrationLineageInventoryTests(unittest.TestCase):
    def test_current_v5_baseline_and_unresolved_inventory_pass(self):
        self.assertEqual(audit_registry(REGISTRY, ROOT), [])

    def test_unreviewed_canonical_version_assignment_is_rejected(self):
        data = copy.deepcopy(REGISTRY)
        data["candidates"][0]["canonical_version"] = 6
        self.assertIn("UNREVIEWED_CANONICAL_VERSION_ASSIGNED:9", audit_registry(data, ROOT))

    def test_stale_schema_snapshot_blob_is_rejected(self):
        data = copy.deepcopy(REGISTRY)
        data["baseline"]["schema_git_blob_sha1"] = "0" * 40
        self.assertIn("BASELINE_SCHEMA_BLOB_MISMATCH", audit_registry(data, ROOT))

    def test_core_and_sync_namespaces_must_remain_separate(self):
        data = copy.deepcopy(REGISTRY)
        next(x for x in data["candidates"] if x["source_pr"] == 66)["namespace"] = "schema_migrations"
        self.assertIn("SYNC_NAMESPACE_COLLISION", audit_registry(data, ROOT))

    def test_equivalent_candidate_schema_blobs_are_grouped(self):
        data = copy.deepcopy(REGISTRY)
        next(x for x in data["candidates"] if x["source_pr"] == 43)["git_blob_sha1"] = "f" * 40
        self.assertIn("EQUIVALENT_SOURCE_BLOB_GROUPS_CHANGED", audit_registry(data, ROOT))

    def test_production_migration_must_remain_disabled(self):
        data = copy.deepcopy(REGISTRY)
        data["policy"]["production_migration_authorized"] = True
        self.assertIn("POLICY_MISMATCH:production_migration_authorized", audit_registry(data, ROOT))

    def test_candidate_remote_identity_is_not_misrepresented(self):
        data = copy.deepcopy(REGISTRY)
        data["candidates"][0]["identity_verification"] = "REMOTE_VERIFIED"
        self.assertIn("CANDIDATE_IDENTITY_SCOPE_UNSAFE:9", audit_registry(data, ROOT))

    def test_malformed_candidate_identity_fails_closed(self):
        data = copy.deepcopy(REGISTRY)
        data["candidates"][0]["head"] = []
        self.assertIn("CANDIDATE_GIT_IDENTITY_INVALID:9", audit_registry(data, ROOT))

    def test_malformed_migration_entry_fails_closed(self):
        data = copy.deepcopy(REGISTRY)
        data["baseline"]["migrations"][0] = None
        self.assertIn("BASELINE_MIGRATION_SEQUENCE_INVALID", audit_registry(data, ROOT))

    def test_non_object_registry_fails_closed(self):
        self.assertEqual(audit_registry([], ROOT), ["REGISTRY_NOT_OBJECT"])

    def test_path_traversal_is_rejected(self):
        data = copy.deepcopy(REGISTRY)
        data["candidates"][0]["path"] = "../outside.sql"
        self.assertIn("CANDIDATE_PATH_UNSAFE:9", audit_registry(data, ROOT))


    def test_remote_verifier_accepts_exact_pr_commit_and_blob(self):
        candidate = {
            "source_pr": 9, "head": "a" * 40, "base": "c" * 40, "branch": "feature-x",
            "path": "database/schema.sql", "git_blob_sha1": "b" * 40,
        }
        def fake_fetch(url, token):
            if url.endswith("/pulls/9"):
                return {"head": {"sha": "a" * 40, "ref": "feature-x",
                                 "repo": {"full_name": "owner/repo"}},
                        "base": {"sha": "c" * 40}}
            if url.endswith("/commits/" + "a" * 40):
                return {"sha": "a" * 40}
            if url.endswith("/commits/" + "c" * 40):
                return {"sha": "c" * 40}
            if "/contents/database/schema.sql?" in url:
                return {"type": "file", "sha": "b" * 40}
            raise AssertionError(url)
        result = verify_candidate("owner/repo", candidate, "token", fake_fetch)
        self.assertEqual(result["status"], "REMOTE_VERIFIED")
        self.assertTrue(result["file_blob_matches"])

    def test_remote_verifier_rejects_changed_pr_head(self):
        candidate = {
            "source_pr": 9, "head": "a" * 40, "base": "c" * 40, "branch": "feature-x",
            "path": "database/schema.sql", "git_blob_sha1": "b" * 40,
        }
        def fake_fetch(url, token):
            return {"head": {"sha": "d" * 40, "ref": "feature-x", "repo": {"full_name": "owner/repo"}}, "base": {"sha": "c" * 40}}
        with self.assertRaisesRegex(VerificationError, "PR_HEAD_MISMATCH"):
            verify_candidate("owner/repo", candidate, "token", fake_fetch)

    def test_remote_verifier_rejects_changed_file_blob(self):
        candidate = {
            "source_pr": 9, "head": "a" * 40, "base": "c" * 40, "branch": "feature-x",
            "path": "database/schema.sql", "git_blob_sha1": "b" * 40,
        }
        def fake_fetch(url, token):
            if url.endswith("/pulls/9"):
                return {"head": {"sha": "a" * 40, "ref": "feature-x", "repo": {"full_name": "owner/repo"}}, "base": {"sha": "c" * 40}}
            if url.endswith("/commits/" + "a" * 40):
                return {"sha": "a" * 40}
            if url.endswith("/commits/" + "c" * 40):
                return {"sha": "c" * 40}
            return {"type": "file", "sha": "e" * 40}
        with self.assertRaisesRegex(VerificationError, "CANDIDATE_BLOB_SHA_MISMATCH"):
            verify_candidate("owner/repo", candidate, "token", fake_fetch)

    def test_remote_verifier_rejects_branch_mismatch(self):
        candidate = {
            "source_pr": 9, "head": "a" * 40, "base": "c" * 40, "branch": "feature-x",
            "path": "database/schema.sql", "git_blob_sha1": "b" * 40,
        }
        def fake_fetch(url, token):
            return {"head": {"sha": "a" * 40, "ref": "other-branch", "repo": {"full_name": "owner/repo"}}, "base": {"sha": "c" * 40}}
        with self.assertRaisesRegex(VerificationError, "PR_BRANCH_MISMATCH"):
            verify_candidate("owner/repo", candidate, "token", fake_fetch)



if __name__ == "__main__":
    unittest.main()
