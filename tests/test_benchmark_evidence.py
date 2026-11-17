import unittest

from tools.auren_benchmark_evidence import evaluate_repeated_benchmark


def run(run_id, task="t1", family="reasoning", seed=1, status="PASS", model="m1", env="a"*64):
    return {
        "run_id": run_id, "task_id": task, "task_family": family,
        "model_id": model, "evaluator_id": "blind-judge-v1",
        "benchmark_id": "auren-core", "benchmark_version": "2026-11-17.1",
        "taskset_version": "tasks-v1", "prompt_sha256": "b"*64,
        "output_sha256": "c"*64, "environment_sha256": env,
        "artifact_sha256": "d"*64, "artifact_uri": f"file:///evidence/{run_id}.json",
        "contamination_review_status": "REVIEWED",
        "contamination_review_ref": "review://contamination/2026-11",
        "evaluator_blinded": True, "blind_protocol_ref": "protocol://blind-v1",
        "started_at": "2026-11-17T10:00:00+09:00", "seed": seed,
        "status": status, "latency_ms": 100 + seed, "cost_usd": 0.01,
    }


def payload():
    return {
        "minimum_repeats": 2, "minimum_tasks": 2, "minimum_families": 2,
        "bootstrap_resamples": 1000, "bootstrap_seed": 7,
        "baseline_runs": [
            run("b1", seed=1), run("b2", seed=2, status="FAIL"),
            run("b3", task="t2", family="planning", seed=1),
            run("b4", task="t2", family="planning", seed=2),
        ],
        "candidate_runs": [
            run("c1", seed=1, model="m2"), run("c2", seed=2, model="m2"),
            run("c3", task="t2", family="planning", seed=1, model="m2"),
            run("c4", task="t2", family="planning", seed=2, model="m2"),
        ],
    }


