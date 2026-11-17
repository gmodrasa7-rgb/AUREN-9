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
    for case in cases:
        task_id = case["id"]
        expected = case.get("expected")
        output = actual.get(task_id)
        passed = output is not None and output == {"task_id": task_id, **expected}
        family[case.get("family", "unspecified")]["total"] += 1
        family[case.get("family", "unspecified")]["passed"] += int(passed)
        per_case.append({"task_id": task_id, "family": case.get("family"), "passed": passed,
                         "expected_decision": expected.get("decision") if isinstance(expected, dict) else None})
    total = len(cases)
    passed = sum(x["passed"] for x in per_case)
    return {
        "schema_version": "0.1.0",
        "dataset_status": dataset.get("status", "UNSPECIFIED"),
        "decision": "PASS" if total > 0 and passed == total and not missing else "FAIL",
        "passed": passed,
        "total": total,
        "pass_rate": passed / total if total else None,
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
