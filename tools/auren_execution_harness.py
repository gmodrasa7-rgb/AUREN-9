"""Isolated, stateful execution harness for AUREN memory-to-action experiments.

Only deterministic in-memory mock tools are available. Tool success messages are
not accepted as proof: expected postconditions are checked against sandbox state.
The agent adapter is a callable; this module does not invoke any model or API.
"""
from __future__ import annotations
import hashlib, json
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
