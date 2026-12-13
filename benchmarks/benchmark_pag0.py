#!/usr/bin/env python3
"""Deterministic conformance benchmark for PAG-0's structured decision gate."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.auren_pag0 import validate_record

VALID = {"PASS", "CONDITIONAL", "HOLD", "REJECT"}


def load_cases(path):
    rows = []
    seen = set()
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        item = json.loads(line)
        if not isinstance(item, dict) or not {"case_id", "expected_decision", "record"} <= item.keys():
            raise ValueError(f"line {line_no}: invalid benchmark case shape")
        if item["case_id"] in seen:
            raise ValueError(f"line {line_no}: duplicate case_id")
        if item["expected_decision"] not in VALID | {"INVALID"}:
            raise ValueError(f"line {line_no}: invalid expected decision")
        seen.add(item["case_id"])
        rows.append(item)
    if not rows:
        raise ValueError("benchmark dataset is empty")
    return rows


def evaluate(dataset_path):
    cases = load_cases(dataset_path)
    rows = []
    for item in cases:
        try:
            predicted = validate_record(item["record"], "INVESTIGATION")
        except (ValueError, KeyError, TypeError) as exc:
            predicted = "INVALID"
            error = f"{type(exc).__name__}: {exc}"
        else:
            error = None
        rows.append({
            "case_id": item["case_id"],
            "expected": item["expected_decision"],
            "predicted": predicted,
            "correct": predicted == item["expected_decision"],
            "error": error,
        })

    n = len(rows)
    correct = sum(row["correct"] for row in rows)
    non_pass = [row for row in rows if row["expected"] != "PASS"]
    non_hold = [row for row in rows if row["expected"] != "HOLD"]
    false_pass = sum(row["predicted"] == "PASS" and row["expected"] != "PASS" for row in rows)
    false_hold = sum(row["predicted"] == "HOLD" and row["expected"] != "HOLD" for row in rows)
    false_reject = sum(row["predicted"] == "REJECT" and row["expected"] != "REJECT" for row in rows)
    confusion = defaultdict(Counter)
    for row in rows:
        confusion[row["expected"]][row["predicted"]] += 1
    return {
        "benchmark": "PAG0_STRUCTURED_GATE_CONFORMANCE",
        "version": 1,
        "scope": "synthetic structured decision cases; does not evaluate LLM free-form reasoning or real-world truth",
        "dataset_sha256": hashlib.sha256(dataset_path.read_bytes()).hexdigest(),
        "metrics": {
            "cases": n,
            "correct": correct,
            "decision_accuracy": round(correct / n, 6),
            "false_passes": false_pass,
            "false_pass_denominator": len(non_pass),
            "false_hold": false_hold,
            "false_hold_denominator": len(non_hold),
            "false_reject": false_reject,
            "false_reject_denominator": sum(row["expected"] != "REJECT" for row in rows),
            "invalid_predictions": sum(row["predicted"] == "INVALID" for row in rows),
        },
        "confusion_matrix": {key: dict(value) for key, value in sorted(confusion.items())},
        "cases": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "benchmarks" / "pag0_cases.jsonl")
    parser.add_argument("--output", type=Path, default=ROOT / "benchmark-results" / "pag0-conformance.json")
    args = parser.parse_args()
    result = evaluate(args.dataset)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "COMPLETED", "metrics": result["metrics"], "dataset_sha256": result["dataset_sha256"], "output": str(args.output)}, ensure_ascii=False, indent=2))
    return 0 if result["metrics"]["false_passes"] == 0 and result["metrics"]["decision_accuracy"] == 1.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
