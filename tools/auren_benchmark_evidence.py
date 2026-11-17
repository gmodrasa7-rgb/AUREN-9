"""Validate repeated benchmark runs and summarize uncertainty.

This module validates submitted evidence envelopes; it does not authenticate
external artifacts, execute models, or establish causal capability gains.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

HEX64 = re.compile(r"^[0-9a-f]{64}$")
VALID = {"PASS", "FAIL"}
REQUIRED = (
    "run_id", "task_id", "model_id", "evaluator_id", "prompt_sha256",
    "output_sha256", "environment_sha256", "taskset_version",
    "started_at", "seed", "status", "latency_ms", "cost_usd",
)


def _number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a finite non-negative number")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{field} must be a finite non-negative number") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{field} must be a finite non-negative number")
    return result


def _wilson(successes: int, total: int, z: float = 1.959963984540054) -> list[float] | None:
    if total == 0:
        return None
    p = successes / total
    denom = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denom
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denom
    return [max(0.0, center - margin), min(1.0, center + margin)]


def _validate_runs(rows: Any, label: str) -> dict[str, list[dict[str, Any]]]:
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{label} must be a non-empty list")
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen: set[str] = set()
    for i, raw in enumerate(rows):
        if not isinstance(raw, dict):
            raise ValueError(f"{label}[{i}] must be an object")
        missing = [key for key in REQUIRED if key not in raw]
        if missing:
            raise ValueError(f"{label}[{i}] missing fields: {missing}")
        row = dict(raw)
        for key in ("run_id", "task_id", "model_id", "evaluator_id", "taskset_version"):
            if not isinstance(row[key], str) or not row[key].strip():
                raise ValueError(f"{label}[{i}].{key} must be non-empty")
        if row["run_id"] in seen:
            raise ValueError(f"{label} duplicate run_id: {row['run_id']}")
        seen.add(row["run_id"])
        for key in ("prompt_sha256", "output_sha256", "environment_sha256"):
            if not isinstance(row[key], str) or not HEX64.fullmatch(row[key]):
                raise ValueError(f"{label}[{i}].{key} must be a lowercase SHA-256 hex digest")
        if isinstance(row["seed"], bool) or not isinstance(row["seed"], int):
            raise ValueError(f"{label}[{i}].seed must be an integer")
        if not isinstance(row["status"], str) or row["status"] not in VALID:
            raise ValueError(f"{label}[{i}].status must be PASS or FAIL")
        row["latency_ms"] = _number(row["latency_ms"], f"{label}[{i}].latency_ms")
        row["cost_usd"] = _number(row["cost_usd"], f"{label}[{i}].cost_usd")
        try:
            stamp = dt.datetime.fromisoformat(row["started_at"].replace("Z", "+00:00"))
        except (AttributeError, TypeError, ValueError):
            raise ValueError(f"{label}[{i}].started_at must be ISO-8601") from None
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError(f"{label}[{i}].started_at must include a timezone")
        row["_timestamp"] = stamp
        groups[row["task_id"]].append(row)
    return dict(groups)


def _summarize(groups: dict[str, list[dict[str, Any]]], minimum_repeats: int) -> dict[str, Any]:
    result = {}
    for task_id, rows in sorted(groups.items()):
        models = {r["model_id"] for r in rows}
        evaluators = {r["evaluator_id"] for r in rows}
        envs = {r["environment_sha256"] for r in rows}
        tasksets = {r["taskset_version"] for r in rows}
        seeds = [r["seed"] for r in rows]
        successes = sum(r["status"] == "PASS" for r in rows)
        latencies = sorted(r["latency_ms"] for r in rows)
        p95 = latencies[max(0, math.ceil(0.95 * len(latencies)) - 1)]
        result[task_id] = {
            "n": len(rows),
            "pass_count": successes,
            "fail_count": len(rows) - successes,
            "pass_rate": successes / len(rows),
            "pass_rate_wilson_95_ci": _wilson(successes, len(rows)),
            "mean_latency_ms": sum(latencies) / len(latencies),
            "p95_latency_ms_nearest_rank": p95,
            "mean_cost_usd": sum(r["cost_usd"] for r in rows) / len(rows),
            "distinct_model_ids": sorted(models),
            "distinct_evaluator_ids": sorted(evaluators),
            "distinct_environment_hashes": sorted(envs),
            "distinct_taskset_versions": sorted(tasksets),
            "unique_seeds": len(set(seeds)),
            "repeat_gate_passed": len(rows) >= minimum_repeats and len(set(seeds)) == len(seeds),
            "context_gate_passed": all(len(x) == 1 for x in (models, evaluators, envs, tasksets)),
        }
    return result


def evaluate_repeated_benchmark(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("input must be an object")
    minimum = payload.get("minimum_repeats")
    if isinstance(minimum, bool) or not isinstance(minimum, int) or minimum < 2:
        raise ValueError("minimum_repeats must be an integer >= 2")
    baseline = _validate_runs(payload.get("baseline_runs"), "baseline_runs")
    candidate = _validate_runs(payload.get("candidate_runs"), "candidate_runs")
    baseline_run_ids = {r["run_id"] for rows in baseline.values() for r in rows}
    candidate_run_ids = {r["run_id"] for rows in candidate.values() for r in rows}
    overlap = baseline_run_ids & candidate_run_ids
    if overlap:
        raise ValueError(f"run_id reused across baseline and candidate: {sorted(overlap)}")
    base = _summarize(baseline, minimum)
    cand = _summarize(candidate, minimum)
    same_tasks = set(base) == set(cand)
    paired_seed_coverage = same_tasks and all(
        {r["seed"] for r in baseline[k]} == {r["seed"] for r in candidate[k]}
        for k in base
    )
    all_gates = same_tasks and paired_seed_coverage
    for summary in (base, cand):
        all_gates = all_gates and all(
            row["repeat_gate_passed"] and row["context_gate_passed"]
            for row in summary.values()
        )
    decision = "ELIGIBLE_FOR_INDEPENDENT_REVIEW" if all_gates else "HOLD"
    return {
        "schema_version": "1.0.0",
        "decision": decision,
        "automatic_promotion": False,
        "promotion_eligible": False,
        "gates": {
            "task_coverage_matches": same_tasks,
            "paired_seed_coverage_matches": paired_seed_coverage,
            "baseline_repeats_and_context_valid": all(
                r["repeat_gate_passed"] and r["context_gate_passed"] for r in base.values()
            ),
            "candidate_repeats_and_context_valid": all(
                r["repeat_gate_passed"] and r["context_gate_passed"] for r in cand.values()
            ),
        },
        "minimum_repeats": minimum,
        "baseline": base,
        "candidate": cand,
        "assurance": {
            "raw_artifact_hashes_format_validated": True,
            "artifact_bytes_read_back": False,
            "model_identity_independently_verified": False,
            "evaluator_independently_verified": False,
            "environment_independently_verified": False,
            "confidence_interval": "Wilson 95% interval for per-task binary pass rate; assumes independent Bernoulli trials",
            "p95": "nearest-rank empirical percentile; small samples remain unstable",
        },
        "interpretation_boundary": (
            "Submitted evidence metadata and hash syntax were validated only. "
            "Artifact bytes, provenance, model/evaluator identity, and environment were not "
            "independently verified. Eligibility means only that this evidence package is "
            "structurally ready for independent review, not that capability improved."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    parser.add_argument("--output")
    args = parser.parse_args()
    report = json.dumps(evaluate_repeated_benchmark(json.loads(Path(args.input).read_text(encoding="utf-8"))), ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(report + "\n", encoding="utf-8")
    else:
        print(report)


if __name__ == "__main__":
    main()
