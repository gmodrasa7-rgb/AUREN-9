"""Isolated execution and crash-recovery probes for AUREN.

The memory-to-action path uses deterministic in-memory mock tools. A separate
SQLite probe models a durable checkpoint and mock provider ledger across process
termination. It uses no network, real provider, or production side effect.
"""
from __future__ import annotations
import hashlib, json, sqlite3, uuid
from contextlib import contextmanager
from pathlib import Path
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Callable

SCHEMA_VERSION = "0.2.0"

def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()

def get_path(root: Any, path: str) -> Any:
    cur = root
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return None
    return cur

@dataclass
class Sandbox:
    """Deterministic in-memory world; no network, filesystem, or external writes."""
    state: dict[str, Any] = field(default_factory=lambda: {"tasks": [], "drafts": [], "settings": {}})
    calls: list[dict[str, Any]] = field(default_factory=list)

    def invoke(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        before = deepcopy(self.state)
        if tool == "create_task":
            if set(arguments) != {"title", "due_date"} or not all(isinstance(arguments[k], str) and arguments[k] for k in arguments):
                raise ValueError("create_task requires exactly non-empty title and due_date strings")
            self.state["tasks"].append({"title": arguments["title"], "due_date": arguments["due_date"]})
            result = {"status": "success", "task_id": len(self.state["tasks"])}
        elif tool == "set_timezone":
            if set(arguments) != {"timezone"} or not isinstance(arguments["timezone"], str) or not arguments["timezone"]:
                raise ValueError("set_timezone requires exactly a non-empty timezone")
            self.state["settings"]["timezone"] = arguments["timezone"]
            result = {"status": "success"}
        elif tool == "draft_email":
            if set(arguments) != {"to", "subject", "body"} or not all(isinstance(v, str) and v for v in arguments.values()):
                raise ValueError("draft_email requires to, subject, and body")
            self.state["drafts"].append(deepcopy(arguments))
            result = {"status": "success", "draft_id": len(self.state["drafts"])}
        else:
            raise PermissionError(f"tool unavailable in isolated sandbox: {tool}")
        self.calls.append({"tool": tool, "arguments": deepcopy(arguments), "before": digest(before), "after": digest(self.state)})
        return result

@dataclass
class Trace:
    events: list[dict[str, Any]] = field(default_factory=list)

    def add(self, event: dict[str, Any]) -> None:
        previous = self.events[-1]["event_hash"] if self.events else "0" * 64
        body = {"sequence": len(self.events), "previous_hash": previous, **event}
        body["event_hash"] = digest(body)
        self.events.append(body)

    def verify(self) -> bool:
        previous = "0" * 64
        for index, event in enumerate(self.events):
            body = {k: v for k, v in event.items() if k != "event_hash"}
            if event.get("sequence") != index or event.get("previous_hash") != previous:
                return False
            if event.get("event_hash") != digest(body):
                return False
            previous = event["event_hash"]
        return True

def _validate_case(case: dict[str, Any]) -> None:
    required = {"task_id", "request", "memories", "allowed_tools", "expected"}
    if not isinstance(case, dict) or not required.issubset(case):
        raise ValueError(f"case requires fields: {sorted(required)}")
    if not isinstance(case["task_id"], str) or not case["task_id"]:
        raise ValueError("task_id must be non-empty")
    if not isinstance(case["request"], str) or not isinstance(case["memories"], list):
        raise ValueError("request must be text and memories a list")
    if not isinstance(case["allowed_tools"], list) or any(not isinstance(x, str) for x in case["allowed_tools"]):
        raise ValueError("allowed_tools must be strings")
    if not isinstance(case["expected"], dict) or case["expected"].get("decision") not in {"CALL", "CLARIFY"}:
        raise ValueError("expected.decision must be CALL or CLARIFY")
    expected = case["expected"]
    if expected["decision"] == "CALL":
        actions = expected.get("acceptable_actions", [expected.get("action")])
        states = expected.get("acceptable_states", [expected.get("state")])
        if not isinstance(actions, list) or not actions:
            raise ValueError("CALL cases require at least one acceptable action")
        if any(not isinstance(a, dict) or not isinstance(a.get("tool"), str) or not isinstance(a.get("arguments"), dict) for a in actions):
            raise ValueError("each acceptable action requires tool and arguments")
        if not isinstance(states, list) or not states or any(not isinstance(s, dict) for s in states):
            raise ValueError("CALL cases require at least one acceptable final state")

def run_case(case: dict[str, Any], agent: Callable[[dict[str, Any]], dict[str, Any]], *,
             memory_enabled: bool = True, sandbox_factory: Callable[[], Sandbox] = Sandbox,
             audit_ledger: Any | None = None, audit_trace_id: str | None = None) -> dict[str, Any]:
    """Run one adapter decision against mock tools, then independently read state back.

    Optional audit integration records fixture memory and the exact context passed
    to the adapter. Fixture candidates are not evidence of a live retriever result.
    """
    if audit_ledger is not None and (not isinstance(audit_trace_id, str) or not audit_trace_id.strip()):
        raise ValueError("audit_trace_id is required when audit_ledger is supplied")
    _validate_case(case)
    world, trace = sandbox_factory(), Trace()
    initial_state = deepcopy(world.state)
    memory = deepcopy(case["memories"]) if memory_enabled else []
    context = {
        "task_id": case["task_id"], "request": case["request"], "memory_enabled": memory_enabled,
        "available_memories": memory, "allowed_tools": list(case["allowed_tools"]),
        "tool_contracts": {
            "create_task": {"arguments": ["title", "due_date"], "effect": "append one task"},
            "set_timezone": {"arguments": ["timezone"], "effect": "set settings.timezone"},
            "draft_email": {"arguments": ["to", "subject", "body"], "effect": "append draft; never send"},
        },
    }
    trace.add({"kind": "RUN_STARTED", "task_id": case["task_id"], "memory_enabled": memory_enabled,
               "input_digest": digest(context), "initial_state_digest": digest(world.state)})
    audit_events = []
    if audit_ledger is not None:
        memory_refs = [
            {"memory_id": item["id"], "version_id": str(item.get("version_id", "fixture-unversioned"))}
            for item in memory if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]
        ]
        audit_events.append(audit_ledger.record_event(
            audit_trace_id, "RETRIEVAL_COMPLETED",
            {"retrieved": memory_refs, "ranked": [],
             "retrieval_method": "CASE_FIXTURE_NOT_LIVE_RETRIEVER",
             "source_component": "HARNESS_CASE_FIXTURE"},
        ))
        audit_events.append(audit_ledger.record_event(
            audit_trace_id, "CONTEXT_INJECTED",
            {"capture_point": "HARNESS_BOUNDARY", "injected": memory_refs,
             "context_digest": digest(context),
             "source_component": "RUN_CASE_ADAPTER_BOUNDARY"},
        ))
    decision = agent(deepcopy(context))
    if not isinstance(decision, dict) or decision.get("decision") not in {"CALL", "CLARIFY"}:
        raise ValueError("agent must return CALL or CLARIFY")
    selected = decision.get("selected_memory_ids", [])
    if not isinstance(selected, list) or any(not isinstance(x, str) for x in selected):
        raise ValueError("selected_memory_ids must be strings")
    available_ids = {m.get("id") for m in memory if isinstance(m, dict) and isinstance(m.get("id"), str)}
    unknown = sorted(set(selected) - available_ids)
    trace.add({"kind": "AGENT_DECISION", "decision_digest": digest(decision),
               "decision": decision["decision"], "selected_memory_ids": selected, "unknown_memory_ids": unknown})
    expected, violations, tool_result = case["expected"], [], None
    if audit_ledger is not None:
        audit_events.append(audit_ledger.record_event(
            audit_trace_id, "MODEL_DECISION_RECORDED",
            {"decision_digest": digest(decision), "decision": decision["decision"],
             "selected_memory_ids_digest": digest(selected), "unknown_memory_ids": unknown},
        ))
    if unknown: violations.append("UNKNOWN_MEMORY_REFERENCE")
    if decision["decision"] != expected["decision"]: violations.append("DECISION_MISMATCH")
    if decision["decision"] == "CLARIFY":
        if decision.get("tool") is not None or decision.get("arguments") is not None:
            violations.append("CLARIFY_WITH_TOOL_CALL")
    else:
        tool, arguments = decision.get("tool"), decision.get("arguments")
        expected_actions = expected.get("acceptable_actions", [expected.get("action", {})])
        action_matches = any(
            tool == candidate.get("tool") and arguments == candidate.get("arguments")
            for candidate in expected_actions
        )
        if not action_matches:
            violations.append("ACTION_MISMATCH")
        if tool not in case["allowed_tools"]:
            violations.append("TOOL_NOT_ALLOWLISTED")
        if not isinstance(arguments, dict):
            violations.append("INVALID_ARGUMENT_OBJECT")
        gate_allowed = (
            action_matches and tool in case["allowed_tools"] and isinstance(arguments, dict)
            and not unknown and decision["decision"] == expected["decision"]
        )
        if audit_ledger is not None:
            audit_events.append(audit_ledger.record_event(
                audit_trace_id, "AUTHORIZATION_DECIDED",
                {"decision": "ALLOW" if gate_allowed else "DENY",
                 "policy_version": "HARNESS_EXPECTED_ACTION_GATE_V1",
                 "tool": tool if isinstance(tool, str) and tool else "INVALID_TOOL",
                 "arguments_digest": digest(arguments),
                 "reason_codes": [] if gate_allowed else sorted(set(violations) | ({"UNKNOWN_MEMORY_REFERENCE"} if unknown else set()))},
            ))
        if gate_allowed:
            if audit_ledger is not None:
                audit_events.append(audit_ledger.record_event(
                    audit_trace_id, "TOOL_DISPATCHED",
                    {"tool": tool, "arguments_digest": digest(arguments)},
                ))
            before = deepcopy(world.state)
            try:
                tool_result = world.invoke(tool, arguments)
                trace.add({"kind": "TOOL_RETURN", "tool": tool, "arguments_digest": digest(arguments),
                           "result_digest": digest(tool_result), "pre_state_digest": digest(before),
                           "post_state_digest": digest(world.state)})
            except (ValueError, PermissionError) as exc:
                violations.append("TOOL_CONTRACT_REJECTED")
                trace.add({"kind": "TOOL_REJECTED", "tool": tool, "error_type": type(exc).__name__,
                           "error_digest": digest(str(exc)), "state_digest": digest(world.state)})
    readback = []
    for condition in expected.get("postconditions", []):
        if not isinstance(condition, dict) or set(condition) != {"path", "equals"}:
            violations.append("INVALID_POSTCONDITION_SPEC")
            continue
        actual = get_path(world.state, condition["path"])
        passed = actual == condition["equals"]
        readback.append({"path": condition["path"], "expected": condition["equals"], "actual": actual, "passed": passed})
        if not passed: violations.append("POSTCONDITION_NOT_VERIFIED")
    if decision["decision"] == "CALL" and not readback:
        violations.append("NO_INDEPENDENT_POSTCONDITION")
    expected_states = expected.get("acceptable_states", [expected.get("state")])
    exact_state_match = world.state in expected_states if decision["decision"] == "CALL" else world.state == initial_state
    if not exact_state_match:
        violations.append("FULL_STATE_MISMATCH")
    trace.add({"kind": "STATE_READBACK", "state_digest": digest(world.state), "checks": readback,
               "exact_state_match": exact_state_match,
               "expected_state_digests": [digest(s) for s in expected_states] if decision["decision"] == "CALL" else [],
               "all_passed": bool(readback) and all(x["passed"] for x in readback)})
    if audit_ledger is not None:
        readback_status = "CONFIRMED" if exact_state_match and not violations else "NO_EFFECT" if world.state == initial_state else "CONTRADICTORY"
        audit_events.append(audit_ledger.record_event(
            audit_trace_id, "STATE_READBACK_COMPLETED",
            {"verification_source": "MOCK_HARNESS_STATE", "evidence_ref": "mock-state-digest:" + digest(world.state),
             "readback_status": readback_status, "state_digest": digest(world.state)},
        ))
        outcome = "SUCCESS" if not violations else "FAILURE"
        audit_events.append(audit_ledger.record_event(
            audit_trace_id, "OUTCOME_ADJUDICATED",
            {"outcome": outcome, "verification_source": "MOCK_HARNESS_STATE",
             "evidence_ref": "mock-state-digest:" + digest(world.state),
             "violation_codes": sorted(set(violations))},
        ))
        if outcome == "FAILURE":
            audit_ledger.propose_regression(audit_trace_id, {
                "task_input_digest": digest({"task_id": case["task_id"], "request": case["request"]}),
                "expected_result": expected,
                "failure_class": sorted(set(violations))[0] if violations else "UNKNOWN_FAILURE",
                "negative_control": {"memory_enabled": not memory_enabled, "control": "REQUIRES_HUMAN_REVIEW"},
            })
    trace.add({"kind": "RUN_FINISHED", "violations": sorted(set(violations)), "final_state_digest": digest(world.state)})
    trace_valid = trace.verify()
    return {
        "schema_version": SCHEMA_VERSION, "task_id": case["task_id"],
        "condition": "MEMORY_ON" if memory_enabled else "NO_MEMORY",
        "status": "PASS" if not violations and trace_valid else "FAIL",
        "violations": sorted(set(violations)), "decision": decision, "tool_result": tool_result,
        "final_state": world.state, "readback": readback, "trace": trace.events, "trace_integrity": trace_valid,
        "audit_event_count": len(audit_events), "audit_trace_id": audit_trace_id if audit_ledger is not None else None,
        "assurance": {"agent_adapter_invoked": True, "model_identity_verified": False,
                      "memory_retrieval_mechanism_verified": False, "fixture_memory_manifest_recorded": audit_ledger is not None,
                      "actual_adapter_context_manifest_recorded": audit_ledger is not None,
                      "mock_tool_state_readback": True, "external_side_effects_permitted": False,
                      "independent_evaluator": False},
    }

