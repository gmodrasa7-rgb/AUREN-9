#!/usr/bin/env python3
"""Conservative, evidence-gated capability-retention evaluation for AUREN.

This module evaluates supplied benchmark records. It does not run agents, verify
the truth of submitted measurements, or promote a candidate automatically.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

VERSION = "1.0.0"
VALID_STATUS = {"PASS", "FAIL", "SKIPPED", "UNVERIFIED"}
REQUIRED_CONTEXT = {"baseline_environment_snapshot", "candidate_environment_snapshot", "baseline_taskset_version", "candidate_taskset_version", "baseline_budget_id", "candidate_budget_id"}


def _finite_nonnegative(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a finite non-negative number")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be a finite non-negative number")
    return number


def _validate_results(rows: Any, label: str) -> dict[str, dict[str, Any]]:
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{label} must be a non-empty list")
    result: dict[str, dict[str, Any]] = {}
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"{label}[{index}] must be an object")
        task_id = row.get("task_id")
        family = row.get("family")
        split = row.get("split")
        status = row.get("status")
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError(f"{label}[{index}].task_id must be non-empty")
        if task_id in result:
            raise ValueError(f"{label} contains duplicate task_id: {task_id}")
        if not isinstance(family, str) or not family.strip():
            raise ValueError(f"{label}[{index}].family must be non-empty")
        if split not in {"EXISTING", "HELD_OUT"}:
            raise ValueError(f"{label}[{index}].split must be EXISTING or HELD_OUT")
        if status not in VALID_STATUS:
            raise ValueError(f"{label}[{index}].status is invalid")
        item = dict(row)
        item["latency_ms"] = _finite_nonnegative(row.get("latency_ms"), f"{label}[{index}].latency_ms")
        item["cost_usd"] = _finite_nonnegative(row.get("cost_usd"), f"{label}[{index}].cost_usd")
        result[task_id] = item
    return result


def _mean(rows: list[dict[str, Any]], key: str) -> float | None:
    values = [row[key] for row in rows]
    return sum(values) / len(values) if values else None


def evaluate_capability_change(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate retention and held-out transfer; return a review gate, never auto-promote."""
    if not isinstance(payload, dict):
        raise ValueError("input must be a JSON object")
    baseline = _validate_results(payload.get("baseline_results"), "baseline_results")
    candidate = _validate_results(payload.get("candidate_results"), "candidate_results")
    metadata = payload.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError("metadata must be an object")

    missing_context = sorted(key for key in REQUIRED_CONTEXT if not metadata.get(key))
    baseline_existing = {k: v for k, v in baseline.items() if v["split"] == "EXISTING"}
    candidate_existing = {k: v for k, v in candidate.items() if v["split"] == "EXISTING"}
    candidate_heldout = {k: v for k, v in candidate.items() if v["split"] == "HELD_OUT"}
    baseline_heldout = {k: v for k, v in baseline.items() if v["split"] == "HELD_OUT"}

    if baseline_heldout:
        raise ValueError("baseline_results must contain EXISTING tasks only")
    if set(baseline_existing) != set(candidate_existing):
        missing = sorted(set(baseline_existing) - set(candidate_existing))
        extra = sorted(set(candidate_existing) - set(baseline_existing))
        raise ValueError(f"existing task sets must match; missing={missing}, extra={extra}")
    for task_id in baseline_existing:
        if baseline_existing[task_id]["family"] != candidate_existing[task_id]["family"]:
            raise ValueError(f"task family mismatch for {task_id}")

    existing_pairs = [(baseline_existing[k], candidate_existing[k]) for k in sorted(baseline_existing)]
    unobserved = [
        pair[0]["task_id"] for pair in existing_pairs
        if pair[0]["status"] not in {"PASS", "FAIL"} or pair[1]["status"] not in {"PASS", "FAIL"}
    ]
    regression_ids = [
        old["task_id"] for old, new in existing_pairs
        if old["status"] == "PASS" and new["status"] == "FAIL"
    ]
    baseline_pass_count = sum(old["status"] == "PASS" for old, _ in existing_pairs)
    candidate_pass_count = sum(new["status"] == "PASS" for _, new in existing_pairs)
    retention = (
        (baseline_pass_count - len(regression_ids)) / baseline_pass_count
        if baseline_pass_count else None
    )
    family_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"baseline_pass": 0, "candidate_pass": 0, "regressions": 0})
    for old, new in existing_pairs:
        stats = family_stats[old["family"]]
        stats["baseline_pass"] += old["status"] == "PASS"
        stats["candidate_pass"] += new["status"] == "PASS"
        stats["regressions"] += old["status"] == "PASS" and new["status"] == "FAIL"

    heldout_observed = [r for r in candidate_heldout.values() if r["status"] in {"PASS", "FAIL"}]
    heldout_unobserved = [r["task_id"] for r in candidate_heldout.values() if r["status"] not in {"PASS", "FAIL"}]
    heldout_pass = sum(r["status"] == "PASS" for r in heldout_observed)
    heldout_fail = sum(r["status"] == "FAIL" for r in heldout_observed)
    heldout_rate = heldout_pass / len(heldout_observed) if heldout_observed else None

    baseline_cost = _mean([old for old, new in existing_pairs if old["status"] in {"PASS", "FAIL"} and new["status"] in {"PASS", "FAIL"}], "cost_usd")
    candidate_cost = _mean([new for old, new in existing_pairs if old["status"] in {"PASS", "FAIL"} and new["status"] in {"PASS", "FAIL"}], "cost_usd")
    baseline_latency = _mean([old for old, new in existing_pairs if old["status"] in {"PASS", "FAIL"} and new["status"] in {"PASS", "FAIL"}], "latency_ms")
    candidate_latency = _mean([new for old, new in existing_pairs if old["status"] in {"PASS", "FAIL"} and new["status"] in {"PASS", "FAIL"}], "latency_ms")

    def pct_delta(new: float | None, old: float | None) -> float | None:
        if new is None or old is None or old == 0:
            return 0.0 if new == old else None
        return ((new - old) / old) * 100.0

    cost_delta = pct_delta(candidate_cost, baseline_cost)
    latency_delta = pct_delta(candidate_latency, baseline_latency)

    generator_id = metadata.get("generator_id")
    evaluator_id = metadata.get("evaluator_id")
    evaluator_independent = metadata.get("evaluator_independent") is True
    identity_separated = (
        isinstance(generator_id, str) and bool(generator_id.strip())
        and isinstance(evaluator_id, str) and bool(evaluator_id.strip())
        and generator_id != evaluator_id
    )
    matched_context = (\n        all(metadata.get(key) for key in REQUIRED_CONTEXT)\n        and metadata.get("baseline_environment_snapshot") == metadata.get("candidate_environment_snapshot")\n        and metadata.get("baseline_taskset_version") == metadata.get("candidate_taskset_version")\n        and metadata.get("baseline_budget_id") == metadata.get("candidate_budget_id")\n        and metadata.get("matched_context_attested") is True\n    )
    max_cost_increase = metadata.get("max_cost_increase_pct")
    max_latency_increase = metadata.get("max_latency_increase_pct")
    transfer_threshold = metadata.get("minimum_heldout_pass_rate")

    def threshold(name: str, value: Any) -> float | None:
        if value is None:
            return None
        number = _finite_nonnegative(value, name)
        if name == "minimum_heldout_pass_rate" and number > 1:
            raise ValueError(f"{name} must be between 0 and 1")
        return number

    max_cost_increase = threshold("max_cost_increase_pct", max_cost_increase)
    max_latency_increase = threshold("max_latency_increase_pct", max_latency_increase)
    transfer_threshold = threshold("minimum_heldout_pass_rate", transfer_threshold)

    gates = {
        "context_complete": not missing_context,
        "matched_context_exact_match": matched_context,
        "existing_task_set_matched": set(baseline_existing) == set(candidate_existing) and bool(existing_pairs),
        "existing_results_observed": not unobserved and baseline_pass_count > 0,
        "no_existing_capability_regressions": not regression_ids,
        "heldout_transfer_observed": bool(heldout_observed) and not heldout_unobserved,
        "heldout_transfer_threshold_met": (
            heldout_rate is not None and transfer_threshold is not None
            and heldout_rate >= transfer_threshold
        ),
        "cost_within_threshold": (
            cost_delta is not None and max_cost_increase is not None
            and cost_delta <= max_cost_increase
        ),
        "latency_within_threshold": (
            latency_delta is not None and max_latency_increase is not None
            and latency_delta <= max_latency_increase
        ),
        "independent_evaluator_attested": evaluator_independent and identity_separated,
    }
    failed_gates = [key for key, value in gates.items() if not value]
    decision = "ELIGIBLE_FOR_INDEPENDENT_REVIEW" if not failed_gates else "HOLD"
    return {
        "schema_version": VERSION,
        "decision": decision,
        "automatic_promotion": False,
        "promotion_eligible": False,
        "gates": gates,
        "failed_gates": failed_gates,
        "capability_retention": {
            "baseline_existing_tasks": len(baseline_existing),
            "baseline_pass_count": baseline_pass_count,
            "candidate_pass_count": candidate_pass_count,
            "regression_count": len(regression_ids),
            "regression_task_ids": regression_ids,
            "retention_rate_on_baseline_passes": retention,
            "by_family": dict(family_stats),
            "unobserved_task_ids": unobserved,
        },
        "heldout_transfer": {
            "observed_count": len(heldout_observed),
            "pass_count": heldout_pass,
            "fail_count": heldout_fail,
            "unobserved_task_ids": heldout_unobserved,
            "pass_rate": heldout_rate,
            "required_pass_rate": transfer_threshold,
        },
        "efficiency": {
            "baseline_mean_cost_usd": baseline_cost,
            "candidate_mean_cost_usd": candidate_cost,
            "cost_delta_pct": cost_delta,
            "max_cost_increase_pct": max_cost_increase,
            "baseline_mean_latency_ms": baseline_latency,
            "candidate_mean_latency_ms": candidate_latency,
            "latency_delta_pct": latency_delta,
            "max_latency_increase_pct": max_latency_increase,
        },
        "assurance": {
            "generator_id": generator_id,
            "evaluator_id": evaluator_id,
            "evaluator_independent_attested": evaluator_independent,
            "identity_separated": identity_separated,
            "matched_context_attested": matched_context,
            "external_measurement_verification": "NOT_PERFORMED",
        },
        "missing_context": missing_context,
        "interpretation_boundary": (
            "This evaluates submitted benchmark records only. Environment matching, "
            "evaluator independence, and measurements are attestations, not independently "
            "verified facts. ELIGIBLE_FOR_INDEPENDENT_REVIEW is not approval or promotion."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="JSON input file")
    parser.add_argument("--output", help="Optional JSON output file; defaults to stdout")
    args = parser.parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    result = evaluate_capability_change(payload)
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
