import unittest
from urllib.parse import urlsplit, parse_qs

from tools.auren_github_snapshot import (
    GitHubSnapshotError, collect_github_snapshot,
)
from tools.auren_session_bootstrap import validate_bootstrap


MANIFEST = {
    "schema_version": "1.0.0",
    "state_version": "state-v1",
    "repository": "owner/repo",
    "default_branch": "main",
    "expected_branch": "feature/session",
    "expected_base_sha": "base-26",
    "current_pr_number": 27,
    "required_artifacts": [{"path": "governance/policy.md", "sha": "blob-policy"}],
    "required_pr_stack": [{
        "number": 26, "head_sha": "head-26", "base_sha": "base-25",
        "state": "open", "draft": True, "merged": False,
    }],
    "recovery_state": {
        "known_failures": [{"id": "F1"}],
        "open_tasks": [{"id": "T1", "next": "continue"}],
        "conflicts": [],
    },
    "require_ci_success": True,
}


def fake_api(*, current_head="head-27", current_pr_head="head-27",
             checks=None, branch="feature/session", current_base="base-26"):
    calls = []

    def get(url, token):
        calls.append((url, token))
        path = urlsplit(url).path
        if path == "/repos/owner/repo":
            return {"default_branch": "main"}
        if path.endswith("/branches/feature%2Fsession") or path.endswith("/branches/feature/session"):
            return {"commit": {"sha": current_head}}
        if path.endswith("/pulls/27"):
            return {
                "head": {"ref": branch, "sha": current_pr_head},
                "base": {"sha": current_base},
                "state": "open", "draft": True, "merged": False,
            }
        if path.endswith("/pulls/26"):
            return {
                "head": {"sha": "head-26"},
                "base": {"sha": "base-25"},
                "state": "open", "draft": True, "merged": False,
            }
        if path.endswith("/contents/governance/policy.md"):
            return {"sha": "blob-policy"}
        if path.endswith("/commits/head-27/check-runs"):
            return {"check_runs": checks if checks is not None else [
                {"name": "unittest", "status": "completed", "conclusion": "success",
                 "started_at": "2026-11-20T04:00:00Z"}
            ]}
        raise AssertionError("unexpected API request: " + url)

    return get, calls


class GitHubSnapshotAdapterTests(unittest.TestCase):
    def test_collects_live_read_only_snapshot_accepted_by_bootstrap(self):
        get, calls = fake_api()
        snapshot = collect_github_snapshot(MANIFEST, token="test-token", get_json=get)
        self.assertEqual(validate_bootstrap(MANIFEST, snapshot), [])
        self.assertTrue(snapshot["permissions"]["authenticated"])
        self.assertFalse(snapshot["permissions"]["write"])
        self.assertFalse(snapshot["permissions"]["execute"])
        self.assertEqual(snapshot["known_failures"], [{"id": "F1"}])
        self.assertTrue(all(token == "test-token" for _, token in calls))

    def test_branch_and_pr_head_disagreement_fails_closed(self):
        get, _ = fake_api(current_head="new-head", current_pr_head="old-head")
        with self.assertRaises(GitHubSnapshotError):
            collect_github_snapshot(MANIFEST, get_json=get)

    def test_wrong_current_pr_branch_fails_closed(self):
        get, _ = fake_api(branch="another-branch")
        with self.assertRaises(GitHubSnapshotError):
            collect_github_snapshot(MANIFEST, get_json=get)

    def test_missing_checks_are_pending_not_success(self):
        get, _ = fake_api(checks=[])
        snapshot = collect_github_snapshot(MANIFEST, get_json=get)
        self.assertEqual(snapshot["ci_status"], "pending")
        self.assertIn("CI_NOT_VERIFIED_SUCCESS", validate_bootstrap(MANIFEST, snapshot))

    def test_latest_attempt_per_check_name_is_used(self):
        checks = [
            {"name": "unittest", "status": "completed", "conclusion": "failure",
             "started_at": "2026-11-20T03:00:00Z"},
            {"name": "unittest", "status": "completed", "conclusion": "success",
             "started_at": "2026-11-20T04:00:00Z"},
        ]
        get, _ = fake_api(checks=checks)
        snapshot = collect_github_snapshot(MANIFEST, get_json=get)
        self.assertEqual(snapshot["ci_status"], "success")

    def test_any_latest_failed_check_blocks(self):
        checks = [
            {"name": "unittest", "status": "completed", "conclusion": "success",
             "started_at": "2026-11-20T04:00:00Z"},
            {"name": "security", "status": "completed", "conclusion": "failure",
             "started_at": "2026-11-20T04:00:00Z"},
        ]
        get, _ = fake_api(checks=checks)
        snapshot = collect_github_snapshot(MANIFEST, get_json=get)
        self.assertEqual(snapshot["ci_status"], "failure")
        self.assertIn("CI_NOT_VERIFIED_SUCCESS", validate_bootstrap(MANIFEST, snapshot))

    def test_truncated_check_run_page_fails_closed(self):
        checks = [{"name": "unittest", "status": "completed", "conclusion": "success",
                   "started_at": "2026-11-20T04:00:00Z"}]
        get, _ = fake_api(checks=checks)
        original = get
        def truncated(url, token):
            result = original(url, token)
            if url.endswith("/check-runs?per_page=100"):
                result["total_count"] = 101
            return result
        with self.assertRaises(GitHubSnapshotError):
            collect_github_snapshot(MANIFEST, get_json=truncated)

    def test_main_runtime_manifest_does_not_require_a_pull_request(self):
        manifest = dict(MANIFEST)
        manifest.pop("current_pr_number")
        manifest.pop("expected_base_sha")
        manifest["expected_branch"] = "main"
        manifest["required_pr_stack"] = []
        def get(url, token):
            path = urlsplit(url).path
            if path == "/repos/owner/repo":
                return {"default_branch": "main"}
            if path.endswith("/branches/main"):
                return {"commit": {"sha": "main-head"}}
            if path.endswith("/contents/governance/policy.md"):
                return {"sha": "blob-policy"}
            if path.endswith("/commits/main-head/check-runs"):
                return {"check_runs": [{
                    "name": "unittest", "status": "completed", "conclusion": "success",
                    "started_at": "2026-11-20T04:00:00Z"
                }]}
            raise AssertionError("unexpected request " + url)
        snapshot = collect_github_snapshot(manifest, get_json=get)
        self.assertEqual(snapshot["branch"], "main")
        self.assertEqual(snapshot["base_sha"], "main-head")
        self.assertEqual(snapshot["pull_requests"], [])
        self.assertEqual(validate_bootstrap(manifest, snapshot), [])

    def test_invalid_manifest_fails_before_network(self):
        with self.assertRaises(ValueError):
            collect_github_snapshot({"repository": "bad"}, get_json=lambda *_: {})


if __name__ == "__main__":
    unittest.main()
