import copy
import math
import unittest

from tools.auren_capability_eval import evaluate_capability_change


def row(task_id, family="reasoning", split="EXISTING", status="PASS", cost=0.10, latency=100):
    return {
        "task_id": task_id,
        "family": family,
        "split": split,
        "status": status,
        "cost_usd": cost,
        "latency_ms": latency,
    }


def payload():
    return {
        "baseline_results": [row("old-1"), row("old-2", family="retrieval")],
        "candidate_results": [
            row("old-1", cost=0.11, latency=105),
            row("old-2", family="retrieval", cost=0.11, latency=105),
            row("new-1", family="transfer", split="HELD_OUT", cost=0.12, latency=110),
            row("new-2", family="transfer", split="HELD_OUT", cost=0.12, latency=110),
        ],
        "metadata": {
            "baseline_environment_snapshot": "env-sha256:abc",
            "candidate_environment_snapshot": "env-sha256:abc",
            "baseline_taskset_version": "v1.2",
            "candidate_taskset_version": "v1.2",
            "baseline_budget_id": "budget-01",
            "candidate_budget_id": "budget-01",
            "matched_context_attested": True,
            "generator_id": "generator-A",
            "evaluator_id": "evaluator-B",
            "evaluator_independent": True,
            "minimum_heldout_pass_rate": 1.0,
            "max_cost_increase_pct": 20.0,
            "max_latency_increase_pct": 20.0,
        },
    }


