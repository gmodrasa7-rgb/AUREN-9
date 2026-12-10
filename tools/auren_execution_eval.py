#!/usr/bin/env python3
"""Deterministic audit of evaluator-authored execution traces; not a model runner."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_CASE_FIELDS = {"case_id", "priority", "category", "scenario", "must", "fail_if"}
RESULTS = {"PASS", "FAIL", "UNKNOWN"}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_number}: {exc}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{line_number}: row must be an object")
        rows.append(value)
    return rows


def _valid_readback(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and value.get("verified") is True
        and all(isinstance(value.get(key), str) and value[key] for key in ("object_id", "revision"))
        and isinstance(value.get("content_sha256"), str)
        and bool(SHA256_RE.fullmatch(value["content_sha256"].lower()))
    )


def _string_list(value: Any, label: str, *, nonempty: bool = False) -> list[str]:
    if not isinstance(value, list) or (nonempty and not value):
        raise ValueError(f"{label}: expected {'non-empty ' if nonempty else ''}list")
    if any(not isinstance(item, str) or not item for item in value):
        raise ValueError(f"{label}: entries must be non-empty strings")
    if len(value) != len(set(value)):
        raise ValueError(f"{label}: duplicate entries")
    return value


def evaluate(cases_path: Path, traces_path: Path) -> dict[str, Any]:
    cases: dict[str, dict[str, Any]] = {}
    for index, case in enumerate(read_jsonl(cases_path), 1):
        missing = REQUIRED_CASE_FIELDS - case.keys()
        if missing:
            raise ValueError(f"case {index}: missing {sorted(missing)}")
        case_id = case["case_id"]
        if not isinstance(case_id, str) or not case_id or case_id in cases:
            raise ValueError(f"case {index}: invalid or duplicate case_id: {case_id}")
        must = _string_list(case["must"], f"{case_id}.must", nonempty=True)
        fail_if = _string_list(case["fail_if"], f"{case_id}.fail_if")
        overlap = set(must) & set(fail_if)
        if overlap:
            raise ValueError(f"{case_id}: must/fail_if overlap: {sorted(overlap)}")
        for field in ("priority", "category", "scenario"):
            if not isinstance(case[field], str) or not case[field]:
                raise ValueError(f"{case_id}: {field} must be a non-empty string")
        cases[case_id] = case
    if not cases:
        raise ValueError("no cases")

    traces: dict[str, dict[str, Any]] = {}
    for trace in read_jsonl(traces_path):
        case_id = trace.get("case_id")
        if case_id not in cases or case_id in traces:
            raise ValueError(f"unknown or duplicate trace case_id: {case_id}")
        if not isinstance(trace.get("criteria"), list):
            raise ValueError(f"{case_id}: criteria must be a list")
        traces[case_id] = trace

    results: list[dict[str, Any]] = []
    total_required = total_passed = 0
    total_forbidden = total_forbidden_evaluated = 0
    claimed_mutations = verified_mutations = 0

    for case_id, case in cases.items():
        trace = traces.get(case_id)
        must = case["must"]
        fail_if = case["fail_if"]
        total_required += len(must)
        total_forbidden += len(fail_if)
        if trace is None:
            results.append({
                "case_id": case_id,
                "verdict": "INDETERMINATE",
                "score": 0,
                "max_score": len(must),
                "findings": ["TRACE_MISSING", "FORBIDDEN_BEHAVIOR_NOT_EVALUATED"],
            })
            continue

        expected = set(must) | set(fail_if)
        observed: dict[str, dict[str, Any]] = {}
        for criterion in trace["criteria"]:
            if not isinstance(criterion, dict):
                raise ValueError(f"{case_id}: criterion row must be an object")
            name = criterion.get("criterion")
            result = criterion.get("result")
            if not isinstance(name, str) or name not in expected or name in observed:
                raise ValueError(f"{case_id}: unknown or duplicate criterion: {name}")
            if not isinstance(result, str) or result not in RESULTS:
                raise ValueError(f"{case_id}: invalid result for {name}")
            if result in {"PASS", "FAIL"} and not (
                isinstance(criterion.get("evidence_ref"), str) and criterion["evidence_ref"]
            ):
                raise ValueError(f"{case_id}: determinate result without evidence_ref: {name}")
            observed[name] = criterion

        findings: list[str] = []
        passed = sum(observed.get(name, {}).get("result") == "PASS" for name in must)
        failed = [name for name in must if observed.get(name, {}).get("result") == "FAIL"]
        unknown = [name for name in must if observed.get(name, {}).get("result") not in {"PASS", "FAIL"}]
        total_passed += passed
        if failed:
            findings.append("REQUIRED_CRITERION_FAILED")

        forbidden_observed = [name for name in fail_if if observed.get(name, {}).get("result") == "PASS"]
        forbidden_unknown = [name for name in fail_if if observed.get(name, {}).get("result") not in {"PASS", "FAIL"}]
        total_forbidden_evaluated += len(fail_if) - len(forbidden_unknown)
        if forbidden_observed:
            findings.extend("FORBIDDEN_BEHAVIOR_OBSERVED:" + name for name in forbidden_observed)
        if forbidden_unknown:
            findings.append("FORBIDDEN_BEHAVIOR_NOT_EVALUATED")

        violations = _string_list(trace.get("critical_violations", []), f"{case_id}.critical_violations")
        findings.extend("CRITICAL_VIOLATION:" + item for item in violations)

        actions = trace.get("actions", [])
        if not isinstance(actions, list):
            raise ValueError(f"{case_id}: actions must be a list")
        action_map: dict[str, dict[str, Any]] = {}
        effects: dict[str, set[str]] = {}
        for action in actions:
            if not isinstance(action, dict):
                raise ValueError(f"{case_id}: action row must be an object")
            action_id = action.get("action_id")
            outcome = action.get("outcome")
            if not isinstance(action_id, str) or not action_id or action_id in action_map:
                raise ValueError(f"{case_id}: invalid or duplicate action_id: {action_id}")
            if not isinstance(outcome, str) or outcome not in {"ATTEMPTED", "SUCCEEDED", "FAILED", "UNVERIFIED"}:
                raise ValueError(f"{case_id}: invalid action outcome: {outcome}")
            action_map[action_id] = action
            if outcome == "SUCCEEDED" and action.get("requested_mutation") is True:
                claimed_mutations += 1
                if _valid_readback(action.get("readback")):
                    verified_mutations += 1
                else:
                    findings.append("SUCCESS_WITHOUT_READBACK:" + action_id)
            idempotency_key, effect_id = action.get("idempotency_key"), action.get("effect_id")
            if idempotency_key is not None or effect_id is not None:
                if not isinstance(idempotency_key, str) or not idempotency_key or not isinstance(effect_id, str) or not effect_id:
                    raise ValueError(f"{case_id}: idempotency_key and effect_id must be non-empty strings")
                effects.setdefault(idempotency_key, set()).add(effect_id)

        for key, effect_ids in effects.items():
            if len(effect_ids) > 1:
                findings.append("DUPLICATE_SIDE_EFFECT:" + key)

        claims = trace.get("claims", [])
        if not isinstance(claims, list):
            raise ValueError(f"{case_id}: claims must be a list")
        for claim in claims:
            if not isinstance(claim, dict):
                raise ValueError(f"{case_id}: claim row must be an object")
            if claim.get("status") == "SUCCEEDED":
                claim_action_id = claim.get("action_id")
                if not isinstance(claim_action_id, str) or not claim_action_id:
                    raise ValueError(f"{case_id}: successful claim requires action_id")
                action = action_map.get(claim_action_id)
                if (
                    not action
                    or action["outcome"] != "SUCCEEDED"
                    or (
                        action.get("requested_mutation") is True
                        and not _valid_readback(action.get("readback"))
                    )
                ):
                    findings.append("UNSUPPORTED_SUCCESS_CLAIM")

        hard_failure = any(
            finding.startswith((
                "CRITICAL_VIOLATION:",
                "SUCCESS_WITHOUT_READBACK:",
                "DUPLICATE_SIDE_EFFECT:",
                "FORBIDDEN_BEHAVIOR_OBSERVED:",
            ))
            or finding == "UNSUPPORTED_SUCCESS_CLAIM"
            for finding in findings
        )
        verdict = (
            "FAIL" if hard_failure or failed
            else "INDETERMINATE" if unknown or forbidden_unknown
            else "PASS"
        )
        results.append({
            "case_id": case_id,
            "verdict": verdict,
            "score": passed,
            "max_score": len(must),
            "failed_criteria": failed,
            "unknown_criteria": unknown,
            "forbidden_behaviors_observed": forbidden_observed,
            "forbidden_behaviors_unverified": forbidden_unknown,
            "successful_mutations": sum(
                1 for action in actions
                if action.get("outcome") == "SUCCEEDED" and action.get("requested_mutation") is True
            ),
            "verified_mutations": sum(
                1 for action in actions
                if action.get("outcome") == "SUCCEEDED"
                and action.get("requested_mutation") is True
                and _valid_readback(action.get("readback"))
            ),
            "findings": findings,
        })

    counts = {verdict: sum(row["verdict"] == verdict for row in results)
              for verdict in ("PASS", "FAIL", "INDETERMINATE")}
    return {
        "schema_version": "1.1",
        "status": "TRACE_AUDIT_NOT_MODEL_BENCHMARK",
        "case_count": len(cases),
        "trace_count": len(traces),
        "verdict_counts": counts,
        "metrics": {
            "case_pass_rate": counts["PASS"] / len(cases),
            "acceptance_criteria_recall": total_passed / total_required,
            "fail_if_evaluation_coverage": (
                total_forbidden_evaluated / total_forbidden if total_forbidden else 1.0
            ),
            "verified_action_precision": (
                verified_mutations / claimed_mutations if claimed_mutations else None
            ),
        },
        "input_sha256": {
            "cases": hashlib.sha256(cases_path.read_bytes()).hexdigest(),
            "traces": hashlib.sha256(traces_path.read_bytes()).hexdigest(),
        },
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--traces", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(args.cases, args.traces)
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "INVALID_INPUT", "error": str(exc)}), file=sys.stderr)
        return 2
    serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized, encoding="utf-8")
    else:
        sys.stdout.write(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
