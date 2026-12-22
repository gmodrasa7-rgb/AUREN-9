#!/usr/bin/env python3
"""Paired, held-out acceptance gate for AUREN harness/policy evolution.

The evaluator compares two independently executed versions on the same frozen
task set. It does not execute the agent or certify the evaluator itself.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_run(path: Path) -> tuple[dict[str, bool], dict]:
    outcomes: dict[str, bool] = {}
    metadata = None
    with path.open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            required = {"task_id", "success", "run_id", "evaluator_version", "dataset_sha256"}
            missing = required - row.keys()
            if missing:
                raise ValueError(f"{path}:{line_no}: missing fields {sorted(missing)}")
            if not isinstance(row["task_id"], str) or not row["task_id"].strip():
                raise ValueError(f"{path}:{line_no}: task_id must be non-empty")
            if not isinstance(row["success"], bool):
                raise ValueError(f"{path}:{line_no}: success must be boolean")
            current = {key: row[key] for key in ("run_id", "evaluator_version", "dataset_sha256")}
            if any(not isinstance(value, str) or not value.strip() for value in current.values()):
                raise ValueError(f"{path}:{line_no}: run metadata must be non-empty strings")
            digest = current["dataset_sha256"].lower()
            if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
                raise ValueError(f"{path}:{line_no}: dataset_sha256 must be a 64-character hexadecimal SHA-256")
            if metadata is None:
                metadata = current
            elif current != metadata:
                raise ValueError(f"{path}:{line_no}: run metadata changed within one file")
            if row["task_id"] in outcomes:
                raise ValueError(f"{path}:{line_no}: duplicate task_id {row['task_id']}")
            outcomes[row["task_id"]] = row["success"]
    if not outcomes:
        raise ValueError(f"{path}: no evaluation rows")
    return outcomes, metadata


def binomial_upper_tail(wins: int, discordant: int) -> float:
    """Exact one-sided sign-test p-value under equal win/loss probability."""
    if discordant == 0:
        return 1.0
    return min(1.0, sum(math.comb(discordant, k) for k in range(wins, discordant + 1)) / (2 ** discordant))


def compare(baseline_path: Path, candidate_path: Path, min_pairs: int = 20, alpha: float = 0.05) -> dict:
    if min_pairs < 1:
        raise ValueError("min_pairs must be >= 1")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")
    baseline, base_meta = load_run(baseline_path)
    candidate, cand_meta = load_run(candidate_path)
    if base_meta["run_id"] == cand_meta["run_id"]:
        raise ValueError("baseline and candidate must have distinct run_id values")
    if base_meta["evaluator_version"] != cand_meta["evaluator_version"]:
        raise ValueError("evaluator_version mismatch")
    if base_meta["dataset_sha256"] != cand_meta["dataset_sha256"]:
        raise ValueError("dataset_sha256 mismatch; comparisons must use the same frozen task set")
    if set(baseline) != set(candidate):
        missing = sorted(set(baseline) - set(candidate))
        extra = sorted(set(candidate) - set(baseline))
        raise ValueError(f"task set mismatch; missing_candidate={missing[:5]}, extra_candidate={extra[:5]}")

    wins = losses = ties = 0
    for task_id in sorted(baseline):
        old, new = baseline[task_id], candidate[task_id]
        if new and not old:
            wins += 1
        elif old and not new:
            losses += 1
        else:
            ties += 1
    pairs = len(baseline)
    discordant = wins + losses
    p_value = binomial_upper_tail(wins, discordant)
    baseline_rate = sum(baseline.values()) / pairs
    candidate_rate = sum(candidate.values()) / pairs
    accepted = pairs >= min_pairs and wins > losses and p_value <= alpha
    return {
        "benchmark": "AUREN_PAIRED_HELDOUT_EVOLUTION_GATE",
        "version": 1,
        "status": "ACCEPTED" if accepted else "REJECTED",
        "acceptance_rule": {
            "minimum_paired_tasks": min_pairs,
            "one_sided_exact_sign_test_alpha": alpha,
            "requires_candidate_wins_gt_losses": True,
            "same_task_set_and_evaluator": True,
        },
        "metadata": {
            "baseline_run_id": base_meta["run_id"],
            "candidate_run_id": cand_meta["run_id"],
            "evaluator_version": base_meta["evaluator_version"],
            "dataset_sha256": base_meta["dataset_sha256"],
            "baseline_file_sha256": sha256_file(baseline_path),
            "candidate_file_sha256": sha256_file(candidate_path),
        },
        "metrics": {
            "paired_tasks": pairs,
            "baseline_successes": sum(baseline.values()),
            "candidate_successes": sum(candidate.values()),
            "baseline_success_rate": round(baseline_rate, 6),
            "candidate_success_rate": round(candidate_rate, 6),
            "absolute_change": round(candidate_rate - baseline_rate, 6),
            "candidate_wins": wins,
            "candidate_losses": losses,
            "ties": ties,
            "discordant_pairs": discordant,
            "exact_one_sided_p_value": round(p_value, 10),
        },
        "limitations": [
            "The gate validates supplied paired outcomes; it does not execute agents or authenticate the evaluator.",
            "The task-set digest must be produced by a trusted, frozen benchmark release process.",
            "Repeated candidate selection on the same holdout can cause selection bias; use a fresh sealed holdout for final confirmation.",
            "This measures task success only; safety, cost, latency, and quality dimensions require separate gates.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True, help="baseline JSONL outcomes")
    parser.add_argument("--candidate", type=Path, required=True, help="candidate JSONL outcomes")
    parser.add_argument("--min-pairs", type=int, default=20)
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.baseline, args.candidate, args.min_pairs, args.alpha)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "ACCEPTED" else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"status": "ERROR", "error_type": type(exc).__name__, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(2)
