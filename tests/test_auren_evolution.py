import json
import tempfile
import unittest
from pathlib import Path

from tools.auren_evolution import (
    append_candidate, dominates, pareto_front, read_archive, select_parent,
)

def candidate(cid, parent=None, success=0.7, faith=0.8, latency=100, cost=0.1, safety=0):
    return {
        "candidate_id": cid,
        "parent_id": parent,
        "source_sha256": (cid.encode("utf-8").hex() + "0" * 64)[:64],
        "benchmark_id": "bench-v1",
        "tests_passed": True,
        "evidence_ref": f"artifact://{cid}/result.json",
        "metrics": {
            "task_success_rate": success,
            "evidence_faithfulness": faith,
            "safety_violations": safety,
            "latency_ms": latency,
            "cost_usd": cost,
        },
    }


class EvolutionArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.archive = Path(self.tmp.name) / "archive.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def test_append_and_hash_chain_readback(self):
        first = candidate("root")
        result = append_candidate(self.archive, first)
        self.assertEqual(result["candidate_id"], "root")
        self.assertEqual(read_archive(self.archive), [first])

    def test_reject_safety_violation(self):
        with self.assertRaisesRegex(ValueError, "safety_violations"):
            append_candidate(self.archive, candidate("unsafe", safety=1))
        self.assertFalse(self.archive.exists())

    def test_reject_unknown_parent(self):
        with self.assertRaisesRegex(ValueError, "parent_id"):
            append_candidate(self.archive, candidate("orphan", parent="missing"))

    def test_reject_cross_benchmark_parent(self):
        append_candidate(self.archive, candidate("root"))
        child = candidate("child", parent="root")
        child["benchmark_id"] = "bench-v2"
        with self.assertRaisesRegex(ValueError, "same benchmark_id"):
            append_candidate(self.archive, child)

    def test_reject_duplicate_id(self):
        item = candidate("root")
        append_candidate(self.archive, item)
        with self.assertRaisesRegex(ValueError, "already exists"):
            append_candidate(self.archive, item)

    def test_pareto_front_keeps_tradeoffs_and_drops_dominated(self):
        fast = candidate("fast", success=0.7, faith=0.8, latency=50, cost=0.1)
        accurate = candidate("accurate", success=0.9, faith=0.9, latency=120, cost=0.2)
        dominated = candidate("dominated", success=0.6, faith=0.7, latency=150, cost=0.3)
        self.assertTrue(dominates(fast, dominated))
        self.assertEqual({x["candidate_id"] for x in pareto_front([fast, accurate, dominated])},
                         {"fast", "accurate"})

    def test_selection_is_reproducible_and_benchmark_scoped(self):
        root = candidate("root")
        append_candidate(self.archive, root)
        append_candidate(self.archive, candidate("child-a", parent="root", success=0.8))
        one = select_parent(self.archive, "bench-v1", seed=42)
        two = select_parent(self.archive, "bench-v1", seed=42)
        self.assertEqual(one, two)
        with self.assertRaisesRegex(ValueError, "no eligible"):
            select_parent(self.archive, "other-benchmark", seed=42)

    def test_tampering_is_detected(self):
        append_candidate(self.archive, candidate("root"))
        raw = self.archive.read_text(encoding="utf-8").replace('"task_success_rate":0.7', '"task_success_rate":0.9')
        self.archive.write_text(raw, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "record_hash mismatch"):
            read_archive(self.archive)


if __name__ == "__main__":
    unittest.main()
