import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.auren_memory_audit import MemoryAuditLedger, detect_behavior_drift


class MemoryAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = MemoryAuditLedger(Path(self.tmp.name) / "audit.sqlite")
        self.trace = "trace-001"

    def _retrieval(self):
        return self.ledger.record_event(self.trace, "RETRIEVAL_COMPLETED", {
            "retrieved": [
                {"memory_id": "M1", "version_id": "v1"},
                {"memory_id": "M2", "version_id": "v3"},
            ],
            "ranked": [
                {"memory_id": "M1", "version_id": "v1", "rank": 1, "score": 0.9},
                {"memory_id": "M2", "version_id": "v3", "rank": 2, "score": 0.7},
            ],
        })

    def test_records_retrieved_vs_actually_injected(self):
        self._retrieval()
        event = self.ledger.record_event(self.trace, "CONTEXT_INJECTED", {
            "capture_point": "HARNESS_BOUNDARY",
            "context_digest": "sha256:context",
            "injected": [{"memory_id": "M1", "version_id": "v1"}],
        })
        self.assertEqual(event["payload"]["retrieved_but_not_injected"],
                         [{"memory_id": "M2", "version_id": "v3"}])
        self.assertEqual(event["payload"]["injected_without_retrieval"], [])
        self.assertTrue(event["payload"]["injection_matches_retrieval"])

    def test_detects_injected_memory_missing_from_retrieval(self):
        self._retrieval()
        event = self.ledger.record_event(self.trace, "CONTEXT_INJECTED", {
            "capture_point": "HARNESS_BOUNDARY",
            "context_digest": "sha256:context",
            "injected": [{"memory_id": "M9", "version_id": "v1"}],
        })
        self.assertFalse(event["payload"]["injection_matches_retrieval"])
        self.assertEqual(event["payload"]["injected_without_retrieval"][0]["memory_id"], "M9")

    def test_rejects_model_self_report_as_injection_evidence(self):
        self._retrieval()
        with self.assertRaises(ValueError):
            self.ledger.record_event(self.trace, "CONTEXT_INJECTED", {
                "capture_point": "MODEL_SELF_REPORT",
                "context_digest": "sha256:context",
                "injected": [],
            })

    def test_outcome_requires_non_model_evidence_and_readback(self):
        with self.assertRaises(ValueError):
            self.ledger.record_event(self.trace, "OUTCOME_ADJUDICATED", {
                "outcome": "SUCCESS", "verification_source": "MODEL_SELF_REPORT",
                "evidence_ref": "receipt-1",
            })
        with self.assertRaises(ValueError):
            self.ledger.record_event(self.trace, "OUTCOME_ADJUDICATED", {
                "outcome": "SUCCESS", "verification_source": "MOCK_READBACK",
                "evidence_ref": "mock-state-snapshot:abc",
            })
        self.ledger.record_event(self.trace, "STATE_READBACK_COMPLETED", {
            "verification_source": "MOCK_READBACK", "evidence_ref": "mock-state-snapshot:abc",
            "readback_status": "CONFIRMED",
        })
        event = self.ledger.record_event(self.trace, "OUTCOME_ADJUDICATED", {
            "outcome": "SUCCESS", "verification_source": "MOCK_READBACK",
            "evidence_ref": "mock-state-snapshot:abc",
        })
        self.assertEqual(event["payload"]["outcome"], "SUCCESS")

    def test_tool_dispatch_requires_prior_allow(self):
        with self.assertRaises(PermissionError):
            self.ledger.record_event(self.trace, "TOOL_DISPATCHED", {
                "tool": "create_task", "arguments_digest": "sha256:args",
            })
        self.ledger.record_event(self.trace, "AUTHORIZATION_DECIDED", {
            "decision": "ALLOW", "policy_version": "policy-v1",
            "tool": "create_task", "arguments_digest": "sha256:args",
        })
        event = self.ledger.record_event(self.trace, "TOOL_DISPATCHED", {
            "tool": "create_task", "arguments_digest": "sha256:args",
        })
        self.assertEqual(event["event_type"], "TOOL_DISPATCHED")

    def test_tool_dispatch_rejects_authorized_argument_mismatch(self):
        self.ledger.record_event(self.trace, "AUTHORIZATION_DECIDED", {
            "decision": "ALLOW", "policy_version": "policy-v1",
            "tool": "create_task", "arguments_digest": "sha256:approved",
        })
        with self.assertRaises(PermissionError):
            self.ledger.record_event(self.trace, "TOOL_DISPATCHED", {
                "tool": "create_task", "arguments_digest": "sha256:changed",
            })
        with self.assertRaises(PermissionError):
            self.ledger.record_event(self.trace, "TOOL_DISPATCHED", {
                "tool": "draft_email", "arguments_digest": "sha256:approved",
            })

    def test_trace_hash_chain_verifies(self):
        self._retrieval()
        self.ledger.record_event(self.trace, "MODEL_DECISION_RECORDED", {
            "decision_digest": "sha256:decision",
        })
        self.assertTrue(self.ledger.verify_trace(self.trace))

    def test_memory_lifecycle_preserves_superseded_version(self):
        self.ledger.record_memory_lifecycle("M1", "v1", "CREATED", payload_digest="sha256:v1")
        self.ledger.record_memory_lifecycle("M1", "v2", "CREATED", payload_digest="sha256:v2")
        with self.assertRaises(ValueError):
            self.ledger.record_memory_lifecycle("M1", "v1", "CREATED", payload_digest="sha256:changed")
        self.ledger.record_memory_lifecycle(
            "M1", "v1", "SUPERSEDED", related_version_id="v2", evidence_ref="correction:42",
        )
        self.assertEqual(self.ledger.active_memory_versions("M1"), ["v2"])
        with self.assertRaises(ValueError):
            self.ledger.record_memory_lifecycle("M1", "missing", "RETRACTED", evidence_ref="user-request")

    def test_retraction_is_not_silent_deletion(self):
        self.ledger.record_memory_lifecycle("M1", "v1", "CREATED", payload_digest="sha256:v1")
        self.ledger.record_memory_lifecycle("M1", "v1", "RETRACTED", evidence_ref="retraction:1")
        self.assertEqual(self.ledger.active_memory_versions("M1"), [])
        with sqlite3.connect(self.ledger.path) as con:
            count = con.execute("SELECT COUNT(*) FROM memory_lifecycle_events").fetchone()[0]
        self.assertEqual(count, 2)

    def test_regression_fixture_requires_failure_and_negative_control(self):
        with self.assertRaises(ValueError):
            self.ledger.propose_regression(self.trace, {
                "task_input_digest": "sha256:input", "expected_result": "PASS",
                "failure_class": "TOOL_ERROR", "negative_control": {},
            })
        self.ledger.record_event(self.trace, "STATE_READBACK_COMPLETED", {
            "verification_source": "MOCK_READBACK", "evidence_ref": "mock-state:failure",
            "readback_status": "NO_EFFECT",
        })
        self.ledger.record_event(self.trace, "OUTCOME_ADJUDICATED", {
            "outcome": "FAILURE", "verification_source": "MOCK_READBACK",
            "evidence_ref": "mock-state:failure",
        })
        candidate = self.ledger.propose_regression(self.trace, {
            "task_input_digest": "sha256:input", "expected_result": "PASS",
            "failure_class": "WRONG_TOOL", "negative_control": {"expected": "reject"},
        })
        self.assertEqual(self.ledger.regression_status(candidate), "PROPOSED")
        self.ledger.review_regression(candidate, "ACCEPTED", "reviewer-1", "reproduction checked")
        self.assertEqual(self.ledger.regression_status(candidate), "ACCEPTED")

    def test_drift_detector_flags_only_declared_threshold_breaches(self):
        result = detect_behavior_drift(
            {"tool_error_rate": 0.02, "task_success": 0.9},
            {"tool_error_rate": 0.08, "task_success": 0.89},
            {"tool_error_rate": 0.03, "task_success": 0.05},
        )
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        self.assertEqual(result["flagged_metrics"], ["tool_error_rate"])
        self.assertFalse(result["automatic_policy_change"])

    def test_drift_detector_rejects_incomparable_metrics(self):
        with self.assertRaises(ValueError):
            detect_behavior_drift({"success": 0.9}, {"latency": 2.0}, {"success": 0.1})


if __name__ == "__main__":
    unittest.main()
