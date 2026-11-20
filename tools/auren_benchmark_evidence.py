"""Validate repeated benchmark runs and summarize uncertainty.

This module validates submitted evidence envelopes; it does not authenticate
external artifacts, execute models, or establish causal capability gains.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import random
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

HEX64 = re.compile(r"^[0-9a-f]{64}$")
VALID = {"PASS", "FAIL"}
REQUIRED = (
    "run_id", "task_id", "task_family", "model_id", "evaluator_id",
    "benchmark_id", "benchmark_version", "taskset_version",
    "prompt_sha256", "output_sha256", "environment_sha256",
    "artifact_sha256", "artifact_uri", "contamination_review_status",
    "contamination_review_ref", "evaluator_blinded", "blind_protocol_ref",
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
        for key in ("run_id", "task_id", "task_family", "model_id", "evaluator_id", "benchmark_id", "benchmark_version", "taskset_version", "artifact_uri", "contamination_review_ref", "blind_protocol_ref"):
            if not isinstance(row[key], str) or not row[key].strip():
                raise ValueError(f"{label}[{i}].{key} must be non-empty")
        if row["run_id"] in seen:
            raise ValueError(f"{label} duplicate run_id: {row['run_id']}")
        seen.add(row["run_id"])
        for key in ("prompt_sha256", "output_sha256", "environment_sha256", "artifact_sha256"):
            if not isinstance(row[key], str) or not HEX64.fullmatch(row[key]):
                raise ValueError(f"{label}[{i}].{key} must be a lowercase SHA-256 hex digest")
        if isinstance(row["seed"], bool) or not isinstance(row["seed"], int):
            raise ValueError(f"{label}[{i}].seed must be an integer")
        if not isinstance(row["status"], str) or row["status"] not in VALID:
            raise ValueError(f"{label}[{i}].status must be PASS or FAIL")
        if row["contamination_review_status"] != "REVIEWED":
            raise ValueError(f"{label}[{i}] contamination review must be REVIEWED")
        if row["evaluator_blinded"] is not True:
            raise ValueError(f"{label}[{i}] evaluator_blinded must be true")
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
    for task_id, task_rows in groups.items():
        if len({r["task_family"] for r in task_rows}) != 1:
            raise ValueError(f"{label} task {task_id} has inconsistent task_family")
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
            "task_family": rows[0]["task_family"],
            "n": len(rows),
            "pass_count": successes,
            "fail_count": len(rows) - successes,
            "pass_rate": successes / len(rows),
            "pass_rate_wilson_95_ci_naive_run_level": _wilson(successes, len(rows)),
            "mean_latency_ms": sum(latencies) / len(latencies),
            "p95_latency_ms_nearest_rank": p95,
            "mean_cost_usd": sum(r["cost_usd"] for r in rows) / len(rows),
            "distinct_model_ids": sorted(models),
            "distinct_evaluator_ids": sorted(evaluators),
            "distinct_environment_hashes": sorted(envs),
            "distinct_taskset_versions": sorted(tasksets),
            "distinct_benchmark_ids": sorted({r["benchmark_id"] for r in rows}),
            "distinct_benchmark_versions": sorted({r["benchmark_version"] for r in rows}),
            "unique_seeds": len(set(seeds)),
            "repeat_gate_passed": len(rows) >= minimum_repeats and len(set(seeds)) == len(seeds),
            "context_gate_passed": all(len(x) == 1 for x in (models, evaluators, envs, tasksets, {r["benchmark_id"] for r in rows}, {r["benchmark_version"] for r in rows})),
        }
    return result



def _cluster_bootstrap(baseline, candidate, resamples, seed):
    task_deltas = []
    for task_id in sorted(baseline):
        b = {r["seed"]: 1.0 if r["status"] == "PASS" else 0.0 for r in baseline[task_id]}
        c = {r["seed"]: 1.0 if r["status"] == "PASS" else 0.0 for r in candidate[task_id]}
        paired = [c[s] - b[s] for s in sorted(b)]
        task_deltas.append(sum(paired) / len(paired))
    observed = sum(task_deltas) / len(task_deltas)
    rng = random.Random(seed)
    n = len(task_deltas)
    samples = sorted(sum(task_deltas[rng.randrange(n)] for _ in range(n)) / n for _ in range(resamples))
    return {
        "estimand": "unweighted mean across task clusters of candidate minus baseline pass-rate",
        "observed_delta": observed,
        "percentile_95_ci": [samples[math.floor(0.025 * resamples)], samples[min(resamples - 1, math.ceil(0.975 * resamples) - 1)]],
        "task_clusters": n,
        "bootstrap_resamples": resamples,
        "bootstrap_seed": seed,
        "method": "paired task-cluster bootstrap; all repeats for a sampled task remain in the same cluster",
        "limitations": "Percentile bootstrap can be unstable with few task clusters; task sampling must represent the target task population.",
    }


def evaluate_repeated_benchmark(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("input must be an object")
    minimum = payload.get("minimum_repeats")
    minimum_tasks = payload.get("minimum_tasks")
    minimum_families = payload.get("minimum_families")
    resamples = payload.get("bootstrap_resamples")
    bootstrap_seed = payload.get("bootstrap_seed")
    if isinstance(minimum, bool) or not isinstance(minimum, int) or minimum < 2:
        raise ValueError("minimum_repeats must be an integer >= 2")
    if isinstance(minimum_tasks, bool) or not isinstance(minimum_tasks, int) or minimum_tasks < 2:
        raise ValueError("minimum_tasks must be an integer >= 2")
    if isinstance(minimum_families, bool) or not isinstance(minimum_families, int) or minimum_families < 2:
        raise ValueError("minimum_families must be an integer >= 2")
    if isinstance(resamples, bool) or not isinstance(resamples, int) or resamples < 1000:
        raise ValueError("bootstrap_resamples must be an integer >= 1000")
    if isinstance(bootstrap_seed, bool) or not isinstance(bootstrap_seed, int):
        raise ValueError("bootstrap_seed must be an integer")
    baseline = _validate_runs(payload.get("baseline_runs"), "baseline_runs")
    candidate = _validate_runs(payload.get("candidate_runs"), "candidate_runs")
    baseline_ids = {r["run_id"] for rows in baseline.values() for r in rows}
    candidate_ids = {r["run_id"] for rows in candidate.values() for r in rows}
    overlap = baseline_ids & candidate_ids
    if overlap:
        raise ValueError(f"run_id reused across baseline and candidate: {sorted(overlap)}")
    base = _summarize(baseline, minimum)
    cand = _summarize(candidate, minimum)
    same_tasks = set(base) == set(cand)
    paired_seed_coverage = same_tasks and all(
        {r["seed"] for r in baseline[k]} == {r["seed"] for r in candidate[k]} for k in base
    )
    task_count = len(base) if same_tasks else 0
    family_count = len({r["task_family"] for r in base.values()}) if same_tasks else 0
    global_context_valid = True
    for cohort in (baseline, candidate):
        flat = [r for rows in cohort.values() for r in rows]
        for key in ("model_id", "evaluator_id", "environment_sha256", "taskset_version", "benchmark_id", "benchmark_version"):
            if len({r[key] for r in flat}) != 1:
                global_context_valid = False
    cross_context = same_tasks and all(
        {r["environment_sha256"] for r in baseline[k]} == {r["environment_sha256"] for r in candidate[k]}
        and {r["taskset_version"] for r in baseline[k]} == {r["taskset_version"] for r in candidate[k]}
        and {r["benchmark_id"] for r in baseline[k]} == {r["benchmark_id"] for r in candidate[k]}
        and {r["benchmark_version"] for r in baseline[k]} == {r["benchmark_version"] for r in candidate[k]}
        and {r["evaluator_id"] for r in baseline[k]} == {r["evaluator_id"] for r in candidate[k]}
        and {r["task_family"] for r in baseline[k]} == {r["task_family"] for r in candidate[k]}
        for k in base
    )
    repeats_valid = all(
        r["repeat_gate_passed"] and r["context_gate_passed"]
        for summary in (base, cand) for r in summary.values()
    )
    task_gate = task_count >= minimum_tasks
    family_gate = family_count >= minimum_families
    all_gates = same_tasks and paired_seed_coverage and global_context_valid and cross_context and task_gate and family_gate and repeats_valid
    bootstrap = _cluster_bootstrap(baseline, candidate, resamples, bootstrap_seed) if same_tasks and paired_seed_coverage else None
    return {
        "schema_version": "2.0.0",
        "decision": "ELIGIBLE_FOR_INDEPENDENT_REVIEW" if all_gates else "HOLD",
        "automatic_promotion": False,
        "promotion_eligible": False,
        "gates": {
            "task_coverage_matches": same_tasks,
            "paired_seed_coverage_matches": paired_seed_coverage,
            "global_context_consistent_within_each_cohort": global_context_valid,
            "cross_cohort_context_matches": cross_context,
            "minimum_task_clusters_met": task_gate,
            "minimum_task_families_met": family_gate,
            "minimum_repeats_and_task_context_valid": repeats_valid,
            "contamination_review_attested": True,
            "blinded_evaluation_attested": True,
        },
        "minimum_repeats": minimum,
        "minimum_tasks": minimum_tasks,
        "minimum_families": minimum_families,
        "task_family_count": family_count,
        "baseline": base,
        "candidate": cand,
        "paired_task_cluster_analysis": bootstrap,
        "assurance": {
            "artifact_hash_syntax_validated": True,
            "artifact_bytes_read_back": False,
            "model_identity_independently_verified": False,
            "evaluator_independently_verified": False,
            "environment_independently_verified": False,
            "contamination_review_independently_verified": False,
            "blinding_protocol_independently_verified": False,
            "per_task_wilson_interval": "Naive run-level descriptive interval only; not valid as a task-population interval when repeats within a task are dependent.",
            "primary_uncertainty": "Paired task-cluster bootstrap; reliability depends on enough representative task clusters.",
        },
        "interpretation_boundary": (
            "Submitted metadata, digest syntax, contamination-review references, and blinding "
            "attestations were validated structurally only. Artifact bytes, provenance, model/"
            "evaluator identity, environment, contamination review, and blinding were not "
            "independently verified. Eligibility means only structurally ready for independent "
            "review, not capability improvement."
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
