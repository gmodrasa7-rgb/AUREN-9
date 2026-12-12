import json
import unittest
from pathlib import Path

from tools.purpose_drift_gate import evaluate_record


def valid_record():
    questions = {
        "1": {
            "status": "PASS", "note": "direct contribution established",
            "evidence_refs": ["objective-record"],
            "contribution": {
                "top_level_objective": "sustain research continuity",
                "causal_path": "reduce repeated task failures",
                "expected_outcome": "fewer unverified task completions",
            },
        },
        "2": {
            "status": "PASS", "note": "canonical prior work reconciled",
            "evidence_refs": ["prior-work-index"],
            "recovery": {
                "recovered_refs": ["canonical-spec", "prior-failure-log"],
                "reconciliation_note": "existing records reused; no duplicate project created",
            },
        },
        "3": {
            "status": "PASS", "note": "workflow stages explicitly separated",
            "evidence_refs": ["task-stage-log"],
            "stage_states": {
                "research": "DONE", "design": "DONE", "execution": "IN_PROGRESS",
                "external_readback": "NOT_STARTED", "independent_verification": "NOT_STARTED",
            },
        },
        "4": {
            "status": "PASS", "note": "measured against a fixed baseline",
            "evidence_refs": ["measurement-receipt"],
            "measurement": {
                "metric": "failure rate",
                "unit": "failures per task",
                "baseline_value": 0.4,
                "denominator": 30,
                "post_change_value": 0.2,
                "post_change_denominator": 30,
                "direction": "LOWER_IS_BETTER",
                "environment": "fixed test harness v1",
            },
        },
        "5": {
            "status": "PASS", "note": "known unknowns and failed checks reviewed",
            "evidence_refs": ["unknowns-register"], "open_items": [],
        },
        "6": {
            "status": "PASS", "note": "simpler alternatives compared",
            "evidence_refs": ["alternatives-review"],
            "alternatives_considered": ["manual checklist", "single JSON gate"],
            "selected_reason": "single gate is testable and lower maintenance",
        },
    }
    return {"task_id": "task-001", "improvement_claim": False, "questions": questions}


