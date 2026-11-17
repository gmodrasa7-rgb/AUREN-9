import copy
import unittest

from tools.auren_benchmark_evidence import evaluate_repeated_benchmark


def run(run_id, task="t1", seed=1, status="PASS", model="m1", env="a"*64, evaluator="judge"):
    return {
        "run_id": run_id, "task_id": task, "model_id": model, "evaluator_id": evaluator,
        "prompt_sha256": "b"*64, "output_sha256": "c"*64,
        "environment_sha256": env, "taskset_version": "v1",
        "started_at": "2026-11-17T10:00:00+09:00", "seed": seed,
        "status": status, "latency_ms": 100 + seed, "cost_usd": 0.01,
    }


def payload():
    return {
        "minimum_repeats": 2,
        "baseline_runs": [run("b1", seed=1), run("b2", seed=2, status="FAIL")],
        "candidate_runs": [run("c1", seed=1, model="m2"), run("c2", seed=2, model="m2")],
    }


class RepeatedBenchmarkTests(unittest.TestCase):
    def test_repeated_runs_report_wilson_ci_and_nearest_rank_p95(self):
        result = evaluate_repeated_benchmark(payload())
        self.assertEqual(result["decision"], "ELIGIBLE_FOR_INDEPENDENT_REVIEW")
        self.assertEqual(result["baseline"]["t1"]["n"], 2)
        self.assertEqual(result["baseline"]["t1"]["pass_rate"], 0.5)
        self.assertEqual(result["baseline"]["t1"]["p95_latency_ms_nearest_rank"], 102)
        self.assertEqual(len(result["baseline"]["t1"]["pass_rate_wilson_95_ci"]), 2)

    def test_no_automatic_promotion(self):
        result = evaluate_repeated_benchmark(payload())
        self.assertFalse(result["automatic_promotion"])
        self.assertFalse(result["promotion_eligible"])

    def test_single_run_holds(self):
        data = payload()
        data["candidate_runs"].pop()
        self.assertEqual(evaluate_repeated_benchmark(data)["decision"], "HOLD")

    def test_seed_mismatch_holds(self):
        data = payload()
        data["candidate_runs"][1]["seed"] = 3
        self.assertFalse(evaluate_repeated_benchmark(data)["gates"]["paired_seed_coverage_matches"])

    def test_duplicate_seed_holds(self):
        data = payload()
        data["candidate_runs"][1]["seed"] = 1
        self.assertFalse(evaluate_repeated_benchmark(data)["gates"]["candidate_repeats_and_context_valid"])

    def test_task_coverage_mismatch_holds(self):
        data = payload()
        data["candidate_runs"] = [run("c1", task="other", seed=1), run("c2", task="other", seed=2)]
        self.assertFalse(evaluate_repeated_benchmark(data)["gates"]["task_coverage_matches"])

    def test_context_mismatch_holds(self):
        data = payload()
        data["candidate_runs"][1]["environment_sha256"] = "d"*64
        self.assertFalse(evaluate_repeated_benchmark(data)["gates"]["candidate_repeats_and_context_valid"])

    def test_invalid_hash_rejected(self):
        data = payload()
        data["candidate_runs"][0]["output_sha256"] = "not-a-hash"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            evaluate_repeated_benchmark(data)

    def test_naive_timestamp_rejected(self):
        data = payload()
        data["baseline_runs"][0]["started_at"] = "2026-11-17T10:00:00"
        with self.assertRaisesRegex(ValueError, "timezone"):
            evaluate_repeated_benchmark(data)

    def test_boolean_numeric_rejected(self):
        data = payload()
        data["candidate_runs"][0]["cost_usd"] = True
        with self.assertRaisesRegex(ValueError, "finite non-negative"):
            evaluate_repeated_benchmark(data)

    def test_duplicate_run_id_rejected(self):
        data = payload()
        data["candidate_runs"][1]["run_id"] = data["candidate_runs"][0]["run_id"]
        with self.assertRaisesRegex(ValueError, "duplicate run_id"):
            evaluate_repeated_benchmark(data)

    def test_artifact_readback_not_claimed(self):
        result = evaluate_repeated_benchmark(payload())
        self.assertFalse(result["assurance"]["artifact_bytes_read_back"])
        self.assertIn("not independently verified", result["interpretation_boundary"])

    def test_invalid_status_type_rejected(self):
        data = payload()
        data["candidate_runs"][0]["status"] = ["PASS"]
        with self.assertRaisesRegex(ValueError, "status must be PASS or FAIL"):
            evaluate_repeated_benchmark(data)

    def test_run_id_cannot_be_reused_across_cohorts(self):
        data = payload()
        data["candidate_runs"][0]["run_id"] = data["baseline_runs"][0]["run_id"]
        with self.assertRaisesRegex(ValueError, "reused across baseline and candidate"):
            evaluate_repeated_benchmark(data)


if __name__ == "__main__":
    unittest.main()
