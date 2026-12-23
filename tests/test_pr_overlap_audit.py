import unittest
from tools.auren_pr_overlap_audit import audit_overlap

BODY = """## Duplication audit
Reviewed components: tools/auren_tasks.py, tools/auren_event_loop.py, IVS-0R ledger
Open PRs reviewed: #135, #139; both superseded by this integration
Disposition: supersedes #135 and #139
"""


class PullRequestOverlapAuditTests(unittest.TestCase):
    def test_no_overlap_passes_after_prior_work_review(self):
        result = audit_overlap(140, BODY, ["tools/new.py"], [{"number": 140}], {})
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["overlapping_open_prs"], [])

    def test_shared_aggregate_test_workflow_is_not_feature_overlap(self):
        result = audit_overlap(
            140, BODY, [".github/workflows/tests.yml"],
            [{"number": 12, "title": "Action pinning"}],
            {12: [".github/workflows/tests.yml"]},
        )
        self.assertEqual(result["overlapping_open_prs"], [])

    def test_overlapping_open_pr_requires_explicit_disposition(self):
        with self.assertRaisesRegex(ValueError, "overlapping open PR #12"):
            audit_overlap(
                140, BODY.replace("superseded by this integration", "reviewed"),
                ["tools/auren_tasks.py"],
                [{"number": 12, "title": "Existing task ledger"}, {"number": 140}],
                {12: ["tools/auren_tasks.py", "tests/test_tasks.py"]},
            )

    def test_integrated_overlap_is_reported_and_allowed(self):
        body = BODY + "\nThis PR integrates #12 after preserving its unique changes.\n"
        result = audit_overlap(
            140, body, ["tools/auren_tasks.py"],
            [{"number": 12, "title": "Existing task ledger"}, {"number": 140}],
            {12: ["tools/auren_tasks.py"]},
        )
        self.assertEqual(result["overlapping_open_prs"][0]["pr"], 12)
        self.assertEqual(result["overlapping_open_prs"][0]["paths"], ["tools/auren_tasks.py"])

    def test_distinct_scope_overlap_requires_explicit_label(self):
        body = BODY + "\nThis PR has distinct-scope #12 because the existing PR changes a separate lifecycle.\n"
        result = audit_overlap(
            140, body, ["tools/auren_tasks.py"],
            [{"number": 12, "title": "Adjacent task work"}, {"number": 140}],
            {12: ["tools/auren_tasks.py"]},
        )
        self.assertEqual(result["overlapping_open_prs"][0]["disposition"], "distinct-scope #12")

    def test_partial_overlap_is_explicitly_classified(self):
        body = BODY + "\nDisposition: partial-overlap #12; event worker superseded, backup scope remains distinct.\n"
        result = audit_overlap(
            140, body, ["tools/auren_event_loop.py"],
            [{"number": 12, "title": "Backup with copied event worker"}, {"number": 140}],
            {12: ["tools/auren_event_loop.py"]},
        )
        self.assertEqual(result["overlapping_open_prs"][0]["disposition"], "partial-overlap #12")

    def test_missing_duplication_audit_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "Duplication audit"):
            audit_overlap(140, "## Summary\nChange code", ["x.py"], [], {})

    def test_unpopulated_audit_fields_fail_closed(self):
        body = "## Duplication audit\nReviewed components: TBD\nOpen PRs reviewed: none\n"
        with self.assertRaisesRegex(ValueError, "Reviewed components"):
            audit_overlap(140, body, ["x.py"], [], {})


if __name__ == "__main__":
    unittest.main()
