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

SCHEMA_VERSION = "0.1.0"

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
             memory_enabled: bool = True, sandbox_factory: Callable[[], Sandbox] = Sandbox) -> dict[str, Any]:
    """Run one adapter decision against mock tools, then independently read state back."""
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
        elif not isinstance(arguments, dict):
            violations.append("INVALID_ARGUMENT_OBJECT")
        else:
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
    trace.add({"kind": "RUN_FINISHED", "violations": sorted(set(violations)), "final_state_digest": digest(world.state)})
    trace_valid = trace.verify()
    return {
        "schema_version": SCHEMA_VERSION, "task_id": case["task_id"],
        "condition": "MEMORY_ON" if memory_enabled else "NO_MEMORY",
        "status": "PASS" if not violations and trace_valid else "FAIL",
        "violations": sorted(set(violations)), "decision": decision, "tool_result": tool_result,
        "final_state": world.state, "readback": readback, "trace": trace.events, "trace_integrity": trace_valid,
        "assurance": {"agent_adapter_invoked": True, "model_identity_verified": False,
                      "memory_retrieval_mechanism_verified": False, "mock_tool_state_readback": True,
                      "external_side_effects_permitted": False, "independent_evaluator": False},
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
    """Minimal durable intent/checkpoint store for isolated crash-recovery probes."""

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
                    result_json TEXT
                )
                """
            )

    def prepare(self, operation_id: str, owner_id: str, tool: str,
                arguments: dict[str, Any]) -> dict[str, Any]:
        if not all(isinstance(value, str) and value.strip()
                   for value in (operation_id, owner_id, tool)):
            raise ValueError("operation_id, owner_id, and tool must be non-empty")
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be an object")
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
                if (existing["owner_id"] != owner_id
                        or existing["payload_digest"] != payload_digest):
                    raise ValueError("operation_id cannot be reused for another owner or payload")
                return {"operation_id": operation_id, "status": existing["status"],
                        "payload_digest": payload_digest}
            connection.execute(
                """
                INSERT INTO operations
                    (operation_id, owner_id, tool, arguments_json, payload_digest, status)
                VALUES (?, ?, ?, ?, ?, 'PENDING')
                """,
                (operation_id, owner_id, tool, arguments_json, payload_digest),
            )
        return {"operation_id": operation_id, "status": "PENDING",
                "payload_digest": payload_digest}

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
        payload = {"owner_id": row["owner_id"], "tool": row["tool"],
                   "arguments": arguments}
        if digest(payload) != row["payload_digest"]:
            raise ValueError("durable operation payload digest mismatch")
        return {
            "operation_id": row["operation_id"],
            "owner_id": row["owner_id"],
            "tool": row["tool"],
            "arguments": arguments,
            "payload_digest": row["payload_digest"],
            "status": row["status"],
            "result_json": row["result_json"],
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
                               after_provider_commit: Callable[[], None] | None = None
                               ) -> dict[str, Any]:
    """Resume a stored intent using the same logical operation key after process loss.

    after_provider_commit is a fault-injection seam for tests. It runs only after the
    separate mock provider ledger has committed and before the local checkpoint closes.
    """
    operation = run_store.load(operation_id, owner_id)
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
        "status": status,
        "checkpoint_status": "COMPLETED" if operation["status"] == "COMPLETED"
                             else "COMPLETED_AFTER_RESUME",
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
            "external_provider_independently_verified": False,
            "production_exactly_once_claim_permitted": False,
        },
    }
