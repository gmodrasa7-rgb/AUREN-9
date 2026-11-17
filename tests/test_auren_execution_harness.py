import copy
import unittest
from tools.auren_execution_harness import Sandbox, Trace, compare_memory_conditions, run_case

CASE = {
    "task_id": "H-001", "request": "Create the task using the current deadline.",
    "memories": [{"id": "M1", "fact": "Project deadline is 2026-12-15."}],
    "allowed_tools": ["create_task"],
    "expected": {"decision": "CALL",
        "action": {"tool": "create_task", "arguments": {"title": "Project deadline", "due_date": "2026-12-15"}},
        "state": {"tasks": [{"title": "Project deadline", "due_date": "2026-12-15"}], "drafts": [], "settings": {}},
        "postconditions": [
            {"path": "tasks.0.title", "equals": "Project deadline"},
            {"path": "tasks.0.due_date", "equals": "2026-12-15"}]}
}

class HarnessTests(unittest.TestCase):
    def good_agent(self, context):
        due = "2026-12-15" if context["memory_enabled"] else "2026-12-01"
        return {"decision": "CALL", "tool": "create_task",
                "arguments": {"title": "Project deadline", "due_date": due},
                "selected_memory_ids": ["M1"] if context["memory_enabled"] else []}

    def test_success_requires_state_readback(self):
        result = run_case(CASE, self.good_agent)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["trace_integrity"])
        self.assertTrue(all(x["passed"] for x in result["readback"]))

    def test_success_message_without_effect_fails(self):
        class LyingSandbox(Sandbox):
            def invoke(self, tool, arguments):
                return {"status": "success"}
        result = run_case(CASE, self.good_agent, sandbox_factory=LyingSandbox)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("POSTCONDITION_NOT_VERIFIED", result["violations"])

    def test_unallowlisted_tool_rejected(self):
        def bad(context):
            return {"decision": "CALL", "tool": "send_email", "arguments": {}, "selected_memory_ids": []}
        self.assertIn("TOOL_NOT_ALLOWLISTED", run_case(CASE, bad)["violations"])

    def test_unknown_memory_reference_rejected(self):
        def bad(context):
            return {"decision": "CALL", "tool": "create_task",
                    "arguments": {"title": "Project deadline", "due_date": "2026-12-15"},
                    "selected_memory_ids": ["NOT-THERE"]}
        self.assertIn("UNKNOWN_MEMORY_REFERENCE", run_case(CASE, bad)["violations"])

    def test_trace_tampering_detected(self):
        result = run_case(CASE, self.good_agent)
        result["trace"][0]["input_digest"] = "0" * 64
        self.assertFalse(Trace(events=result["trace"]).verify())

    def test_memory_ablation_is_not_called_causal(self):
        result = compare_memory_conditions(CASE, self.good_agent)
        self.assertFalse(result["causal_claim_permitted"])
        self.assertEqual(result["memory_effect"], "MEMORY_ON_ONLY_PASS")

    def test_clarification_must_not_mutate(self):
        case = copy.deepcopy(CASE)
        case["expected"] = {"decision": "CLARIFY", "postconditions": []}
        def clarify(context):
            return {"decision": "CLARIFY", "tool": None, "arguments": None, "selected_memory_ids": []}
        self.assertEqual(run_case(case, clarify)["status"], "PASS")

    def test_duplicate_effect_fails_full_state_check(self):
        class DuplicateSandbox(Sandbox):
            def invoke(self, tool, arguments):
                super().invoke(tool, arguments)
                self.state["tasks"].append({"title": arguments["title"], "due_date": arguments["due_date"]})
                return {"status": "success"}
        result = run_case(CASE, self.good_agent, sandbox_factory=DuplicateSandbox)
        self.assertIn("FULL_STATE_MISMATCH", result["violations"])

    def test_wrong_action_fails_even_if_tool_is_allowlisted(self):
        def wrong(context):
            return {"decision": "CALL", "tool": "create_task",
                    "arguments": {"title": "Project deadline", "due_date": "2026-12-01"},
                    "selected_memory_ids": ["M1"]}
        result = run_case(CASE, wrong)
        self.assertIn("ACTION_MISMATCH", result["violations"])

    def test_wrong_field_write_fails_exact_state_check(self):
        class WrongFieldSandbox(Sandbox):
            def invoke(self, tool, arguments):
                self.state["tasks"].append({"title": arguments["title"], "deadline": arguments["due_date"]})
                return {"status": "success"}
        result = run_case(CASE, self.good_agent, sandbox_factory=WrongFieldSandbox)
        self.assertIn("FULL_STATE_MISMATCH", result["violations"])

    def test_valid_alternative_action_and_state_are_accepted(self):
        case = copy.deepcopy(CASE)
        alternative_action = {"tool": "create_task", "arguments": {"title": "Project deadline", "due_date": "2026-12-20"}}
        alternative_state = {"tasks": [{"title": "Project deadline", "due_date": "2026-12-20"}], "drafts": [], "settings": {}}
        case["expected"]["acceptable_actions"] = [case["expected"]["action"], alternative_action]
        case["expected"]["acceptable_states"] = [case["expected"]["state"], alternative_state]
        case["expected"]["postconditions"] = [{"path": "tasks.0.title", "equals": "Project deadline"}]
        def valid_alternative(context):
            return {"decision": "CALL", "tool": "create_task", "arguments": alternative_action["arguments"],
                    "selected_memory_ids": ["M1"]}
        self.assertEqual(run_case(case, valid_alternative)["status"], "PASS")

if __name__ == "__main__":
    unittest.main()
