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
from tools.auren_memory_audit import MemoryAuditLedger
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

    def test_wrong_action_is_blocked_before_tool_invocation(self):
        class CountingSandbox(Sandbox):
            def invoke(self, tool, arguments):
                self.calls.append({"tool": tool, "arguments": copy.deepcopy(arguments)})
                return super().invoke(tool, arguments)
        def wrong(context):
            return {"decision": "CALL", "tool": "create_task",
                    "arguments": {"title": "Project deadline", "due_date": "2026-12-01"},
                    "selected_memory_ids": ["M1"]}
        sandbox = CountingSandbox()
        result = run_case(CASE, wrong, sandbox_factory=lambda: sandbox)
        self.assertIn("ACTION_MISMATCH", result["violations"])
        self.assertEqual(sandbox.calls, [])
        self.assertEqual(sandbox.state["tasks"], [])

    def test_audit_ledger_captures_fixture_injection_and_verified_outcome(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = MemoryAuditLedger(Path(directory) / "audit.sqlite")
            result = run_case(CASE, self.good_agent, audit_ledger=ledger, audit_trace_id="audit-success")
            events = ledger.events("audit-success")
            kinds = [event["event_type"] for event in events]
            self.assertEqual(kinds, [
                "RETRIEVAL_COMPLETED", "CONTEXT_INJECTED", "MODEL_DECISION_RECORDED",
                "AUTHORIZATION_DECIDED", "TOOL_DISPATCHED",
                "STATE_READBACK_COMPLETED", "OUTCOME_ADJUDICATED",
            ])
            self.assertEqual(events[0]["payload"]["retrieval_method"], "CASE_FIXTURE_NOT_LIVE_RETRIEVER")
            self.assertTrue(events[1]["payload"]["injection_matches_retrieval"])
            self.assertEqual(events[-1]["payload"]["outcome"], "SUCCESS")
            self.assertTrue(ledger.verify_trace("audit-success"))
            self.assertEqual(result["audit_event_count"], 7)
            self.assertFalse(result["assurance"]["memory_retrieval_mechanism_verified"])

    def test_audit_denial_blocks_dispatch_and_creates_review_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = MemoryAuditLedger(Path(directory) / "audit.sqlite")
            def wrong(context):
                return {"decision": "CALL", "tool": "create_task",
                        "arguments": {"title": "Project deadline", "due_date": "2026-12-01"},
                        "selected_memory_ids": ["M1"]}
            class CountingSandbox(Sandbox):
                def invoke(self, tool, arguments):
                    self.calls.append({"tool": tool})
                    return super().invoke(tool, arguments)
            sandbox = CountingSandbox()
            result = run_case(CASE, wrong, sandbox_factory=lambda: sandbox,
                              audit_ledger=ledger, audit_trace_id="audit-failure")
            events = ledger.events("audit-failure")
            self.assertEqual(sandbox.calls, [])
            self.assertEqual(events[3]["payload"]["decision"], "DENY")
            self.assertEqual(events[-1]["payload"]["outcome"], "FAILURE")
            self.assertEqual(result["status"], "FAIL")
            with sqlite3.connect(ledger.path) as con:
                row = con.execute("SELECT candidate_id FROM regression_candidates WHERE trace_id=?",
                                  ("audit-failure",)).fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(ledger.regression_status(row[0]), "PROPOSED")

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


class ConcurrentRecoveryTests(unittest.TestCase):
    """Two real OS processes race after both have read the same PENDING intent."""

    def _run_two_process_race(self, operation_id, *, honors_idempotency_key):
        import time

        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            provider_db = str(Path(directory) / "provider.sqlite")
            ready_paths = [Path(directory) / f"ready-{index}" for index in range(2)]
            release = Path(directory) / "release"
            store = DurableRunStore(checkpoint)
            store.prepare(operation_id, "owner-1", "create_task", {"title": "Concurrent task"})
            SQLiteMockEffectProvider(
                provider_db, honors_idempotency_key=honors_idempotency_key
            )

            worker_code = textwrap.dedent("""
                import json, sys, time
                from pathlib import Path
                from tools.auren_execution_harness import (
                    DurableRunStore, SQLiteMockEffectProvider, execute_durable_operation
                )

                checkpoint, provider_db, operation_id, owner_id, ready_path, release_path, honors = sys.argv[1:]
                store = DurableRunStore(checkpoint)
                original_load = DurableRunStore.load

                def gated_load(self, requested_id, expected_owner):
                    operation = original_load(self, requested_id, expected_owner)
                    Path(ready_path).write_text("loaded-pending", encoding="utf-8")
                    deadline = time.monotonic() + 15
                    while not Path(release_path).exists():
                        if time.monotonic() >= deadline:
                            raise TimeoutError("concurrency barrier timed out")
                        time.sleep(0.01)
                    return operation

                DurableRunStore.load = gated_load
                provider = SQLiteMockEffectProvider(
                    provider_db, honors_idempotency_key=(honors == "true")
                )
                try:
                    result = execute_durable_operation(
                        store, provider, operation_id, owner_id
                    )
                    print(json.dumps({"result": result}, sort_keys=True))
                except Exception as exc:
                    print(json.dumps({
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                    }, sort_keys=True))
            """)

            processes = []
            try:
                for index, ready in enumerate(ready_paths):
                    processes.append(subprocess.Popen(
                        [
                            sys.executable, "-c", worker_code, checkpoint, provider_db,
                            operation_id, "owner-1", str(ready), str(release),
                            "true" if honors_idempotency_key else "false",
                        ],
                        cwd=str(Path(__file__).resolve().parents[1]),
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                    ))

                deadline = time.monotonic() + 15
                while not all(path.exists() for path in ready_paths):
                    exited = [process for process in processes if process.poll() is not None]
                    if exited:
                        details = [process.communicate() for process in exited]
                        self.fail(f"worker exited before reaching race barrier: {details}")
                    if time.monotonic() >= deadline:
                        self.fail("both workers did not reach the post-load race barrier")
                    time.sleep(0.01)

                # Both processes have independently read the same PENDING intent.
                # Releasing one shared gate makes the provider contract arbitrate the race.
                release.write_text("go", encoding="utf-8")
                outputs = []
                for process in processes:
                    stdout, stderr = process.communicate(timeout=20)
                    self.assertEqual(process.returncode, 0, stderr)
                    lines = [line for line in stdout.splitlines() if line.strip()]
                    self.assertTrue(lines, f"worker emitted no result; stderr={stderr}")
                    outputs.append(json.loads(lines[-1]))
            finally:
                if not release.exists():
                    release.write_text("abort", encoding="utf-8")
                for process in processes:
                    if process.poll() is None:
                        process.kill()
                for process in processes:
                    process.communicate()

            # Parent process opens a fresh connection and independently reads the sink ledger.
            observed_count = SQLiteMockEffectProvider(
                provider_db, honors_idempotency_key=honors_idempotency_key
            ).count(operation_id)
            return outputs, observed_count

    def test_concurrent_process_resume_with_provider_idempotency_has_one_effect(self):
        outputs, observed_count = self._run_two_process_race(
            "concurrent-op-positive", honors_idempotency_key=True
        )
        self.assertEqual(observed_count, 1)
        self.assertEqual(len(outputs), 2)
        self.assertTrue(all("result" in output for output in outputs), outputs)
        results = [output["result"] for output in outputs]
        self.assertTrue(all(
            result["status"] == "PASS_SCOPED_MOCK_CONTRACT" for result in results
        ))
        self.assertEqual(
            sorted(result["provider_deduplicated_this_attempt"] for result in results),
            [False, True],
        )
        self.assertTrue(all(
            result["provider_effect_count"] == 1 for result in results
        ))
        self.assertTrue(all(
            result["assurance"]["production_exactly_once_claim_permitted"] is False
            for result in results
        ))

    def test_concurrent_process_resume_without_provider_idempotency_exposes_duplicate(self):
        outputs, observed_count = self._run_two_process_race(
            "concurrent-op-negative", honors_idempotency_key=False
        )
        self.assertEqual(observed_count, 2)
        self.assertEqual(len(outputs), 2)
        errors = [output for output in outputs if "error_type" in output]
        self.assertEqual(len(errors), 1, outputs)
        self.assertEqual(errors[0]["error_type"], "ValueError")
        self.assertIn("completed operation result cannot be replaced", errors[0]["error"])


AUTH_ARGUMENTS = {"title": "Authorized task"}
AUTH_CONTEXT = {"task_id": "task-1", "target_digest": "target-v1"}


class AuthorizationReplayTests(unittest.TestCase):
    def _issue(self, store, *, authorization_id="auth-1", confirmation_id="confirm-1",
               arguments=None, context=None, budget=1):
        return store.issue_authorization(
            authorization_id,
            confirmation_id,
            "owner-1",
            "create_task",
            copy.deepcopy(AUTH_ARGUMENTS if arguments is None else arguments),
            copy.deepcopy(AUTH_CONTEXT if context is None else context),
            execution_budget=budget,
        )

    def _prepare(self, store, operation_id, *, authorization_id="auth-1",
                 arguments=None, context=None):
        return store.prepare(
            operation_id,
            "owner-1",
            "create_task",
            copy.deepcopy(AUTH_ARGUMENTS if arguments is None else arguments),
            authorization_instance_id=authorization_id,
            context=copy.deepcopy(AUTH_CONTEXT if context is None else context),
        )

    def test_one_use_authorization_rejects_fresh_operation_id(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            provider_db = str(Path(directory) / "provider.sqlite")
            store = DurableRunStore(checkpoint)
            provider = SQLiteMockEffectProvider(provider_db, honors_idempotency_key=True)
            self._issue(store)
            self._prepare(store, "fresh-op-1")
            first = execute_durable_operation(
                store, provider, "fresh-op-1", "owner-1",
                current_context=AUTH_CONTEXT,
            )
            self.assertEqual(first["provider_effect_count"], 1)
            self.assertEqual(provider.count("fresh-op-1"), 1)

            with self.assertRaisesRegex(PermissionError, "budget exhausted"):
                self._prepare(store, "fresh-op-2")
            self.assertEqual(provider.count("fresh-op-2"), 0)

    def test_one_confirmation_event_cannot_mint_a_second_authorization_id(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableRunStore(str(Path(directory) / "checkpoint.sqlite"))
            self._issue(store)
            with self.assertRaisesRegex(ValueError, "cannot mint another"):
                self._issue(
                    store,
                    authorization_id="auth-2",
                    confirmation_id="confirm-1",
                )

    def test_independent_confirmations_allow_the_same_action_twice(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            provider_db = str(Path(directory) / "provider.sqlite")
            store = DurableRunStore(checkpoint)
            provider = SQLiteMockEffectProvider(provider_db, honors_idempotency_key=True)
            self._issue(store, authorization_id="auth-1", confirmation_id="confirm-1")
            self._issue(store, authorization_id="auth-2", confirmation_id="confirm-2")
            self._prepare(store, "independent-op-1", authorization_id="auth-1")
            self._prepare(store, "independent-op-2", authorization_id="auth-2")

            first = execute_durable_operation(
                store, provider, "independent-op-1", "owner-1",
                current_context=AUTH_CONTEXT,
            )
            second = execute_durable_operation(
                store, provider, "independent-op-2", "owner-1",
                current_context=AUTH_CONTEXT,
            )
            self.assertEqual(first["provider_effect_count"], 1)
            self.assertEqual(second["provider_effect_count"], 1)
            self.assertEqual(provider.count("independent-op-1"), 1)
            self.assertEqual(provider.count("independent-op-2"), 1)

    def test_context_drift_requires_fresh_confirmation_before_effect(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            provider_db = str(Path(directory) / "provider.sqlite")
            store = DurableRunStore(checkpoint)
            provider = SQLiteMockEffectProvider(provider_db, honors_idempotency_key=True)
            self._issue(store)
            self._prepare(store, "context-drift-op")
            changed_context = {"task_id": "task-2", "target_digest": "target-v1"}

            with self.assertRaisesRegex(PermissionError, "context changed"):
                execute_durable_operation(
                    store, provider, "context-drift-op", "owner-1",
                    current_context=changed_context,
                )
            self.assertEqual(provider.count("context-drift-op"), 0)

    def test_executor_and_permission_profile_drift_require_fresh_confirmation(self):
        # This checks value binding only; current_context remains caller-supplied
        # in this mock harness and is not an authenticated host observation.
        authorized_context = {
            **AUTH_CONTEXT,
            "executor_id": "agent:writer",
            "permission_profile_sha256": "a" * 64,
        }
        drifted_contexts = (
            ("executor_identity", {**authorized_context, "executor_id": "agent:admin"}),
            ("permission_profile", {
                **authorized_context,
                "permission_profile_sha256": "b" * 64,
            }),
        )
        for label, changed_context in drifted_contexts:
            with self.subTest(scope_dimension=label):
                with tempfile.TemporaryDirectory() as directory:
                    checkpoint = str(Path(directory) / "checkpoint.sqlite")
                    provider_db = str(Path(directory) / "provider.sqlite")
                    store = DurableRunStore(checkpoint)
                    provider = SQLiteMockEffectProvider(
                        provider_db, honors_idempotency_key=True
                    )
                    operation_id = f"scope-drift-{label}"
                    self._issue(store, context=authorized_context)
                    self._prepare(store, operation_id, context=authorized_context)

                    with self.assertRaisesRegex(PermissionError, "context changed"):
                        execute_durable_operation(
                            store, provider, operation_id, "owner-1",
                            current_context=changed_context,
                        )
                    self.assertEqual(provider.count(operation_id), 0)

    def test_action_drift_is_rejected_before_operation_is_prepared(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableRunStore(str(Path(directory) / "checkpoint.sqlite"))
            self._issue(store)
            changed_arguments = {"title": "Different task"}
            with self.assertRaisesRegex(PermissionError, "action digest mismatch"):
                self._prepare(
                    store, "action-drift-op", arguments=changed_arguments
                )

    def test_retry_of_same_operation_does_not_consume_budget_twice(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            provider_db = str(Path(directory) / "provider.sqlite")
            store = DurableRunStore(checkpoint)
            provider = SQLiteMockEffectProvider(provider_db, honors_idempotency_key=True)
            self._issue(store)
            first_prepare = self._prepare(store, "same-op")
            second_prepare = self._prepare(store, "same-op")
            self.assertEqual(first_prepare["status"], "PENDING")
            self.assertEqual(second_prepare["status"], "PENDING")

            first = execute_durable_operation(
                store, provider, "same-op", "owner-1",
                current_context=AUTH_CONTEXT,
            )
            retry = execute_durable_operation(
                store, provider, "same-op", "owner-1",
                current_context=AUTH_CONTEXT,
            )
            self.assertFalse(first["replayed_from_checkpoint"])
            self.assertTrue(retry["replayed_from_checkpoint"])
            self.assertEqual(provider.count("same-op"), 1)

    def test_explicit_multi_use_budget_allows_only_its_declared_count(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            provider_db = str(Path(directory) / "provider.sqlite")
            store = DurableRunStore(checkpoint)
            provider = SQLiteMockEffectProvider(provider_db, honors_idempotency_key=True)
            self._issue(store, budget=2)
            self._prepare(store, "budget-op-1")
            self._prepare(store, "budget-op-2")
            with self.assertRaisesRegex(PermissionError, "budget exhausted"):
                self._prepare(store, "budget-op-3")

            execute_durable_operation(
                store, provider, "budget-op-1", "owner-1",
                current_context=AUTH_CONTEXT,
            )
            execute_durable_operation(
                store, provider, "budget-op-2", "owner-1",
                current_context=AUTH_CONTEXT,
            )
            self.assertEqual(provider.count("budget-op-1"), 1)
            self.assertEqual(provider.count("budget-op-2"), 1)
            self.assertEqual(provider.count("budget-op-3"), 0)

    def test_concurrent_fresh_operation_ids_cannot_oversubscribe_one_authorization(self):
        import time

        with tempfile.TemporaryDirectory() as directory:
            checkpoint = str(Path(directory) / "checkpoint.sqlite")
            provider_db = str(Path(directory) / "provider.sqlite")
            ready_paths = [Path(directory) / f"auth-ready-{index}" for index in range(2)]
            release = Path(directory) / "auth-release"
            store = DurableRunStore(checkpoint)
            self._issue(store, authorization_id="auth-concurrent", confirmation_id="confirm-concurrent")

            worker_code = textwrap.dedent("""
                import json, sys, time
                from pathlib import Path
                from tools.auren_execution_harness import DurableRunStore

                checkpoint, operation_id, ready_path, release_path = sys.argv[1:]
                Path(ready_path).write_text("ready", encoding="utf-8")
                deadline = time.monotonic() + 15
                while not Path(release_path).exists():
                    if time.monotonic() >= deadline:
                        raise TimeoutError("authorization race barrier timed out")
                    time.sleep(0.01)

                store = DurableRunStore(checkpoint)
                try:
                    result = store.prepare(
                        operation_id,
                        "owner-1",
                        "create_task",
                        {"title": "Authorized task"},
                        authorization_instance_id="auth-concurrent",
                        context={"task_id": "task-1", "target_digest": "target-v1"},
                    )
                    print(json.dumps({
                        "accepted": True,
                        "operation_id": operation_id,
                        "status": result["status"],
                    }, sort_keys=True))
                except Exception as exc:
                    print(json.dumps({
                        "accepted": False,
                        "operation_id": operation_id,
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                    }, sort_keys=True))
            """)

            processes = []
            try:
                for index, ready in enumerate(ready_paths):
                    operation_id = f"concurrent-fresh-op-{index}"
                    processes.append(subprocess.Popen(
                        [
                            sys.executable, "-c", worker_code, checkpoint, operation_id,
                            str(ready), str(release),
                        ],
                        cwd=str(Path(__file__).resolve().parents[1]),
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                    ))

                deadline = time.monotonic() + 15
                while not all(path.exists() for path in ready_paths):
                    exited = [process for process in processes if process.poll() is not None]
                    if exited:
                        details = [process.communicate() for process in exited]
                        self.fail(f"authorization worker exited before race barrier: {details}")
                    if time.monotonic() >= deadline:
                        self.fail("both authorization workers did not reach the race barrier")
                    time.sleep(0.01)

                release.write_text("go", encoding="utf-8")
                outputs = []
                for process in processes:
                    stdout, stderr = process.communicate(timeout=20)
                    self.assertEqual(process.returncode, 0, stderr)
                    lines = [line for line in stdout.splitlines() if line.strip()]
                    self.assertTrue(lines, f"authorization worker emitted no result; stderr={stderr}")
                    outputs.append(json.loads(lines[-1]))
            finally:
                if not release.exists():
                    release.write_text("abort", encoding="utf-8")
                for process in processes:
                    if process.poll() is None:
                        process.kill()
                for process in processes:
                    process.communicate()

            accepted = [item for item in outputs if item["accepted"]]
            rejected = [item for item in outputs if not item["accepted"]]
            self.assertEqual(len(accepted), 1, outputs)
            self.assertEqual(len(rejected), 1, outputs)
            self.assertEqual(rejected[0]["error_type"], "PermissionError")

            with sqlite3.connect(checkpoint) as connection:
                auth_row = connection.execute(
                    "SELECT consumed_count, execution_budget FROM authorization_instances "
                    "WHERE authorization_instance_id = ?",
                    ("auth-concurrent",),
                ).fetchone()
                operation_count = connection.execute(
                    "SELECT COUNT(*) FROM operations WHERE authorization_instance_id = ?",
                    ("auth-concurrent",),
                ).fetchone()[0]
            self.assertEqual(auth_row, (1, 1))
            self.assertEqual(operation_count, 1)

            provider = SQLiteMockEffectProvider(provider_db, honors_idempotency_key=True)
            accepted_id = accepted[0]["operation_id"]
            rejected_id = rejected[0]["operation_id"]
            execute_durable_operation(
                store, provider, accepted_id, "owner-1",
                current_context=AUTH_CONTEXT,
            )
            self.assertEqual(provider.count(accepted_id), 1)
            self.assertEqual(provider.count(rejected_id), 0)
