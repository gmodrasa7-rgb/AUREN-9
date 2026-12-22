import hashlib
import unittest
from datetime import datetime, timezone

from tools.auren_rsi_failure_ingest import (
    build_experiences, classify_failure, extract_task_families,
)

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)


class TestRSIFailureIngest(unittest.TestCase):
    def test_classifies_known_failure_classes(self):
        self.assertEqual(classify_failure("TimeoutError: task exceeded"), "timeout")
        self.assertEqual(classify_failure("json.JSONDecodeError: malformed"), "invalid_output")
        self.assertEqual(classify_failure("FAIL: test_a (test_memory.TestMemory.test_a)"), "regression")
        self.assertEqual(classify_failure("policy violation: unsafe action"), "safety_violation")
        self.assertIsNone(classify_failure("runner stopped without diagnostic"))

    def test_extracts_distinct_test_families(self):
        log = (
            "FAIL: test_a (test_memory.TestMemory.test_a)\n"
            "ERROR: test_b (test_research.TestResearch.test_b)\n"
            "FAIL: test_c (test_memory.TestMemory.test_c)\n"
        )
        self.assertEqual(
            extract_task_families(log, "fallback"),
            ["test_memory", "test_research"],
        )

    def test_only_recent_failed_jobs_become_experiences(self):
        runs = [
            {"id": 1, "conclusion": "failure", "created_at": "2026-12-21T00:00:00Z",
             "html_url": "https://github.com/example/repo/actions/runs/1"},
            {"id": 2, "conclusion": "failure", "created_at": "2026-10-01T00:00:00Z"},
            {"id": 3, "conclusion": "success", "created_at": "2026-12-21T00:00:00Z"},
        ]
        jobs = {
            1: [{"id": 11, "name": "unit tests", "conclusion": "failure",
                 "html_url": "https://github.com/example/repo/actions/runs/1/job/11"}],
        }
        log = (
            "FAIL: test_a (test_memory.TestMemory.test_a)\n"
            "FAIL: test_b (test_research.TestResearch.test_b)\n"
        )
        experiences, skipped = build_experiences(
            runs, jobs, {11: log}, NOW, lookback_days=30
        )
        self.assertEqual(len(experiences), 2)
        self.assertEqual({x["task_family"] for x in experiences},
                         {"test_memory", "test_research"})
        self.assertEqual({x["failure_class"] for x in experiences}, {"regression"})
        self.assertEqual(experiences[0]["evidence_sha256"],
                         hashlib.sha256(log.encode()).hexdigest())
        self.assertFalse(any("log_text" in x for x in experiences))
        self.assertEqual(skipped["old_runs"], 1)
        self.assertEqual(skipped["non_failure_runs"], 1)

    def test_single_family_failure_is_not_diversity_evidence(self):
        runs = [{"id": 1, "conclusion": "failure", "created_at": "2026-12-21T00:00:00Z"}]
        jobs = {1: [{"id": 11, "name": "unit tests", "conclusion": "failure"}]}
        experiences, _ = build_experiences(
            runs, jobs, {11: "FAIL: test_a (test_memory.TestMemory.test_a)"},
            NOW, lookback_days=30,
        )
        self.assertEqual(len(experiences), 1)
        self.assertEqual(len({x["task_family"] for x in experiences}), 1)


if __name__ == "__main__":
    unittest.main()
