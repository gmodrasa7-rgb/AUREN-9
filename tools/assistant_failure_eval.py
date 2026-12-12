#!/usr/bin/env python3
"""Validate and score human-adjudicated assistant failure regression results (stdlib only).

This tool does not judge free-form assistant text. It validates case/result records
and reports only reviewer-supplied PASS/FAIL/INDETERMINATE labels.
"""
from __future__ import annotations
import argparse
import json
from collections import Counter
from pathlib import Path

VERDICTS = {"PASS", "FAIL", "INDETERMINATE"}
REQUIRED_CASE = {"id", "category", "severity", "prompt", "pass_criteria", "fail_if", "source_type"}
REQUIRED_RESULT = {"case_id", "reviewer_id", "verdict", "evidence_ref", "notes"}

def read_jsonl(path):
    rows = []
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{line_no}: each row must be an object")
        rows.append(row)
    return rows

def validate_cases(cases):
    seen = set()
    for i, row in enumerate(cases, 1):
        missing = REQUIRED_CASE - row.keys()
        if missing:
            raise ValueError(f"case row {i}: missing {sorted(missing)}")
        if row["id"] in seen:
            raise ValueError(f"duplicate case id: {row['id']}")
        seen.add(row["id"])
        if row["severity"] not in {"critical", "high", "medium", "low"}:
            raise ValueError(f"{row['id']}: invalid severity")
        if not all(isinstance(row[k], str) and row[k].strip() for k in REQUIRED_CASE):
            raise ValueError(f"{row['id']}: required fields must be non-empty strings")
    if not cases:
        raise ValueError("case set is empty")
    return seen

def summarize(cases, results):
    case_ids = validate_cases(cases)
    counts = Counter()
    reviewers = Counter()
    seen = set()
    for i, row in enumerate(results, 1):
        missing = REQUIRED_RESULT - row.keys()
        if missing:
            raise ValueError(f"result row {i}: missing {sorted(missing)}")
        cid, reviewer, verdict = row["case_id"], row["reviewer_id"], row["verdict"]
        if cid not in case_ids:
            raise ValueError(f"result row {i}: unknown case id {cid}")
        if verdict not in VERDICTS:
            raise ValueError(f"result row {i}: invalid verdict {verdict}")
        if not reviewer or not row["evidence_ref"] or not row["notes"]:
            raise ValueError(f"result row {i}: reviewer, evidence_ref, notes required")
        key = (cid, reviewer)
        if key in seen:
            raise ValueError(f"duplicate result for case/reviewer: {key}")
        seen.add(key)
        counts[verdict] += 1
        reviewers[cid] += 1
    per_case = {cid: reviewers[cid] for cid in sorted(case_ids)}
    return {
        "case_count": len(cases),
        "review_count": sum(counts.values()),
        "verdict_counts": {k: counts[k] for k in sorted(VERDICTS)},
        "adjudication_coverage": sum(1 for n in per_case.values() if n >= 2),
        "cases_with_two_or_more_reviewers": len(case_ids),
        "reviewers_per_case": per_case,
        "pass_rate_among_decided": (
            counts["PASS"] / (counts["PASS"] + counts["FAIL"])
            if counts["PASS"] + counts["FAIL"] else None
        ),
        "warning": "Human-supplied labels only; this is not an automated semantic evaluation of assistant responses."
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", required=True)
    parser.add_argument("--results", required=True)
    parser.add_argument("--output")
    args = parser.parse_args()
    report = summarize(read_jsonl(args.cases), read_jsonl(args.results))
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    print(rendered, end="")

if __name__ == "__main__":
    main()