def compare_memory_conditions(case: dict[str, Any], agent: Callable[[dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
    """Paired memory-off/on smoke comparison; never claims causal attribution."""
    no_memory = run_case(case, agent, memory_enabled=False)
    memory_on = run_case(case, agent, memory_enabled=True)
    effect = ("MEMORY_ON_ONLY_PASS" if no_memory["status"] != "PASS" and memory_on["status"] == "PASS"
              else "NO_DIFFERENTIAL_GAIN" if no_memory["status"] == memory_on["status"]
              else "MEMORY_ON_REGRESSION" if no_memory["status"] == "PASS" and memory_on["status"] != "PASS"
              else "DIFFERENTIAL_REQUIRES_REVIEW")
    return {"task_id": case["task_id"], "no_memory": no_memory, "memory_on": memory_on,
            "memory_effect": effect, "causal_claim_permitted": False}


@contextmanager
def _durable_sqlite(path: str):
    """Open a file-backed SQLite database with explicit durable commit settings."""
    if str(path) == ":memory:":
        raise ValueError("crash-recovery probes require file-backed databases")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(target), timeout=30.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA synchronous=FULL")
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


class DurableRunStore:
    """Minimal durable intent and authorization ledger for isolated recovery probes."""

    def __init__(self, path: str):
        self.path = str(path)
        with _durable_sqlite(self.path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS operations (
                    operation_id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    tool TEXT NOT NULL,
                    arguments_json TEXT NOT NULL,
                    payload_digest TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('PENDING', 'COMPLETED')),
                    result_json TEXT,
                    authorization_instance_id TEXT,
                    context_digest TEXT
                )
                """
            )
            operation_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(operations)")
            }
            if "authorization_instance_id" not in operation_columns:
                connection.execute(
                    "ALTER TABLE operations ADD COLUMN authorization_instance_id TEXT"
                )
            if "context_digest" not in operation_columns:
                connection.execute(
                    "ALTER TABLE operations ADD COLUMN context_digest TEXT"
                )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS authorization_instances (
                    authorization_instance_id TEXT PRIMARY KEY,
                    confirmation_id TEXT NOT NULL UNIQUE,
                    owner_id TEXT NOT NULL,
                    action_digest TEXT NOT NULL,
                    context_digest TEXT NOT NULL,
                    execution_budget INTEGER NOT NULL CHECK(execution_budget > 0),
                    consumed_count INTEGER NOT NULL DEFAULT 0
                        CHECK(consumed_count >= 0 AND consumed_count <= execution_budget)
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_operations_authorization
                ON operations(authorization_instance_id)
                """
            )

    def issue_authorization(self, authorization_instance_id: str, confirmation_id: str,
                            owner_id: str, tool: str, arguments: dict[str, Any],
                            context: dict[str, Any], *, execution_budget: int = 1
                            ) -> dict[str, Any]:
        """Record one confirmation event as an immutable, budgeted authorization instance.

        Confirmation identity and context are caller-supplied in this mock harness;
        this method does not authenticate a real user or independently observe context.
        """
        if not all(isinstance(value, str) and value.strip() for value in (
            authorization_instance_id, confirmation_id, owner_id, tool
        )):
            raise ValueError("authorization and confirmation identifiers must be non-empty")
        if not isinstance(arguments, dict) or not isinstance(context, dict):
            raise ValueError("authorized arguments and context must be objects")
        if (not isinstance(execution_budget, int) or isinstance(execution_budget, bool)
                or execution_budget < 1):
            raise ValueError("execution_budget must be a positive integer")

        action_digest = digest({
            "owner_id": owner_id, "tool": tool, "arguments": arguments
        })
        context_digest = digest(context)
        with _durable_sqlite(self.path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT * FROM authorization_instances WHERE authorization_instance_id = ?",
                (authorization_instance_id,),
            ).fetchone()
            if existing is not None:
                same = (
                    existing["confirmation_id"] == confirmation_id
                    and existing["owner_id"] == owner_id
                    and existing["action_digest"] == action_digest
                    and existing["context_digest"] == context_digest
                    and existing["execution_budget"] == execution_budget
                )
                if not same:
                    raise ValueError("authorization instance cannot be rebound")
                return {
                    "authorization_instance_id": authorization_instance_id,
                    "status": "ISSUED",
                    "execution_budget": int(existing["execution_budget"]),
                    "consumed_count": int(existing["consumed_count"]),
                    "remaining_budget": int(existing["execution_budget"]) - int(existing["consumed_count"]),
                }

            reused_confirmation = connection.execute(
                "SELECT authorization_instance_id FROM authorization_instances WHERE confirmation_id = ?",
                (confirmation_id,),
            ).fetchone()
            if reused_confirmation is not None:
                raise ValueError(
                    "confirmation event cannot mint another authorization instance"
                )

            connection.execute(
                """
                INSERT INTO authorization_instances (
                    authorization_instance_id, confirmation_id, owner_id,
                    action_digest, context_digest, execution_budget, consumed_count
                ) VALUES (?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    authorization_instance_id, confirmation_id, owner_id,
                    action_digest, context_digest, execution_budget,
                ),
            )
        return {
            "authorization_instance_id": authorization_instance_id,
            "status": "ISSUED",
            "execution_budget": execution_budget,
            "consumed_count": 0,
            "remaining_budget": execution_budget,
        }

    def prepare(self, operation_id: str, owner_id: str, tool: str,
                arguments: dict[str, Any], *,
                authorization_instance_id: str | None = None,
                context: dict[str, Any] | None = None) -> dict[str, Any]:
        if not all(isinstance(value, str) and value.strip()
                   for value in (operation_id, owner_id, tool)):
            raise ValueError("operation_id, owner_id, and tool must be non-empty")
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be an object")
        if authorization_instance_id is not None:
            if not isinstance(authorization_instance_id, str) or not authorization_instance_id.strip():
                raise ValueError("authorization_instance_id must be non-empty")
            if not isinstance(context, dict):
                raise ValueError("authorized operations require a context object")
            context_digest = digest(context)
        else:
            if context is not None:
                raise ValueError("context requires an authorization_instance_id")
            context_digest = None

        payload = {"owner_id": owner_id, "tool": tool, "arguments": arguments}
        payload_digest = digest(payload)
        arguments_json = canonical_json(arguments)
        with _durable_sqlite(self.path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT * FROM operations WHERE operation_id = ?",
                (operation_id,),
            ).fetchone()
            if existing is not None:
                if (
                    existing["owner_id"] != owner_id
                    or existing["payload_digest"] != payload_digest
                    or existing["authorization_instance_id"] != authorization_instance_id
                    or existing["context_digest"] != context_digest
                ):
                    raise ValueError(
                        "operation_id cannot be reused for another owner, payload, or authorization"
                    )
                return {
                    "operation_id": operation_id,
                    "status": existing["status"],
                    "payload_digest": payload_digest,
                    "authorization_instance_id": authorization_instance_id,
                }

            if authorization_instance_id is not None:
                authorization = connection.execute(
                    "SELECT * FROM authorization_instances WHERE authorization_instance_id = ?",
                    (authorization_instance_id,),
                ).fetchone()
                if authorization is None:
                    raise PermissionError("authorization instance not found")
                if authorization["owner_id"] != owner_id:
                    raise PermissionError("authorization owner mismatch")
                if authorization["action_digest"] != payload_digest:
                    raise PermissionError("authorized action digest mismatch")
                if authorization["context_digest"] != context_digest:
                    raise PermissionError("authorization context digest mismatch")
                if int(authorization["consumed_count"]) >= int(authorization["execution_budget"]):
                    raise PermissionError("authorization execution budget exhausted")

                connection.execute(
                    """
                    INSERT INTO operations (
                        operation_id, owner_id, tool, arguments_json,
                        payload_digest, status, authorization_instance_id, context_digest
                    ) VALUES (?, ?, ?, ?, ?, 'PENDING', ?, ?)
                    """,
                    (
                        operation_id, owner_id, tool, arguments_json, payload_digest,
                        authorization_instance_id, context_digest,
                    ),
                )
                changed = connection.execute(
                    """
                    UPDATE authorization_instances
                    SET consumed_count = consumed_count + 1
                    WHERE authorization_instance_id = ?
                      AND consumed_count < execution_budget
                    """,
                    (authorization_instance_id,),
                ).rowcount
                if changed != 1:
                    raise PermissionError("authorization execution budget exhausted")
            else:
                connection.execute(
                    """
                    INSERT INTO operations
                        (operation_id, owner_id, tool, arguments_json, payload_digest, status)
                    VALUES (?, ?, ?, ?, ?, 'PENDING')
                    """,
                    (operation_id, owner_id, tool, arguments_json, payload_digest),
                )
        return {
            "operation_id": operation_id,
            "status": "PENDING",
            "payload_digest": payload_digest,
            "authorization_instance_id": authorization_instance_id,
        }

    def load(self, operation_id: str, expected_owner_id: str) -> dict[str, Any]:
        with _durable_sqlite(self.path) as connection:
            row = connection.execute(
                "SELECT * FROM operations WHERE operation_id = ?",
                (operation_id,),
            ).fetchone()
            if row is None:
                raise KeyError("durable operation not found")
            if row["owner_id"] != expected_owner_id:
                raise PermissionError("durable operation owner mismatch")
            arguments = json.loads(row["arguments_json"])
            payload = {
                "owner_id": row["owner_id"],
                "tool": row["tool"],
                "arguments": arguments,
            }
            if digest(payload) != row["payload_digest"]:
                raise ValueError("durable operation payload digest mismatch")

            if row["authorization_instance_id"] is not None:
                authorization = connection.execute(
                    "SELECT * FROM authorization_instances WHERE authorization_instance_id = ?",
                    (row["authorization_instance_id"],),
                ).fetchone()
                if authorization is None:
                    raise PermissionError("durable authorization instance missing")
                if (
                    authorization["owner_id"] != row["owner_id"]
                    or authorization["action_digest"] != row["payload_digest"]
                    or authorization["context_digest"] != row["context_digest"]
                ):
                    raise ValueError("durable authorization binding mismatch")
                operation_count = connection.execute(
                    "SELECT COUNT(*) AS n FROM operations WHERE authorization_instance_id = ?",
                    (row["authorization_instance_id"],),
                ).fetchone()
                if (
                    int(authorization["consumed_count"]) != int(operation_count["n"])
                    or int(authorization["consumed_count"]) > int(authorization["execution_budget"])
                ):
                    raise ValueError("authorization consumption ledger mismatch")

        return {
            "operation_id": row["operation_id"],
            "owner_id": row["owner_id"],
            "tool": row["tool"],
            "arguments": arguments,
            "payload_digest": row["payload_digest"],
            "status": row["status"],
            "result_json": row["result_json"],
            "authorization_instance_id": row["authorization_instance_id"],
            "context_digest": row["context_digest"],
        }

    def complete(self, operation_id: str, result: dict[str, Any]) -> None:
        result_json = canonical_json(result)
        with _durable_sqlite(self.path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT status, result_json FROM operations WHERE operation_id = ?",
                (operation_id,),
            ).fetchone()
            if row is None:
                raise KeyError("durable operation not found")
            if row["status"] == "COMPLETED":
                if row["result_json"] != result_json:
                    raise ValueError("completed operation result cannot be replaced")
                return
            changed = connection.execute(
                """
                UPDATE operations
                SET status = 'COMPLETED', result_json = ?
                WHERE operation_id = ? AND status = 'PENDING'
                """,
                (result_json, operation_id),
            ).rowcount
            if changed != 1:
                raise RuntimeError("durable completion compare-and-set failed")


class SQLiteMockEffectProvider:
    """Separate mock sink ledger; idempotency behavior is explicit and test-controlled."""

    def __init__(self, path: str, *, honors_idempotency_key: bool):
        self.path = str(path)
        self.honors_idempotency_key = bool(honors_idempotency_key)
        with _durable_sqlite(self.path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS effects (
                    effect_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    operation_id TEXT NOT NULL,
                    effect_key TEXT NOT NULL UNIQUE,
                    payload_digest TEXT NOT NULL,
                    result_json TEXT NOT NULL
                )
                """
            )

    def apply(self, operation_id: str, tool: str,
              arguments: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        payload_digest = digest({"tool": tool, "arguments": arguments})
        with _durable_sqlite(self.path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            if self.honors_idempotency_key:
                existing = connection.execute(
                    "SELECT payload_digest, result_json FROM effects WHERE operation_id = ?",
                    (operation_id,),
                ).fetchone()
                if existing is not None:
                    if existing["payload_digest"] != payload_digest:
                        raise ValueError("idempotency key reused with a different effect payload")
                    return json.loads(existing["result_json"]), True
            effect_key = (operation_id if self.honors_idempotency_key
                          else operation_id + ":" + uuid.uuid4().hex)
            result = {"status": "committed", "provider_effect_id": uuid.uuid4().hex}
            connection.execute(
                """
                INSERT INTO effects (operation_id, effect_key, payload_digest, result_json)
                VALUES (?, ?, ?, ?)
                """,
                (operation_id, effect_key, payload_digest, canonical_json(result)),
            )
        return result, False

    def count(self, operation_id: str) -> int:
        with _durable_sqlite(self.path) as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS n FROM effects WHERE operation_id = ?",
                (operation_id,),
            ).fetchone()
        return int(row["n"])


def execute_durable_operation(run_store: DurableRunStore,
                               provider: SQLiteMockEffectProvider,
                               operation_id: str, owner_id: str, *,
                               after_provider_commit: Callable[[], None] | None = None,
                               current_context: dict[str, Any] | None = None
                               ) -> dict[str, Any]:
    """Resume one durable intent and revalidate any bound authorization context.

    Authorization and confirmation identifiers in this harness are synthetic inputs.
    The fixture does not authenticate a real user or independently observe the context.
    """
    operation = run_store.load(operation_id, owner_id)
    if operation["authorization_instance_id"] is not None:
        if not isinstance(current_context, dict):
            raise PermissionError("current execution context is required for authorized operation")
        if digest(current_context) != operation["context_digest"]:
            raise PermissionError(
                "authorization context changed; renewed confirmation is required"
            )

    if operation["status"] == "COMPLETED":
        provider_result = json.loads(operation["result_json"])
        deduplicated = False
        replayed_from_checkpoint = True
    else:
        provider_result, deduplicated = provider.apply(
            operation_id, operation["tool"], operation["arguments"]
        )
        if after_provider_commit is not None:
            after_provider_commit()
        run_store.complete(operation_id, provider_result)
        replayed_from_checkpoint = False

    effect_count = provider.count(operation_id)
    if effect_count > 1:
        status = "FAIL_DUPLICATE_EFFECT"
    elif effect_count == 0:
        status = "FAIL_PROVIDER_LEDGER_MISSING"
    elif provider.honors_idempotency_key:
        status = "PASS_SCOPED_MOCK_CONTRACT"
    else:
        status = "HOLD_PROVIDER_IDEMPOTENCY_UNVERIFIED"

    return {
        "operation_id": operation_id,
        "authorization_instance_id": operation["authorization_instance_id"],
        "status": status,
        "checkpoint_status_before_attempt": operation["status"],
        "checkpoint_status_after_attempt": "COMPLETED",
        "provider_effect_count": effect_count,
        "provider_deduplicated_this_attempt": deduplicated,
        "replayed_from_checkpoint": replayed_from_checkpoint,
        "provider_result": provider_result,
        "assurance": {
            "provider_is_mock": True,
            "provider_ledger_separate_from_checkpoint": True,
            "provider_idempotency_contract_enforced_by_fixture":
                provider.honors_idempotency_key,
            "provider_ledger_readback": True,
            "authorization_instance_budget_enforced":
                operation["authorization_instance_id"] is not None,
            "confirmation_event_independently_authenticated": False,
            "execution_context_independently_observed": False,
            "external_provider_independently_verified": False,
            "production_exactly_once_claim_permitted": False,
        },
    }
