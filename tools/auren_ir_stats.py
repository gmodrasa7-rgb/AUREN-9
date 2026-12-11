#!/usr/bin/env python3
"""Paired, group-aware bootstrap and randomization tests for retrieval runs.

The input files are evaluator JSON outputs from the same frozen database and
qrels. Each case must carry an explicit split_group_id. Resampling is performed
over groups, not individual queries, to avoid treating paraphrases or questions
from one source conversation as independent observations.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
from pathlib import Path
from typing import Mapping


def _quantile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def paired_group_bootstrap(
    baseline: Mapping[str, float],
    candidate: Mapping[str, float],
    group_by_case: Mapping[str, str],
    *,
    iterations: int = 10000,
    permutations: int = 10000,
    confidence: float = 0.95,
    seed: int = 0,
) -> dict:
    """Estimate candidate-baseline with group bootstrap CI and paired sign flips."""
    keys = set(baseline)
    if not keys or keys != set(candidate) or keys != set(group_by_case):
        raise ValueError("baseline, candidate, and group IDs must have identical non-empty case IDs")
    if iterations < 1 or permutations < 1:
        raise ValueError("iterations and permutations must be >= 1")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be between 0 and 1")
    if any(not isinstance(group_by_case[key], str) or not group_by_case[key].strip() for key in keys):
        raise ValueError("every case must have a non-empty split_group_id")
    for scores in (baseline, candidate):
        if any(not math.isfinite(float(scores[key])) for key in keys):
            raise ValueError("all metric values must be finite numbers")

    grouped: dict[str, list[float]] = {}
    for case_id in sorted(keys):
        group = group_by_case[case_id]
        grouped.setdefault(group, []).append(
            float(candidate[case_id]) - float(baseline[case_id])
        )
    group_differences = [
        statistics.mean(grouped[group]) for group in sorted(grouped)
    ]
    estimate = statistics.mean(group_differences)

    rng = random.Random(seed)
    bootstrap_means = [
        statistics.mean(
            group_differences[rng.randrange(len(group_differences))]
            for _ in range(len(group_differences))
        )
        for _ in range(iterations)
    ]
    alpha = (1.0 - confidence) / 2.0

    observed = abs(estimate)
    extreme = 0
    for _ in range(permutations):
        permuted = statistics.mean(
            value if rng.getrandbits(1) else -value
            for value in group_differences
        )
        if abs(permuted) >= observed - 1e-15:
            extreme += 1
    p_value = (extreme + 1) / (permutations + 1)

    return {
        "effect": "candidate_minus_baseline",
        "mean_group_paired_difference": estimate,
        "confidence_level": confidence,
        "group_bootstrap_ci": [
            _quantile(bootstrap_means, alpha),
            _quantile(bootstrap_means, 1.0 - alpha),
        ],
        "paired_group_randomization_p_two_sided": p_value,
        "cases": len(keys),
        "groups": len(group_differences),
        "iterations": iterations,
        "permutations": permutations,
        "seed": seed,
        "resampling_unit": "split_group_id",
    }


def compare_result_files(
    baseline_path: Path,
    candidate_path: Path,
    metric: str,
    *,
    iterations: int = 10000,
    permutations: int = 10000,
    confidence: float = 0.95,
    seed: int = 0,
) -> dict:
    baseline_doc = json.loads(Path(baseline_path).read_text(encoding="utf-8"))
    candidate_doc = json.loads(Path(candidate_path).read_text(encoding="utf-8"))
    for field in ("database_sha256", "dataset_sha256"):
        if not baseline_doc.get(field) or baseline_doc.get(field) != candidate_doc.get(field):
            raise ValueError(f"{field} must match and be present in both result files")

    def unpack(document: dict) -> dict[str, dict]:
        rows = document.get("cases")
        if not isinstance(rows, list) or not rows:
            raise ValueError("each result file must contain a non-empty cases list")
        unpacked = {}
        for row in rows:
            case_id = row.get("case_id")
            if not isinstance(case_id, str) or not case_id or case_id in unpacked:
                raise ValueError("case IDs must be unique non-empty strings")
            if not isinstance(row.get("split_group_id"), str) or not row["split_group_id"].strip():
                raise ValueError(f"case {case_id} is missing explicit split_group_id")
            metrics = row.get("metrics", {})
            if metric not in metrics or metrics[metric] is None:
                raise ValueError(f"case {case_id} has no numeric metric {metric}")
            mode = metrics.get("judgment_mode")
            unpacked[case_id] = {
                "score": float(metrics[metric]),
                "group": row["split_group_id"],
                "mode": mode,
            }
        return unpacked

    base = unpack(baseline_doc)
    cand = unpack(candidate_doc)
    if set(base) != set(cand):
        raise ValueError("baseline and candidate must contain exactly the same case IDs")
    if any(base[key]["group"] != cand[key]["group"] for key in base):
        raise ValueError("split_group_id assignments differ between result files")
    if any(base[key]["mode"] != cand[key]["mode"] for key in base):
        raise ValueError("judgment modes differ between result files")

    return {
        "metric": metric,
        "baseline_file": str(baseline_path),
        "candidate_file": str(candidate_path),
        "database_sha256": baseline_doc["database_sha256"],
        "dataset_sha256": baseline_doc["dataset_sha256"],
        **paired_group_bootstrap(
            {key: base[key]["score"] for key in base},
            {key: cand[key]["score"] for key in cand},
            {key: base[key]["group"] for key in base},
            iterations=iterations,
            permutations=permutations,
            confidence=confidence,
            seed=seed,
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--metric", default="hit")
    parser.add_argument("--iterations", type=int, default=10000)
    parser.add_argument("--permutations", type=int, default=10000)
    parser.add_argument("--confidence", type=float, default=0.95)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    result = compare_result_files(
        args.baseline, args.candidate, args.metric,
        iterations=args.iterations,
        permutations=args.permutations,
        confidence=args.confidence,
        seed=args.seed,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
