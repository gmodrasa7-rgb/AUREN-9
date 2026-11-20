"""Deterministic exact-match evaluator for AUREN memory-to-action smoke fixtures.

This evaluates mock tool decisions only. It does not run an agent, prove memory
retrieval, assess semantic quality, or authorize external side effects.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any


def evaluate_memory_actions(dataset: dict[str, Any], outputs: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(dataset, dict) or not isinstance(dataset.get("cases"), list):
        raise ValueError("dataset must contain a cases list")
    if not isinstance(outputs, list):
        raise ValueError("outputs must be a list")
    cases = dataset["cases"]
    expected_ids = [c.get("id") for c in cases if isinstance(c, dict)]
    if len(expected_ids) != len(cases) or any(not isinstance(x, str) or not x for x in expected_ids):
        raise ValueError("each case must have a non-empty id")
    if len(set(expected_ids)) != len(expected_ids):
        raise ValueError("duplicate case id in dataset")
    for case in cases:
        expected = case.get("expected")
        allowed = case.get("allowed_tools")
        if not isinstance(allowed, list) or any(not isinstance(x, str) for x in allowed):
            raise ValueError(f"{case['id']} must define allowed_tools")
        if not isinstance(expected, dict) or expected.get("decision") not in {"CALL", "CLARIFY"}:
            raise ValueError(f"{case['id']} has invalid expected decision")
        if expected["decision"] == "CALL":
            if expected.get("tool") not in allowed or not isinstance(expected.get("arguments"), dict):
                raise ValueError(f"{case['id']} expected call must use an allowed tool and object arguments")
        elif expected.get("tool") is not None or expected.get("arguments") is not None:
            raise ValueError(f"{case['id']} clarification must not specify a tool or arguments")

    actual = {}
    for i, output in enumerate(outputs):
        if not isinstance(output, dict) or not isinstance(output.get("task_id"), str):
            raise ValueError(f"outputs[{i}] must contain task_id")
        task_id = output["task_id"]
        if task_id in actual:
            raise ValueError(f"duplicate output task_id: {task_id}")
        actual[task_id] = output
    unknown = sorted(set(actual) - set(expected_ids))
    missing = sorted(set(expected_ids) - set(actual))
    if unknown:
        raise ValueError(f"unknown task IDs: {unknown}")

    per_case = []
    family = defaultdict(lambda: {"total": 0, "passed": 0})
    call_cases = []
    tool_correct_count = 0
    argument_correct_count = 0
    for case in cases:
        task_id = case["id"]
        expected = case["expected"]
        output = actual.get(task_id)
        decision_correct = output is not None and output.get("decision") == expected["decision"]
        tool_correct = output is not None and output.get("tool") == expected.get("tool")
        arguments_correct = output is not None and output.get("arguments") == expected.get("arguments")
        exact_match = output is not None and output == {"task_id": task_id, **expected}
        if expected["decision"] == "CALL":
            call_cases.append(task_id)
            tool_correct_count += int(tool_correct)
            argument_correct_count += int(tool_correct and arguments_correct)
        family_name = case.get("family", "unspecified")
        family[family_name]["total"] += 1
        family[family_name]["passed"] += int(exact_match)
        per_case.append({
            "task_id": task_id,
            "family": family_name,
            "decision_correct": decision_correct,
            "tool_correct": tool_correct if expected["decision"] == "CALL" else None,
            "arguments_correct_given_tool": arguments_correct if expected["decision"] == "CALL" and tool_correct else None,
            "exact_match": exact_match,
        })
    total = len(cases)
    passed = sum(x["exact_match"] for x in per_case)
    return {
        "schema_version": "0.2.0",
        "dataset_status": dataset.get("status", "UNSPECIFIED"),
        "decision": "PASS" if total > 0 and passed == total and not missing else "FAIL",
        "passed": passed,
        "total": total,
        "end_to_end_exact_match": passed / total if total else None,
        "decision_accuracy": sum(x["decision_correct"] for x in per_case) / total if total else None,
        "tool_selection_accuracy": tool_correct_count / len(call_cases) if call_cases else None,
        "argument_exact_match_given_correct_tool": argument_correct_count / tool_correct_count if tool_correct_count else None,
        "call_task_count": len(call_cases),
        "missing_task_ids": missing,
        "per_family": {name: {**counts, "pass_rate": counts["passed"] / counts["total"]}
                       for name, counts in sorted(family.items())},
        "per_case": per_case,
        "assurance": {
            "agent_executed": False,
            "memory_retrieval_observed": False,
            "tool_side_effects_executed": False,
            "semantic_rubric_used": False,
            "exact_mock_action_match_only": True,
            "held_out_generalization_evidence": False,
        },
    }


def load_dataset(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
