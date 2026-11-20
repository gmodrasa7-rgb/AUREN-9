import tempfile
import unittest
from pathlib import Path

from tools.auren_session_bootstrap import SessionLedger, validate_bootstrap


def fixture():
    manifest = {
        "schema_version": "1.0.0",
        "repository": "gmodrasa7-rgb/AUREN-9",
        "default_branch": "main",
        "expected_branch": "research/session-bootstrap-recovery-20261120",
        "expected_base_sha": "parent-sha",
        "required_artifacts": [{"path": "governance/policy.md", "sha": "policy-blob"}],
        "required_pr_stack": [{
            "number": 26, "head_sha": "policy-head", "base_sha": "assurance-head",
            "state": "open", "draft": True, "merged": False,
        }],
        "require_ci_success": True,
    }
    snapshot = {
        "repository": "gmodrasa7-rgb/AUREN-9",
        "default_branch": "main",
        "branch": "research/session-bootstrap-recovery-20261120",
        "head_sha": "current-head",
        "base_sha": "parent-sha",
        "state_version": "state-v1",
        "ci_status": "success",
        "files": {"governance/policy.md": "policy-blob"},
        "pull_requests": [{
            "number": 26, "head_sha": "policy-head", "base_sha": "assurance-head",
            "state": "open", "draft": True, "merged": False,
        }],
        "known_failures": [{"id": "F-1", "status": "unresolved"}],
        "open_tasks": [{"id": "T-1", "next": "inspect recovery adapter"}],
        "conflicts": [],
        "permissions": {"read": True, "write": False, "execute": False},
    }
    return manifest, snapshot


def closeout(**overrides):
    value = {
        "task_statuses": {"T-1": "PERSISTED_UNVERIFIED"},
        "preserved_failures": [{"id": "F-1", "status": "unresolved"}],
        "unresolved": ["recovery adapter not connected"],
        "verified_checks": [],
        "next_actions": ["connect trusted GitHub snapshot adapter"],
        "permissions_used": {"read": True, "write": False, "execute": False},
    }
    value.update(overrides)
    return value


class BootstrapValidationTests(unittest.TestCase):
    def test_valid_snapshot_is_admissible(self):
        manifest, snapshot = fixture()
        self.assertEqual(validate_bootstrap(manifest, snapshot), [])

    def test_missing_snapshot_fields_fail_closed(self):
        manifest, snapshot = fixture()
        del snapshot["known_failures"]
        self.assertTrue(any(x.startswith("SNAPSHOT_FIELDS_MISSING") for x in
                            validate_bootstrap(manifest, snapshot)))

    def test_stale_head_and_artifact_are_detected(self):
        manifest, snapshot = fixture()
        manifest["expected_head_sha"] = "old-head"
        snapshot["files"]["governance/policy.md"] = "new-blob"
        blockers = validate_bootstrap(manifest, snapshot)
        self.assertIn("STALE_HEAD_SHA", blockers)
        self.assertIn("REQUIRED_ARTIFACT_STALE:governance/policy.md", blockers)

    def test_conflicts_and_non_success_ci_block_start(self):
        manifest, snapshot = fixture()
        snapshot["conflicts"] = [{"fact": "goal", "values": ["A", "B"]}]
        snapshot["ci_status"] = "pending"
        blockers = validate_bootstrap(manifest, snapshot)
        self.assertIn("UNRESOLVED_STATE_CONFLICTS", blockers)
        self.assertIn("CI_NOT_VERIFIED_SUCCESS", blockers)

    def test_dependency_drift_is_detected(self):
        manifest, snapshot = fixture()
        snapshot["pull_requests"][0]["head_sha"] = "moved"
        self.assertIn("PR_DRIFT:26:head_sha", validate_bootstrap(manifest, snapshot))

    def test_write_or_execute_permission_blocks_bootstrap(self):
        manifest, snapshot = fixture()
        snapshot["permissions"]["write"] = True
        self.assertIn("BOOTSTRAP_PERMISSION_EXCEEDS_READ_ONLY",
                      validate_bootstrap(manifest, snapshot))

    def test_missing_read_permission_blocks_bootstrap(self):
        manifest, snapshot = fixture()
        snapshot["permissions"]["read"] = False
        self.assertIn("BOOTSTRAP_READ_PERMISSION_UNCONFIRMED",
                      validate_bootstrap(manifest, snapshot))

    def test_invalid_manifest_raises(self):
        with self.assertRaises(ValueError):
            validate_bootstrap({"schema_version": "old"}, {})


class SessionLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "sessions.sqlite"
        self.ledger = SessionLedger(self.db)
        self.manifest, self.snapshot = fixture()

    def tearDown(self):
        self.tmp.cleanup()

    def test_start_is_durable_and_idempotent(self):
        first = self.ledger.start(session_id="S-1", manifest=self.manifest,
                                  snapshot=self.snapshot, at="2026-11-20T04:00:00Z")
        again = self.ledger.start(session_id="S-1", manifest=self.manifest,
                                  snapshot=self.snapshot, at="2026-11-20T04:00:00Z")
        self.assertEqual(first["status"], "READY")
        self.assertTrue(again["idempotent_replay"])
        self.assertEqual(self.ledger.recover()["interrupted_session_ids"], ["S-1"])

    def test_session_id_cannot_be_reused_with_different_state(self):
        self.ledger.start(session_id="S-1", manifest=self.manifest,
                          snapshot=self.snapshot, at="2026-11-20T04:00:00Z")
        changed = dict(self.snapshot, head_sha="different")
        with self.assertRaises(ValueError):
            self.ledger.start(session_id="S-1", manifest=self.manifest,
                              snapshot=changed, at="2026-11-20T04:01:00Z")

    def test_blocked_bootstrap_cannot_be_closed(self):
        changed = dict(self.snapshot, conflicts=[{"id": "C-1"}])
        result = self.ledger.start(session_id="S-1", manifest=self.manifest,
                                   snapshot=changed, at="2026-11-20T04:00:00Z")
        self.assertEqual(result["status"], "BLOCKED")
        with self.assertRaises(PermissionError):
            self.ledger.close(session_id="S-1", closeout=closeout(),
                              at="2026-11-20T04:02:00Z")

    def test_closeout_cannot_omit_prior_failures(self):
        self.ledger.start(session_id="S-1", manifest=self.manifest,
                          snapshot=self.snapshot, at="2026-11-20T04:00:00Z")
        with self.assertRaises(PermissionError):
            self.ledger.close(session_id="S-1",
                              closeout=closeout(preserved_failures=[]),
                              at="2026-11-20T04:02:00Z")

    def test_open_tasks_require_next_action(self):
        self.ledger.start(session_id="S-1", manifest=self.manifest,
                          snapshot=self.snapshot, at="2026-11-20T04:00:00Z")
        with self.assertRaises(PermissionError):
            self.ledger.close(session_id="S-1", closeout=closeout(next_actions=[]),
                              at="2026-11-20T04:02:00Z")

    def test_unverified_work_cannot_be_promoted_without_proof(self):
        self.ledger.start(session_id="S-1", manifest=self.manifest,
                          snapshot=self.snapshot, at="2026-11-20T04:00:00Z")
        with self.assertRaises(PermissionError):
            self.ledger.close(session_id="S-1", closeout=closeout(
                task_statuses={"T-1": "PERSISTED_AND_VERIFIED"}),
                at="2026-11-20T04:02:00Z")

    def test_every_recovered_open_task_must_be_classified(self):
        self.ledger.start(session_id="S-1", manifest=self.manifest,
                          snapshot=self.snapshot, at="2026-11-20T04:00:00Z")
        with self.assertRaises(PermissionError):
            self.ledger.close(session_id="S-1", closeout=closeout(task_statuses={}),
                              at="2026-11-20T04:02:00Z")

    def test_verified_work_requires_independent_readback_and_tests(self):
        self.ledger.start(session_id="S-1", manifest=self.manifest,
                          snapshot=self.snapshot, at="2026-11-20T04:00:00Z")
        proof = [{"task_id": "T-1", "independent_readback": True, "tests_passed": True}]
        result = self.ledger.close(session_id="S-1", closeout=closeout(
            task_statuses={"T-1": "PERSISTED_AND_VERIFIED"},
            verified_checks=proof), at="2026-11-20T04:02:00Z")
        self.assertEqual(result["status"], "CLOSED")

    def test_closeout_is_idempotent_and_recovered(self):
        self.ledger.start(session_id="S-1", manifest=self.manifest,
                          snapshot=self.snapshot, at="2026-11-20T04:00:00Z")
        first = self.ledger.close(session_id="S-1", closeout=closeout(),
                                  at="2026-11-20T04:02:00Z")
        again = self.ledger.close(session_id="S-1", closeout=closeout(),
                                  at="2026-11-20T04:03:00Z")
        self.assertFalse(first["idempotent_replay"])
        self.assertTrue(again["idempotent_replay"])
        recovered = self.ledger.recover()
        self.assertEqual(recovered["sessions"][0]["status"], "CLOSED")
        self.assertEqual(recovered["interrupted_session_ids"], [])

    def test_closeout_conflict_is_rejected(self):
        self.ledger.start(session_id="S-1", manifest=self.manifest,
                          snapshot=self.snapshot, at="2026-11-20T04:00:00Z")
        self.ledger.close(session_id="S-1", closeout=closeout(),
                          at="2026-11-20T04:02:00Z")
        with self.assertRaises(ValueError):
            self.ledger.close(session_id="S-1",
                              closeout=closeout(unresolved=["different"]),
                              at="2026-11-20T04:03:00Z")

    def test_event_history_is_append_only(self):
        self.ledger.start(session_id="S-1", manifest=self.manifest,
                          snapshot=self.snapshot, at="2026-11-20T04:00:00Z")
        import sqlite3
        with sqlite3.connect(self.db) as con:
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("UPDATE session_events SET event_type='SESSION_CLOSED'")
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("DELETE FROM session_events")


if __name__ == "__main__":
    unittest.main()
