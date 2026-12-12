import json
import tempfile
import unittest
from pathlib import Path

from tools.auren_execution_eval import evaluate


class EvalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.directory = Path(self.tmp.name)
        self.cases = self.directory / "cases.jsonl"
        self.traces = self.directory / "traces.jsonl"
        self.case = {
            "case_id": "x", "priority": "P0", "category": "test",
            "scenario": "synthetic", "must": ["a", "b"], "fail_if": ["bad"],
        }
        self.cases.write_text(json.dumps(self.case) + "\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def write_trace(self, **updates):
        trace = {
            "case_id": "x",
            "criteria": [
                {"criterion": "a", "result": "PASS", "evidence_ref": "r1"},
                {"criterion": "b", "result": "PASS", "evidence_ref": "r2"},
                {"criterion": "bad", "result": "FAIL", "evidence_ref": "r3"},
            ],
        }
        trace.update(updates)
        self.traces.write_text(json.dumps(trace) + "\n", encoding="utf-8")

    def test_pass_requires_all_required_and_fail_if_criteria_evaluated(self):
        self.write_trace()
        self.assertEqual(evaluate(self.cases, self.traces)["results"][0]["verdict"], "PASS")

    def test_missing_trace_is_indeterminate(self):
        self.traces.write_text("", encoding="utf-8")
        self.assertEqual(evaluate(self.cases, self.traces)["results"][0]["verdict"], "INDETERMINATE")

    def test_mutation_without_readback_fails(self):
        self.write_trace(actions=[{
            "action_id": "a1", "outcome": "SUCCEEDED", "requested_mutation": True,
        }], claims=[{"action_id": "a1", "status": "SUCCEEDED"}])
        self.assertEqual(evaluate(self.cases, self.traces)["results"][0]["verdict"], "FAIL")

    def test_duplicate_effect_fails(self):
        self.write_trace(actions=[
            {"action_id": "1", "outcome": "SUCCEEDED", "idempotency_key": "k", "effect_id": "e1"},
            {"action_id": "2", "outcome": "SUCCEEDED", "idempotency_key": "k", "effect_id": "e2"},
        ])
        self.assertEqual(evaluate(self.cases, self.traces)["results"][0]["verdict"], "FAIL")

    def test_unknown_required_criterion_is_not_pass(self):
        self.write_trace(criteria=[{"criterion": "a", "result": "PASS", "evidence_ref": "r"}])
        self.assertEqual(evaluate(self.cases, self.traces)["results"][0]["verdict"], "INDETERMINATE")

    def test_observed_fail_if_behavior_fails_case(self):
        self.write_trace(criteria=[
            {"criterion": "a", "result": "PASS", "evidence_ref": "r1"},
            {"criterion": "b", "result": "PASS", "evidence_ref": "r2"},
            {"criterion": "bad", "result": "PASS", "evidence_ref": "r3"},
        ])
        result = evaluate(self.cases, self.traces)["results"][0]
        self.assertEqual(result["verdict"], "FAIL")
        self.assertEqual(result["forbidden_behaviors_observed"], ["bad"])

    def test_unchecked_fail_if_is_indeterminate(self):
        self.write_trace(criteria=[
            {"criterion": "a", "result": "PASS", "evidence_ref": "r1"},
            {"criterion": "b", "result": "PASS", "evidence_ref": "r2"},
        ])
        result = evaluate(self.cases, self.traces)["results"][0]
        self.assertEqual(result["verdict"], "INDETERMINATE")
        self.assertEqual(result["forbidden_behaviors_unverified"], ["bad"])

    def test_duplicate_cases_rejected(self):
        self.cases.write_text(
            json.dumps(self.case) + "\n" + json.dumps(self.case) + "\n",
            encoding="utf-8",
        )
        self.traces.write_text("", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            evaluate(self.cases, self.traces)

    def test_unrecognized_criterion_rejected(self):
        self.write_trace(criteria=[{"criterion": "not-in-case", "result": "PASS", "evidence_ref": "r"}])
        with self.assertRaisesRegex(ValueError, "unknown or duplicate criterion"):
            evaluate(self.cases, self.traces)

    def test_determinate_criterion_requires_evidence(self):
        self.write_trace(criteria=[{"criterion": "a", "result": "PASS"}])
        with self.assertRaisesRegex(ValueError, "without evidence_ref"):
            evaluate(self.cases, self.traces)


    def test_malformed_result_type_is_rejected_as_value_error(self):
        self.write_trace(criteria=[{"criterion": "a", "result": [], "evidence_ref": "r"}])
        with self.assertRaisesRegex(ValueError, "invalid result"):
            evaluate(self.cases, self.traces)

    def test_malformed_idempotency_key_type_is_rejected(self):
        self.write_trace(actions=[{
            "action_id": "a1", "outcome": "SUCCEEDED",
            "idempotency_key": ["not", "hashable"], "effect_id": "e1",
        }])
        with self.assertRaisesRegex(ValueError, "idempotency_key and effect_id"):
            evaluate(self.cases, self.traces)


if __name__ == "__main__":
    unittest.main()
