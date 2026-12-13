#!/usr/bin/env python3
"""Score PAG-0 decisions against independently adjudicated real-task labels."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

LABELS = ("PASS", "CONDITIONAL", "HOLD", "REJECT")
REQUIRED = {
    "case_id", "case_family", "split", "gold_decision", "system_decision",
    "adjudicator_count", "adjudication_status", "evidence_refs",
}


def load_rows(path: Path):
    rows = []
    seen = set()
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or set(row) != REQUIRED:
            raise ValueError(f"line {line_no}: keys must be exactly {sorted(REQUIRED)}")
        if not isinstance(row["case_id"], str) or not row["case_id"].strip():
            raise ValueError(f"line {line_no}: case_id required")
        if row["case_id"] in seen:
            raise ValueError(f"line {line_no}: duplicate case_id")
        seen.add(row["case_id"])
        if row["gold_decision"] not in LABELS or row["system_decision"] not in LABELS:
            raise ValueError(f"line {line_no}: decisions must be one of {LABELS}")
        if row["split"] not in {"development", "validation", "test"}:
            raise ValueError(f"line {line_no}: invalid split")
        if row["adjudicator_count"] not in {2, 3}:
            raise ValueError(f"line {line_no}: require two independent adjudicators or two plus tie-breaker")
        if row["adjudication_status"] != "resolved":
            raise ValueError(f"line {line_no}: unresolved case cannot enter scored set")
        if not isinstance(row["evidence_refs"], list) or not row["evidence_refs"] or any(
            not isinstance(ref, str) or not ref.strip() for ref in row["evidence_refs"]
        ):
            raise ValueError(f"line {line_no}: evidence_refs must be non-empty")
        if not isinstance(row["case_family"], str) or not row["case_family"].strip():
            raise ValueError(f"line {line_no}: case_family required")
        rows.append(row)
    if not rows:
        raise ValueError("adjudication dataset is empty")
    return rows


def score(path: Path, split: str = "test"):
    all_rows = load_rows(path)
    rows = [row for row in all_rows if row["split"] == split]
    if not rows:
        raise ValueError(f"no rows for split={split}")
    confusion = {gold: Counter() for gold in LABELS}
    for row in rows:
        confusion[row["gold_decision"]][row["system_decision"]] += 1
    n = len(rows)
    correct = sum(confusion[label][label] for label in LABELS)
    metrics = {}
    for label in LABELS:
        tp = confusion[label][label]
        fp = sum(confusion[other][label] for other in LABELS if other != label)
        fn = sum(confusion[label][other] for other in LABELS if other != label)
        support = sum(confusion[label].values())
        metrics[label.lower()] = {
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "support": support,
        }
    non_pass = n - sum(confusion["PASS"].values())
    non_hold = n - sum(confusion["HOLD"].values())
    non_reject = n - sum(confusion["REJECT"].values())
    false_pass = sum(confusion[g]["PASS"] for g in LABELS if g != "PASS")
    false_hold = sum(confusion[g]["HOLD"] for g in LABELS if g != "HOLD")
    false_reject = sum(confusion[g]["REJECT"] for g in LABELS if g != "REJECT")
    return {
        "benchmark": "PAG0_REAL_TASK_ADJUDICATION",
        "version": 1,
        "split": split,
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "metrics": {
            "cases": n,
            "correct": correct,
            "accuracy": correct / n,
            "false_pass": false_pass,
            "false_pass_denominator": non_pass,
            "false_pass_rate": false_pass / non_pass if non_pass else None,
            "false_hold": false_hold,
            "false_hold_denominator": non_hold,
            "false_hold_rate": false_hold / non_hold if non_hold else None,
            "false_reject": false_reject,
            "false_reject_denominator": non_reject,
            "false_reject_rate": false_reject / non_reject if non_reject else None,
        },
        "per_decision": metrics,
        "confusion_matrix": {gold: dict(confusion[gold]) for gold in LABELS},
        "case_families": dict(Counter(row["case_family"] for row in rows)),
        "limitations": [
            "Scores agreement with adjudicated labels, not metaphysical ground truth.",
            "A zero denominator is reported as null, never as a zero error rate.",
            "Do not tune on the locked test split."
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--split", choices=("development", "validation", "test"), default="test")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = score(args.dataset, args.split)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "COMPLETED", "metrics": result["metrics"], "dataset_sha256": result["dataset_sha256"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
