import hashlib
import unittest
from datetime import datetime, timezone

from tools.auren_rsi_failure_ingest import (
    build_experiences, classify_failure, extract_task_families, propose_from_experiences,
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
            {"id": 1, "conclusion": "failure", "name": "AUREN-9 tests", "created_at": "2026-12-21T00:00:00Z",
             "html_url": "https://github.com/example/repo/actions/runs/1", "head_sha": "a" * 40},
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
        self.assertEqual({x["source_run_id"] for x in experiences}, {1})
        self.assertEqual({x["source_workflow"] for x in experiences}, {"AUREN-9 tests"})
        self.assertEqual({x["source_head_sha"] for x in experiences}, {"a" * 40})
        self.assertEqual(experiences[0]["evidence_sha256"],
                         hashlib.sha256(log.encode()).hexdigest())
        self.assertFalse(any("log_text" in x for x in experiences))
        self.assertEqual(skipped["old_runs"], 1)
        self.assertEqual(skipped["non_failure_runs"], 1)


    def test_proposals_require_repeated_runs_and_multiple_families(self):
        from tools.auren_rsi_cycle import digest

        population = [{
            "candidate_id": "baseline-v1",
            "generation": 0,
            "policy": {
                "search_strategy": "breadth_first",
                "memory_strategy": "recent_only",
                "verification_strategy": "single_check",
                "planning_strategy": "linear",
            },
        }]
        evidence = digest({"log": "same regression"})
        one_run = [
            {"episode_id": "r1-a", "source_run_id": 1, "source_head_sha": "a" * 40, "task_family": "test_memory",
             "failure_class": "regression", "evidence_sha256": evidence},
            {"episode_id": "r1-b", "source_run_id": 1, "source_head_sha": "a" * 40, "task_family": "test_research",
             "failure_class": "regression", "evidence_sha256": evidence},
        ]
        self.assertEqual(propose_from_experiences(population, one_run), [])

        two_runs = [
            dict(one_run[0]),
            {"episode_id": "r2-b", "source_run_id": 2, "source_head_sha": "b" * 40, "task_family": "test_research",
             "failure_class": "regression", "evidence_sha256": evidence},
        ]
        candidates = propose_from_experiences(population, two_runs)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["status"], "PROPOSED_NOT_EXECUTED")


    def test_repeated_runs_of_same_commit_do_not_count_as_new_evidence(self):
        from tools.auren_rsi_cycle import digest

        population = [{
            "candidate_id": "baseline-v1", "generation": 0,
            "policy": {
                "search_strategy": "breadth_first", "memory_strategy": "recent_only",
                "verification_strategy": "single_check", "planning_strategy": "linear",
            },
        }]
        evidence = digest({"log": "repeat"})
        rows = [
            {"episode_id": "r1-a", "source_run_id": 1, "source_head_sha": "a" * 40,
             "task_family": "test_memory", "failure_class": "regression", "evidence_sha256": evidence},
            {"episode_id": "r2-b", "source_run_id": 2, "source_head_sha": "a" * 40,
             "task_family": "test_research", "failure_class": "regression", "evidence_sha256": evidence},
        ]
        self.assertEqual(propose_from_experiences(population, rows), [])

    def test_missing_source_commit_does_not_create_proposal(self):
        from tools.auren_rsi_cycle import digest

        population = [{
            "candidate_id": "baseline-v1", "generation": 0,
            "policy": {
                "search_strategy": "breadth_first", "memory_strategy": "recent_only",
                "verification_strategy": "single_check", "planning_strategy": "linear",
            },
        }]
        evidence = digest({"log": "missing source commit"})
        rows = [
            {"episode_id": "r1-a", "source_run_id": 1, "source_head_sha": "a" * 40,
             "task_family": "test_memory", "failure_class": "regression", "evidence_sha256": evidence},
            {"episode_id": "r2-b", "source_run_id": 2,
             "task_family": "test_research", "failure_class": "regression", "evidence_sha256": evidence},
        ]
        self.assertEqual(propose_from_experiences(population, rows), [])

    def test_rejects_thresholds_below_two(self):
        with self.assertRaisesRegex(ValueError, "at least two"):
            propose_from_experiences([], [], min_source_runs=1)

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
