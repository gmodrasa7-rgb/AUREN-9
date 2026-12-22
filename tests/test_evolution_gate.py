import json
import tempfile
import unittest
from pathlib import Path

from tools.auren_evolution_gate import compare


class EvolutionGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.base = self.root / "baseline.jsonl"
        self.candidate = self.root / "candidate.jsonl"
        self.digest = "a" * 64

    def tearDown(self):
        self.tmp.cleanup()

    def write_run(self, path, run_id, outcomes, dataset_sha=None, evaluator="v1"):
        rows = [
            {"task_id": f"task-{i}", "success": outcome, "run_id": run_id,
             "evaluator_version": evaluator, "dataset_sha256": dataset_sha or self.digest}
            for i, outcome in enumerate(outcomes)
        ]
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def test_accepts_significant_paired_improvement(self):
        self.write_run(self.base, "base-1", [False] * 8)
        self.write_run(self.candidate, "cand-1", [True] * 8)
        result = compare(self.base, self.candidate, min_pairs=8)
        self.assertEqual(result["status"], "ACCEPTED")
        self.assertEqual(result["metrics"]["candidate_wins"], 8)
        self.assertEqual(result["metrics"]["exact_one_sided_p_value"], 0.00390625)

    def test_rejects_no_improvement_and_regression(self):
        self.write_run(self.base, "base-1", [True, True, False, False])
        self.write_run(self.candidate, "cand-1", [True, False, False, False])
        self.assertEqual(compare(self.base, self.candidate, min_pairs=4)["status"], "REJECTED")

    def test_rejects_small_sample_even_when_all_pairs_win(self):
        self.write_run(self.base, "base-1", [False] * 5)
        self.write_run(self.candidate, "cand-1", [True] * 5)
        result = compare(self.base, self.candidate, min_pairs=20)
        self.assertEqual(result["status"], "REJECTED")
        self.assertEqual(result["metrics"]["candidate_success_rate"], 1.0)

    def test_requires_same_frozen_dataset_and_evaluator(self):
        self.write_run(self.base, "base-1", [False], dataset_sha="a" * 64)
        self.write_run(self.candidate, "cand-1", [True], dataset_sha="b" * 64)
        with self.assertRaisesRegex(ValueError, "dataset_sha256 mismatch"):
            compare(self.base, self.candidate, min_pairs=1)
        self.write_run(self.candidate, "cand-1", [True], evaluator="v2")
        with self.assertRaisesRegex(ValueError, "evaluator_version mismatch"):
            compare(self.base, self.candidate, min_pairs=1)

    def test_rejects_duplicate_or_mismatched_task_ids(self):
        self.write_run(self.base, "base-1", [False, False])
        rows = [
            {"task_id": "task-0", "success": True, "run_id": "cand-1",
             "evaluator_version": "v1", "dataset_sha256": self.digest},
            {"task_id": "task-0", "success": True, "run_id": "cand-1",
             "evaluator_version": "v1", "dataset_sha256": self.digest},
        ]
        self.candidate.write_text("".join(json.dumps(row) + "\n" for row in rows))
        with self.assertRaisesRegex(ValueError, "duplicate task_id"):
            compare(self.base, self.candidate, min_pairs=1)

    def test_rejects_malformed_dataset_digest(self):
        self.write_run(self.base, "base-1", [False])
        self.write_run(self.candidate, "cand-1", [True], dataset_sha="not-a-sha")
        with self.assertRaisesRegex(ValueError, "64-character hexadecimal SHA-256"):
            compare(self.base, self.candidate, min_pairs=1)

    def test_rejects_same_run_id(self):
        self.write_run(self.base, "same", [False])
        self.write_run(self.candidate, "same", [True])
        with self.assertRaisesRegex(ValueError, "distinct run_id"):
            compare(self.base, self.candidate, min_pairs=1)


if __name__ == "__main__":
    unittest.main()
