import copy
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from tools.auren_execution_harness import (
    DurableRunStore, SQLiteMockEffectProvider, Sandbox, Trace,
    compare_memory_conditions, execute_durable_operation, run_case,
)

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


class DurableRecoveryTests(unittest.TestCase):
    def _run_child(self, code, checkpoint_path, provider_path):
        return subprocess.run(
            [sys.executable, "-c", textwrap.dedent(code), checkpoint_path, provider_path],
            cwd=str(Path(__file__).resolve().parents[1]),
            capture_output=True,
            text=True,
            timeout=20,
        )

    def test_process_crash_after_provider_commit_recovers_one_effect_with_idempotency(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            provider_db = str(Path(directory) / "provider.sqlite")
            store = DurableRunStore(checkpoint)
            store.prepare("op-1", "owner-1", "create_task", {"title": "Task A"})
            provider = SQLiteMockEffectProvider(
                provider_db, honors_idempotency_key=True
            )
            crashed = self._run_child(
                """
                import os, sys
                from tools.auren_execution_harness import (
                    DurableRunStore, SQLiteMockEffectProvider, execute_durable_operation
                )
                store = DurableRunStore(sys.argv[1])
                provider = SQLiteMockEffectProvider(
                    sys.argv[2], honors_idempotency_key=True
                )
                execute_durable_operation(
                    store, provider, "op-1", "owner-1",
                    after_provider_commit=lambda: os._exit(73),
                )
                """,
                checkpoint,
                provider_db,
            )
            self.assertEqual(crashed.returncode, 73, crashed.stderr)
            self.assertEqual(provider.count("op-1"), 1)

            resumed = self._run_child(
                """
                import json, sys
                from tools.auren_execution_harness import (
                    DurableRunStore, SQLiteMockEffectProvider, execute_durable_operation
                )
                store = DurableRunStore(sys.argv[1])
                provider = SQLiteMockEffectProvider(
                    sys.argv[2], honors_idempotency_key=True
                )
                print(json.dumps(execute_durable_operation(
                    store, provider, "op-1", "owner-1"
                )))
                """,
                checkpoint,
                provider_db,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            result = json.loads(resumed.stdout.strip())
            self.assertEqual(result["status"], "PASS_SCOPED_MOCK_CONTRACT")
            self.assertEqual(result["provider_effect_count"], 1)
            self.assertTrue(result["provider_deduplicated_this_attempt"])
            self.assertEqual(result["checkpoint_status_before_attempt"], "PENDING")
            self.assertEqual(result["checkpoint_status_after_attempt"], "COMPLETED")
            self.assertFalse(
                result["assurance"]["production_exactly_once_claim_permitted"]
            )

            repeated = execute_durable_operation(
                store, provider, "op-1", "owner-1"
            )
            self.assertTrue(repeated["replayed_from_checkpoint"])
            self.assertEqual(provider.count("op-1"), 1)

    def test_same_crash_window_exposes_duplicate_when_provider_ignores_key(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            provider_db = str(Path(directory) / "provider.sqlite")
            store = DurableRunStore(checkpoint)
            store.prepare("op-2", "owner-1", "create_task", {"title": "Task B"})
            provider = SQLiteMockEffectProvider(
                provider_db, honors_idempotency_key=False
            )
            crashed = self._run_child(
                """
                import os, sys
                from tools.auren_execution_harness import (
                    DurableRunStore, SQLiteMockEffectProvider, execute_durable_operation
                )
                store = DurableRunStore(sys.argv[1])
                provider = SQLiteMockEffectProvider(
                    sys.argv[2], honors_idempotency_key=False
                )
                execute_durable_operation(
                    store, provider, "op-2", "owner-1",
                    after_provider_commit=lambda: os._exit(73),
                )
                """,
                checkpoint,
                provider_db,
            )
            self.assertEqual(crashed.returncode, 73, crashed.stderr)
            self.assertEqual(provider.count("op-2"), 1)

            resumed = self._run_child(
                """
                import json, sys
                from tools.auren_execution_harness import (
                    DurableRunStore, SQLiteMockEffectProvider, execute_durable_operation
                )
                store = DurableRunStore(sys.argv[1])
                provider = SQLiteMockEffectProvider(
                    sys.argv[2], honors_idempotency_key=False
                )
                print(json.dumps(execute_durable_operation(
                    store, provider, "op-2", "owner-1"
                )))
                """,
                checkpoint,
                provider_db,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            result = json.loads(resumed.stdout.strip())
            self.assertEqual(result["status"], "FAIL_DUPLICATE_EFFECT")
            self.assertEqual(result["provider_effect_count"], 2)
            self.assertFalse(
                result["assurance"]["production_exactly_once_claim_permitted"]
            )

    def test_owner_and_payload_are_bound_to_the_durable_operation(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            provider_db = str(Path(directory) / "provider.sqlite")
            store = DurableRunStore(checkpoint)
            store.prepare("op-3", "owner-1", "create_task", {"title": "Task C"})
            provider = SQLiteMockEffectProvider(
                provider_db, honors_idempotency_key=True
            )
            with self.assertRaises(PermissionError):
                execute_durable_operation(store, provider, "op-3", "owner-2")
            self.assertEqual(provider.count("op-3"), 0)
            with self.assertRaisesRegex(ValueError, "cannot be reused"):
                store.prepare("op-3", "owner-1", "create_task", {"title": "Changed"})

    def test_tampered_durable_arguments_fail_digest_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            store = DurableRunStore(checkpoint)
            store.prepare("op-4", "owner-1", "create_task", {"title": "Task D"})
            with sqlite3.connect(checkpoint) as connection:
                connection.execute(
                    "UPDATE operations SET arguments_json = ? WHERE operation_id = ?",
                    ('{"title":"tampered"}', "op-4"),
                )
            with self.assertRaisesRegex(ValueError, "payload digest mismatch"):
                store.load("op-4", "owner-1")

    def test_distinct_logical_operations_are_not_collapsed(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            provider_db = str(Path(directory) / "provider.sqlite")
            store = DurableRunStore(checkpoint)
            provider = SQLiteMockEffectProvider(
                provider_db, honors_idempotency_key=True
            )
            arguments = {"title": "Two intentional tasks"}
            store.prepare("op-5a", "owner-1", "create_task", arguments)
            store.prepare("op-5b", "owner-1", "create_task", arguments)
            first = execute_durable_operation(store, provider, "op-5a", "owner-1")
            second = execute_durable_operation(store, provider, "op-5b", "owner-1")
            self.assertEqual(first["status"], "PASS_SCOPED_MOCK_CONTRACT")
            self.assertEqual(second["status"], "PASS_SCOPED_MOCK_CONTRACT")
            self.assertEqual(provider.count("op-5a"), 1)
            self.assertEqual(provider.count("op-5b"), 1)


