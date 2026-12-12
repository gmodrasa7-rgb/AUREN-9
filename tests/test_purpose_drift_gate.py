import unittest

from tools.purpose_drift_gate import evaluate_record


def valid_record():
    return {
        "task_id": "task-001",
        "improvement_claim": False,
        "questions": {
            str(i): {"status": "PASS", "note": f"checked question {i}", "evidence_refs": [f"evidence-{i}"]}
            for i in range(1, 7)
        },
    }


class PurposeDriftGateTests(unittest.TestCase):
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

    def test_pass_without_evidence_is_rejected(self):
        record = valid_record()
        record["questions"]["1"]["evidence_refs"] = []
        with self.assertRaisesRegex(ValueError, "PASS requires"):
            evaluate_record(record)

    def test_open_without_gap_is_rejected(self):
        record = valid_record()
        record["questions"]["4"] = {"status": "OPEN", "note": "not checked"}
        with self.assertRaisesRegex(ValueError, "OPEN requires"):
            evaluate_record(record)

    def test_fail_without_action_is_rejected(self):
        record = valid_record()
        record["questions"]["3"] = {"status": "FAIL", "note": "stage conflation"}
        with self.assertRaisesRegex(ValueError, "FAIL requires"):
            evaluate_record(record)

    def test_missing_question_is_rejected(self):
        record = valid_record()
        del record["questions"]["6"]
        with self.assertRaisesRegex(ValueError, "question keys invalid"):
            evaluate_record(record)


if __name__ == "__main__":
    unittest.main()
