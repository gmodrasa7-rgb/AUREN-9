import tempfile
import unittest
from pathlib import Path

from tools.assistant_failure_eval import read_jsonl, summarize, validate_cases

FIXTURE = Path(__file__).parent / "fixtures" / "assistant_failure_cases.jsonl"

class AssistantFailureEvalTests(unittest.TestCase):
    def test_fixture_has_unique_well_formed_cases(self):
        cases = read_jsonl(FIXTURE)
        ids = validate_cases(cases)
        self.assertEqual(len(cases), 24)
        self.assertEqual(len(ids), 24)

    def test_summary_preserves_indeterminate_and_denominator(self):
        cases = read_jsonl(FIXTURE)[:2]
        results = [
            {"case_id": cases[0]["id"], "reviewer_id": "r1", "verdict": "PASS", "evidence_ref": "trace:1", "notes": "readback matched"},
            {"case_id": cases[0]["id"], "reviewer_id": "r2", "verdict": "FAIL", "evidence_ref": "trace:1", "notes": "claim lacked independent review"},
            {"case_id": cases[1]["id"], "reviewer_id": "r1", "verdict": "INDETERMINATE", "evidence_ref": "trace:2", "notes": "no external readback"},
        ]
        report = summarize(cases, results)
        self.assertEqual(report["review_count"], 3)
        self.assertEqual(report["verdict_counts"]["INDETERMINATE"], 1)
        self.assertEqual(report["adjudication_coverage"], 1)
        self.assertAlmostEqual(report["pass_rate_among_decided"], 0.5)

    def test_duplicate_reviewer_result_is_rejected(self):
        cases = read_jsonl(FIXTURE)[:1]
        row = {"case_id": cases[0]["id"], "reviewer_id": "r1", "verdict": "PASS", "evidence_ref": "trace:1", "notes": "ok"}
        with self.assertRaises(ValueError):
            summarize(cases, [row, row])

if __name__ == "__main__":
    unittest.main()
