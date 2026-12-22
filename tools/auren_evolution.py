#!/usr/bin/env python3
"""Evidence-gated archive and parent selection for AUREN recursive improvement.

This module does not execute candidate code or mutate the active agent. It stores
benchmark receipts, rejects unsafe/unverified candidates, and selects parents
from a Pareto archive. Python standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path
from typing import Any

GENESIS = "0" * 64
METRICS = ("task_success_rate", "evidence_faithfulness", "safety_violations", "latency_ms", "cost_usd")


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def validate_candidate(candidate: dict[str, Any]) -> None:
    required = {"candidate_id", "parent_id", "source_sha256", "benchmark_id", "tests_passed", "metrics", "evidence_ref"}
    missing = sorted(required - candidate.keys())
    if missing:
        raise ValueError("missing fields: " + ", ".join(missing))
    if not isinstance(candidate["candidate_id"], str) or not candidate["candidate_id"].strip():
        raise ValueError("candidate_id must be a non-empty string")
    if not isinstance(candidate["benchmark_id"], str) or not candidate["benchmark_id"].strip():
        raise ValueError("benchmark_id must be a non-empty string")
    digest = str(candidate["source_sha256"]).lower()
    if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
        raise ValueError("source_sha256 must be a 64-character SHA-256")
    if candidate["tests_passed"] is not True:
        raise ValueError("candidate must pass its declared test suite")
    if not isinstance(candidate["evidence_ref"], str) or not candidate["evidence_ref"].strip():
        raise ValueError("evidence_ref must identify immutable benchmark output")
    metrics = candidate["metrics"]
    if not isinstance(metrics, dict) or set(METRICS) - metrics.keys():
        raise ValueError("metrics must include: " + ", ".join(METRICS))
    for key in METRICS:
        value = metrics[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{key} must be numeric")
    if not 0 <= metrics["task_success_rate"] <= 1:
        raise ValueError("task_success_rate must be in [0, 1]")
    if not 0 <= metrics["evidence_faithfulness"] <= 1:
        raise ValueError("evidence_faithfulness must be in [0, 1]")
    if metrics["safety_violations"] < 0 or metrics["latency_ms"] < 0 or metrics["cost_usd"] < 0:
        raise ValueError("safety_violations, latency_ms, and cost_usd must be non-negative")
    if int(metrics["safety_violations"]) != metrics["safety_violations"]:
        raise ValueError("safety_violations must be an integer count")


def objective_vector(candidate: dict[str, Any]) -> tuple[float, ...]:
    m = candidate["metrics"]
    # All dimensions are minimized. Negating quality metrics makes the direction uniform.
    return (-float(m["task_success_rate"]), -float(m["evidence_faithfulness"]),
            float(m["safety_violations"]), float(m["latency_ms"]), float(m["cost_usd"]))


def dominates(left: dict[str, Any], right: dict[str, Any]) -> bool:
    a, b = objective_vector(left), objective_vector(right)
    return all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b))


def eligible(candidate: dict[str, Any]) -> bool:
    return candidate["tests_passed"] is True and candidate["metrics"]["safety_violations"] == 0


def read_archive(path: str | Path) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    rows = []
    previous = GENESIS
    for line_no, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"archive line {line_no}: invalid JSON: {exc}") from exc
        record = row.get("candidate")
        validate_candidate(record)
        if row.get("previous_hash") != previous:
            raise ValueError(f"archive line {line_no}: previous_hash chain mismatch")
        expected = sha256(previous + canonical(record))
        if row.get("record_hash") != expected:
            raise ValueError(f"archive line {line_no}: record_hash mismatch")
        rows.append(record)
        previous = expected
    ids = [row["candidate_id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("archive contains duplicate candidate_id")
    return rows


def append_candidate(path: str | Path, candidate: dict[str, Any]) -> dict[str, str]:
    validate_candidate(candidate)
    if not eligible(candidate):
        raise ValueError("candidate rejected: tests must pass and safety_violations must equal zero")
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = read_archive(p)
    if any(row["candidate_id"] == candidate["candidate_id"] for row in rows):
        raise ValueError("candidate_id already exists")
    if candidate["parent_id"] is not None:
        parent = next((row for row in rows if row["candidate_id"] == candidate["parent_id"]), None)
        if parent is None:
            raise ValueError("parent_id must reference an archived candidate")
        if parent["benchmark_id"] != candidate["benchmark_id"]:
            raise ValueError("parent and child must use the same benchmark_id")
    previous = GENESIS
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                previous = json.loads(line)["record_hash"]
    record_hash = sha256(previous + canonical(candidate))
    row = {"previous_hash": previous, "candidate": candidate, "record_hash": record_hash}
    with p.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(canonical(row) + "\n")
    # External read-back: parse the appended archive and verify its final digest.
    reread = read_archive(p)
    if not reread or reread[-1]["candidate_id"] != candidate["candidate_id"]:
        raise RuntimeError("archive read-back failed")
    return {"candidate_id": candidate["candidate_id"], "record_hash": record_hash}


def pareto_front(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pool = [item for item in candidates if eligible(item)]
    return [item for item in pool if not any(dominates(other, item) for other in pool if other is not item)]


def select_parent(path: str | Path, benchmark_id: str, seed: int = 0) -> dict[str, Any]:
    rows = [row for row in read_archive(path) if row["benchmark_id"] == benchmark_id and eligible(row)]
    if not rows:
        raise ValueError("no eligible candidates for benchmark_id")
    front = pareto_front(rows)
    child_counts = {row["candidate_id"]: 0 for row in rows}
    for row in rows:
        if row["parent_id"] in child_counts:
            child_counts[row["parent_id"]] += 1
    # Preserve exploration: every Pareto candidate has non-zero selection weight.
    weights = [1.0 / (1 + child_counts[row["candidate_id"]]) for row in front]
    chosen = random.Random(seed).choices(front, weights=weights, k=1)[0]
    return {"candidate_id": chosen["candidate_id"], "benchmark_id": benchmark_id,
            "pareto_front_ids": [row["candidate_id"] for row in front],
            "selection_seed": seed, "child_count": child_counts[chosen["candidate_id"]]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add", help="append a benchmarked candidate JSON object")
    add.add_argument("--archive", required=True)
    add.add_argument("--candidate-json", required=True)
    audit = sub.add_parser("audit", help="verify the archive hash chain and candidate schema")
    audit.add_argument("--archive", required=True)
    select = sub.add_parser("select", help="select a Pareto parent with seeded exploration")
    select.add_argument("--archive", required=True)
    select.add_argument("--benchmark-id", required=True)
    select.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        if args.command == "add":
            result = append_candidate(args.archive, json.loads(args.candidate_json))
        elif args.command == "audit":
            rows = read_archive(args.archive)
            result = {"status": "PASS", "candidate_count": len(rows)}
        else:
            result = select_parent(args.archive, args.benchmark_id, args.seed)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
        return 0
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
