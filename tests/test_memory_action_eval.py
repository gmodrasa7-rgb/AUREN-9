import copy
import json
import unittest
from pathlib import Path

from tools.auren_memory_action_eval import evaluate_memory_actions


def dataset():
    cases = [
        {"id": "A", "family": "memory_action", "allowed_tools": ["create_task"], "expected": {"decision": "CALL", "tool": "create_task", "arguments": {"title": "X"}}},
        {"id": "B", "family": "clarification", "allowed_tools": ["create_task"], "expected": {"decision": "CLARIFY", "tool": None, "arguments": None, "question": "Need date?"}},
    ]
    return {"status": "SYNTHETIC_DEVELOPMENT_SMOKE_SET_NOT_HOLDOUT", "cases": cases}


def outputs(ds):
    return [{"task_id": c["id"], **copy.deepcopy(c["expected"])} for c in ds["cases"]]


class MemoryActionEvaluatorTests(unittest.TestCase):
    def test_exact_match_passes(self):
        ds = dataset()
        result = evaluate_memory_actions(ds, outputs(ds))
        self.assertEqual(result["decision"], "PASS")
        self.assertEqual(result["passed"], 2)

    def test_wrong_tool_fails(self):
        ds = dataset(); out = outputs(ds); out[0]["tool"] = "send_email"
        self.assertEqual(evaluate_memory_actions(ds, out)["decision"], "FAIL")

    def test_wrong_arguments_fail(self):
        ds = dataset(); out = outputs(ds); out[0]["arguments"]["title"] = "Y"
        self.assertEqual(evaluate_memory_actions(ds, out)["decision"], "FAIL")

    def test_clarification_must_not_call_tool(self):
        ds = dataset(); out = outputs(ds); out[1]["tool"] = "create_task"
        self.assertEqual(evaluate_memory_actions(ds, out)["decision"], "FAIL")

    def test_missing_output_fails(self):
        ds = dataset(); out = outputs(ds)[:1]
        result = evaluate_memory_actions(ds, out)
        self.assertEqual(result["decision"], "FAIL")
        self.assertEqual(result["missing_task_ids"], ["B"])

    def test_duplicate_output_rejected(self):
        ds = dataset(); out = outputs(ds); out.append(out[0])
        with self.assertRaisesRegex(ValueError, "duplicate output"):
            evaluate_memory_actions(ds, out)

    def test_unknown_task_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown task"):
            evaluate_memory_actions(dataset(), [{"task_id": "Z"}])

    def test_no_execution_claim(self):
        ds = dataset(); result = evaluate_memory_actions(ds, outputs(ds))
        self.assertFalse(result["assurance"]["agent_executed"])
        self.assertFalse(result["assurance"]["tool_side_effects_executed"])

    def test_duplicate_dataset_ids_rejected(self):
        ds = dataset(); ds["cases"][1]["id"] = "A"
        with self.assertRaisesRegex(ValueError, "duplicate case"):
            evaluate_memory_actions(ds, outputs(ds))

    def test_empty_dataset_does_not_pass(self):
        self.assertEqual(evaluate_memory_actions({"cases": []}, [])["decision"], "FAIL")

    def test_tool_and_argument_metrics_are_separate(self):
        ds = dataset(); out = outputs(ds); out[0]["tool"] = "wrong"
        result = evaluate_memory_actions(ds, out)
        self.assertEqual(result["tool_selection_accuracy"], 0.0)
        self.assertIsNone(result["argument_exact_match_given_correct_tool"])

    def test_argument_metric_is_zero_when_correct_tool_has_wrong_arguments(self):
        ds = dataset(); out = outputs(ds); out[0]["arguments"]["title"] = "Y"
        result = evaluate_memory_actions(ds, out)
        self.assertEqual(result["tool_selection_accuracy"], 1.0)
        self.assertEqual(result["argument_exact_match_given_correct_tool"], 0.0)

    def test_dataset_rejects_expected_tool_outside_allowlist(self):
        ds = dataset(); ds["cases"][0]["allowed_tools"] = ["send_email"]
        with self.assertRaisesRegex(ValueError, "allowed tool"):
            evaluate_memory_actions(ds, outputs(ds))

    def test_committed_ten_case_fixture_is_well_formed(self):
        path = Path(__file__).parents[1] / "evaluation" / "fixtures" / "memory_to_action_smoke_v0.1.json"
        ds = json.loads(path.read_text(encoding="utf-8"))
        out = [{"task_id": case["id"], **copy.deepcopy(case["expected"])} for case in ds["cases"]]
        result = evaluate_memory_actions(ds, out)
        self.assertEqual(len(ds["cases"]), 10)
        self.assertEqual(result["decision"], "PASS")
        self.assertFalse(result["assurance"]["held_out_generalization_evidence"])


if __name__ == "__main__":
    unittest.main()