class RepeatedBenchmarkTests(unittest.TestCase):
    def test_clustered_interval_and_p95(self):
        result = evaluate_repeated_benchmark(payload())
        self.assertEqual(result["decision"], "ELIGIBLE_FOR_INDEPENDENT_REVIEW")
        self.assertEqual(result["baseline"]["t1"]["pass_rate"], 0.5)
        self.assertEqual(result["baseline"]["t1"]["p95_latency_ms_nearest_rank"], 102)
        self.assertEqual(result["paired_task_cluster_analysis"]["task_clusters"], 2)
        self.assertEqual(len(result["paired_task_cluster_analysis"]["percentile_95_ci"]), 2)

    def test_bootstrap_is_deterministic(self):
        self.assertEqual(evaluate_repeated_benchmark(payload())["paired_task_cluster_analysis"],
                         evaluate_repeated_benchmark(payload())["paired_task_cluster_analysis"])

    def test_no_automatic_promotion(self):
        result = evaluate_repeated_benchmark(payload())
        self.assertFalse(result["automatic_promotion"])
        self.assertFalse(result["promotion_eligible"])

    def test_single_run_holds(self):
        data = payload(); data["candidate_runs"].pop()
        self.assertEqual(evaluate_repeated_benchmark(data)["decision"], "HOLD")

    def test_seed_mismatch_holds(self):
        data = payload(); data["candidate_runs"][1]["seed"] = 3
        self.assertFalse(evaluate_repeated_benchmark(data)["gates"]["paired_seed_coverage_matches"])

    def test_duplicate_seed_holds(self):
        data = payload(); data["candidate_runs"][1]["seed"] = 1
        self.assertFalse(evaluate_repeated_benchmark(data)["gates"]["minimum_repeats_and_task_context_valid"])

    def test_task_coverage_mismatch_holds(self):
        data = payload()
        data["candidate_runs"] = [run("c1", task="other", seed=1, model="m2"),
                                  run("c2", task="other", seed=2, model="m2")]
        self.assertFalse(evaluate_repeated_benchmark(data)["gates"]["task_coverage_matches"])

    def test_context_mismatch_within_cohort_holds(self):
        data = payload(); data["candidate_runs"][1]["environment_sha256"] = "e"*64
        self.assertFalse(evaluate_repeated_benchmark(data)["gates"]["global_context_consistent_within_each_cohort"])

    def test_cross_cohort_context_mismatch_holds(self):
        data = payload()
        for row in data["candidate_runs"]: row["environment_sha256"] = "e"*64
        result = evaluate_repeated_benchmark(data)
        self.assertFalse(result["gates"]["cross_cohort_context_matches"])
        self.assertEqual(result["decision"], "HOLD")

    def test_task_family_relabeling_holds(self):
        data = payload()
        for row in data["candidate_runs"]:
            if row["task_id"] == "t1": row["task_family"] = "other"
        self.assertFalse(evaluate_repeated_benchmark(data)["gates"]["cross_cohort_context_matches"])

    def test_insufficient_task_clusters_holds(self):
        data = payload(); data["minimum_tasks"] = 3
        self.assertEqual(evaluate_repeated_benchmark(data)["decision"], "HOLD")

    def test_insufficient_task_families_holds(self):
        data = payload()
        for row in data["baseline_runs"] + data["candidate_runs"]: row["task_family"] = "reasoning"
        result = evaluate_repeated_benchmark(data)
        self.assertFalse(result["gates"]["minimum_task_families_met"])

    def test_unreviewed_contamination_rejected(self):
        data = payload(); data["candidate_runs"][0]["contamination_review_status"] = "UNKNOWN"
        with self.assertRaisesRegex(ValueError, "contamination review"): evaluate_repeated_benchmark(data)

    def test_unblinded_evaluator_rejected(self):
        data = payload(); data["candidate_runs"][0]["evaluator_blinded"] = False
        with self.assertRaisesRegex(ValueError, "evaluator_blinded"): evaluate_repeated_benchmark(data)

    def test_invalid_hash_rejected(self):
        data = payload(); data["candidate_runs"][0]["output_sha256"] = "bad"
        with self.assertRaisesRegex(ValueError, "SHA-256"): evaluate_repeated_benchmark(data)

    def test_artifact_hash_required(self):
        data = payload(); data["baseline_runs"][0]["artifact_sha256"] = "bad"
        with self.assertRaisesRegex(ValueError, "SHA-256"): evaluate_repeated_benchmark(data)

    def test_naive_timestamp_rejected(self):
        data = payload(); data["baseline_runs"][0]["started_at"] = "2026-11-17T10:00:00"
        with self.assertRaisesRegex(ValueError, "timezone"): evaluate_repeated_benchmark(data)

    def test_boolean_numeric_rejected(self):
        data = payload(); data["candidate_runs"][0]["cost_usd"] = True
        with self.assertRaisesRegex(ValueError, "finite non-negative"): evaluate_repeated_benchmark(data)

    def test_invalid_status_type_rejected(self):
        data = payload(); data["candidate_runs"][0]["status"] = ["PASS"]
        with self.assertRaisesRegex(ValueError, "status must be PASS or FAIL"): evaluate_repeated_benchmark(data)

    def test_duplicate_run_id_rejected(self):
        data = payload(); data["candidate_runs"][1]["run_id"] = data["candidate_runs"][0]["run_id"]
        with self.assertRaisesRegex(ValueError, "duplicate run_id"): evaluate_repeated_benchmark(data)

    def test_cross_cohort_run_id_reuse_rejected(self):
        data = payload(); data["candidate_runs"][0]["run_id"] = data["baseline_runs"][0]["run_id"]
        with self.assertRaisesRegex(ValueError, "reused across baseline and candidate"): evaluate_repeated_benchmark(data)

    def test_artifact_readback_not_claimed(self):
        result = evaluate_repeated_benchmark(payload())
        self.assertFalse(result["assurance"]["artifact_bytes_read_back"])
        self.assertIn("not independently verified", result["interpretation_boundary"])

    def test_bootstrap_requires_1000_resamples(self):
        data = payload(); data["bootstrap_resamples"] = 99
        with self.assertRaisesRegex(ValueError, ">= 1000"): evaluate_repeated_benchmark(data)


if __name__ == "__main__":
    unittest.main()
