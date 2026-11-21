import unittest

from evaluation.run_community_retrieval_benchmark import run_benchmark


class CommunityRetrievalBenchmarkTests(unittest.TestCase):
    def test_augmented_fixture_improves_retrieval_over_baseline(self):
        result = run_benchmark()
        k = result["k"]
        self.assertEqual(result["status"], "SYNTHETIC_FIXTURE_EXECUTED")
        self.assertEqual(result["baseline"]["case_count"], 8)
        self.assertEqual(result["augmented"]["case_count"], 8)
        self.assertGreater(
            result["augmented"][f"recall_at_{k}"],
            result["baseline"][f"recall_at_{k}"],
        )
        self.assertEqual(result["augmented"][f"recall_at_{k}"], 1.0)
        self.assertEqual(result["augmented"]["mrr"], 1.0)

    def test_benchmark_is_deterministic(self):
        first = run_benchmark()
        second = run_benchmark()
        self.assertEqual(first, second)

    def test_result_does_not_claim_live_agent_evaluation(self):
        result = run_benchmark()
        self.assertIn("FTS5 retrieval only", result["evaluation_boundary"])
        self.assertIn("SYNTHETIC", result["status"])


if __name__ == "__main__":
    unittest.main()