class PurposeDriftGateTests(unittest.TestCase):
    def test_applied_implementation_record_is_gated(self):
        record_path = Path(__file__).resolve().parents[1] / "research" / "purpose_drift_gate_implementation_20261212.json"
        record = json.loads(record_path.read_text(encoding="utf-8"))
        result = evaluate_record(record)
        self.assertEqual(result["decision"], "PROCEED_WITH_RECORDED_CONDITIONS")
        self.assertFalse(result["improvement_claim_allowed"])
        self.assertTrue(result["open_unknowns_must_remain_visible"])

    def test_all_pass_allows_progress(self):
        result = evaluate_record(valid_record())
        self.assertEqual(result["decision"], "PROCEED_WITH_RECORDED_CONDITIONS")
        self.assertTrue(result["scope_expansion_allowed"])
        self.assertTrue(result["improvement_claim_allowed"])

    def test_q1_to_q3_fail_blocks_scope_expansion(self):
        record = valid_record()
        record["questions"]["2"] = {
            "status": "FAIL", "note": "prior work not recovered",
            "corrective_action": "recover canonical records",
        }
        result = evaluate_record(record)
        self.assertEqual(result["decision"], "BLOCK_AND_CORRECT")
        self.assertFalse(result["scope_expansion_allowed"])

    def test_q1_to_q3_open_pauses(self):
        record = valid_record()
        record["questions"]["1"] = {
            "status": "OPEN", "note": "outcome path unclear",
            "evidence_gap": "no user-relevant outcome baseline",
        }
        self.assertEqual(evaluate_record(record)["decision"], "PAUSE_PENDING_REQUIRED_EVIDENCE")

    def test_q4_open_blocks_improvement_claim_only(self):
        record = valid_record()
        record["questions"]["4"] = {
            "status": "OPEN", "note": "no before-after measurement",
            "evidence_gap": "baseline and post-change sample missing",
        }
        record["improvement_claim"] = True
        result = evaluate_record(record)
        self.assertFalse(result["improvement_claim_allowed"])
        self.assertIn("IMPROVEMENT_CLAIM_NOT_SUPPORTED_BY_Q4", result["blockers"])

    def test_q5_open_remains_visible(self):
        record = valid_record()
        record["questions"]["5"] = {
            "status": "OPEN", "note": "some external states unobserved",
            "evidence_gap": "external source read-back unavailable",
        }
        result = evaluate_record(record)
        self.assertTrue(result["open_unknowns_must_remain_visible"])
        self.assertEqual(result["decision"], "PROCEED_WITH_RECORDED_CONDITIONS")

    def test_q5_pass_requires_explicit_open_items_inventory(self):
        record = valid_record()
        del record["questions"]["5"]["open_items"]
        with self.assertRaisesRegex(ValueError, "open_items"):
            evaluate_record(record)

    def test_q5_fail_blocks_unknown_closure(self):
        record = valid_record()
        record["questions"]["5"] = {
            "status": "FAIL", "note": "unknown was declared resolved without evidence",
            "corrective_action": "reopen the unknown and restore provenance",
        }
        self.assertEqual(evaluate_record(record)["decision"], "BLOCK_AND_CORRECT")

    def test_q6_fail_redirects(self):
        record = valid_record()
        record["questions"]["6"] = {
            "status": "FAIL", "note": "simpler method is demonstrably better",
            "corrective_action": "switch to the simpler method",
        }
        self.assertEqual(
            evaluate_record(record)["decision"],
            "REDIRECT_TO_SIMPLER_OR_MORE_EFFECTIVE_ALTERNATIVE",
        )

    def test_q1_open_takes_precedence_over_q6_redirect(self):
        record = valid_record()
        record["questions"]["1"] = {
            "status": "OPEN", "note": "purpose link not yet evidenced",
            "evidence_gap": "causal path requires confirmation",
        }
        record["questions"]["6"] = {
            "status": "FAIL", "note": "simpler alternative may be better",
            "corrective_action": "compare alternatives after purpose is recovered",
        }
        self.assertEqual(evaluate_record(record)["decision"], "PAUSE_PENDING_REQUIRED_EVIDENCE")

    def test_unrecognized_status_type_is_rejected(self):
        record = valid_record()
        record["questions"]["1"]["status"] = []
        with self.assertRaisesRegex(ValueError, "status must be"):
            evaluate_record(record)

    def test_pass_without_evidence_is_rejected(self):
        record = valid_record()
        record["questions"]["1"]["evidence_refs"] = []
        with self.assertRaisesRegex(ValueError, "PASS requires"):
            evaluate_record(record)

    def test_q4_pass_rejects_no_improvement(self):
        record = valid_record()
        record["questions"]["4"]["measurement"]["post_change_value"] = 0.4
        with self.assertRaisesRegex(ValueError, "must improve against baseline"):
            evaluate_record(record)

    def test_q4_pass_rejects_worsening_metric(self):
        record = valid_record()
        record["questions"]["4"]["measurement"]["post_change_value"] = 0.5
        with self.assertRaisesRegex(ValueError, "must improve against baseline"):
            evaluate_record(record)
    def test_q4_pass_without_denominator_is_rejected(self):
        record = valid_record()
        del record["questions"]["4"]["measurement"]["denominator"]
        with self.assertRaisesRegex(ValueError, "denominator"):
            evaluate_record(record)

    def test_q3_pass_without_all_stage_states_is_rejected(self):
        record = valid_record()
        del record["questions"]["3"]["stage_states"]["independent_verification"]
        with self.assertRaisesRegex(ValueError, "five distinct stage_states"):
            evaluate_record(record)

    def test_q6_pass_without_alternatives_is_rejected(self):
        record = valid_record()
        record["questions"]["6"]["alternatives_considered"] = []
        with self.assertRaisesRegex(ValueError, "alternatives_considered"):
            evaluate_record(record)

    def test_open_without_gap_is_rejected(self):
        record = valid_record()
        record["questions"]["4"] = {"status": "OPEN", "note": "not checked"}
        with self.assertRaisesRegex(ValueError, "evidence_gap"):
            evaluate_record(record)

    def test_fail_without_action_is_rejected(self):
        record = valid_record()
        record["questions"]["3"] = {"status": "FAIL", "note": "stage conflation"}
        with self.assertRaisesRegex(ValueError, "corrective_action"):
            evaluate_record(record)

    def test_missing_question_is_rejected(self):
        record = valid_record()
        del record["questions"]["6"]
        with self.assertRaisesRegex(ValueError, "question keys invalid"):
            evaluate_record(record)


if __name__ == "__main__":
    unittest.main()