class CapabilityEvaluationTests(unittest.TestCase):
    def test_complete_candidate_is_only_eligible_for_review(self):
        result = evaluate_capability_change(payload())
        self.assertEqual(result["decision"], "ELIGIBLE_FOR_INDEPENDENT_REVIEW")
        self.assertFalse(result["automatic_promotion"])
        self.assertFalse(result["promotion_eligible"])
        self.assertEqual(result["capability_retention"]["retention_rate_on_baseline_passes"], 1.0)

    def test_existing_regression_blocks_review(self):
        data = payload()
        data["candidate_results"][0]["status"] = "FAIL"
        result = evaluate_capability_change(data)
        self.assertEqual(result["decision"], "HOLD")
        self.assertEqual(result["capability_retention"]["regression_task_ids"], ["old-1"])
        self.assertIn("no_existing_capability_regressions", result["failed_gates"])

    def test_regression_by_family_is_reported(self):
        data = payload()
        data["candidate_results"][1]["status"] = "FAIL"
        result = evaluate_capability_change(data)
        self.assertEqual(result["capability_retention"]["by_family"]["retrieval"]["regressions"], 1)

    def test_missing_existing_task_blocks(self):
        data = payload()
        data["candidate_results"] = data["candidate_results"][1:]
        with self.assertRaisesRegex(ValueError, "task sets must match"):
            evaluate_capability_change(data)

    def test_extra_existing_task_blocks(self):
        data = payload()
        data["candidate_results"].append(row("unexpected"))
        with self.assertRaisesRegex(ValueError, "task sets must match"):
            evaluate_capability_change(data)

    def test_task_family_mismatch_blocks(self):
        data = payload()
        data["candidate_results"][0]["family"] = "other"
        with self.assertRaisesRegex(ValueError, "family mismatch"):
            evaluate_capability_change(data)

    def test_unobserved_existing_task_holds(self):
        data = payload()
        data["candidate_results"][0]["status"] = "UNVERIFIED"
        result = evaluate_capability_change(data)
        self.assertEqual(result["decision"], "HOLD")
        self.assertIn("old-1", result["capability_retention"]["unobserved_task_ids"])

    def test_heldout_failure_below_threshold_holds(self):
        data = payload()
        data["candidate_results"][-1]["status"] = "FAIL"
        result = evaluate_capability_change(data)
        self.assertEqual(result["decision"], "HOLD")
        self.assertEqual(result["heldout_transfer"]["pass_rate"], 0.5)

    def test_no_heldout_tasks_holds(self):
        data = payload()
        data["candidate_results"] = data["candidate_results"][:2]
        result = evaluate_capability_change(data)
        self.assertIn("heldout_transfer_observed", result["failed_gates"])

    def test_unverified_heldout_task_holds(self):
        data = payload()
        data["candidate_results"][-1]["status"] = "SKIPPED"
        result = evaluate_capability_change(data)
        self.assertIn("new-2", result["heldout_transfer"]["unobserved_task_ids"])
        self.assertIn("heldout_transfer_observed", result["failed_gates"])

    def test_evaluator_same_as_generator_holds(self):
        data = payload()
        data["metadata"]["evaluator_id"] = data["metadata"]["generator_id"]
        result = evaluate_capability_change(data)
        self.assertIn("independent_evaluator_attested", result["failed_gates"])

    def test_independence_not_attested_holds(self):
        data = payload()
        data["metadata"]["evaluator_independent"] = False
        result = evaluate_capability_change(data)
        self.assertIn("independent_evaluator_attested", result["failed_gates"])

    def test_unmatched_environment_holds(self):
        data = payload()
        data["metadata"]["candidate_environment_snapshot"] = "env-sha256:different"
        result = evaluate_capability_change(data)
        self.assertIn("matched_context_exact_match", result["failed_gates"])

    def test_missing_context_holds(self):
        data = payload()
        del data["metadata"]["candidate_budget_id"]
        result = evaluate_capability_change(data)
        self.assertEqual(result["missing_context"], ["candidate_budget_id"])
        self.assertIn("context_complete", result["failed_gates"])

    def test_cost_threshold_enforced(self):
        data = payload()
        data["metadata"]["max_cost_increase_pct"] = 5.0
        result = evaluate_capability_change(data)
        self.assertGreater(result["efficiency"]["cost_delta_pct"], 5.0)
        self.assertIn("cost_within_threshold", result["failed_gates"])

    def test_latency_threshold_enforced(self):
        data = payload()
        data["metadata"]["max_latency_increase_pct"] = 2.0
        result = evaluate_capability_change(data)
        self.assertGreater(result["efficiency"]["latency_delta_pct"], 2.0)
        self.assertIn("latency_within_threshold", result["failed_gates"])

    def test_missing_efficiency_threshold_holds(self):
        data = payload()
        del data["metadata"]["max_cost_increase_pct"]
        result = evaluate_capability_change(data)
        self.assertIn("cost_within_threshold", result["failed_gates"])

    def test_duplicate_task_ids_rejected(self):
        data = payload()
        data["candidate_results"].append(copy.deepcopy(data["candidate_results"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate task_id"):
            evaluate_capability_change(data)

    def test_baseline_heldout_rejected(self):
        data = payload()
        data["baseline_results"].append(row("baseline-new", split="HELD_OUT"))
        with self.assertRaisesRegex(ValueError, "EXISTING tasks only"):
            evaluate_capability_change(data)

    def test_nan_measurement_rejected(self):
        data = payload()
        data["candidate_results"][0]["cost_usd"] = math.nan
        with self.assertRaisesRegex(ValueError, "finite non-negative"):
            evaluate_capability_change(data)

    def test_boolean_measurement_rejected(self):
        data = payload()
        data["candidate_results"][0]["latency_ms"] = True
        with self.assertRaisesRegex(ValueError, "finite non-negative"):
            evaluate_capability_change(data)

    def test_invalid_heldout_threshold_rejected(self):
        data = payload()
        data["metadata"]["minimum_heldout_pass_rate"] = 1.1
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            evaluate_capability_change(data)

    def test_report_disclaims_external_verification(self):
        result = evaluate_capability_change(payload())
        self.assertEqual(result["assurance"]["external_measurement_verification"], "NOT_PERFORMED")
        self.assertIn("attestations", result["interpretation_boundary"])


if __name__ == "__main__":
    unittest.main()
