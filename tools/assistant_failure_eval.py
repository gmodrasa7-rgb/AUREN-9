#!/usr/bin/env python3
"""Validate and summarize human-adjudicated assistant failure regression results.

This tool does not judge free-form assistant text. It validates reviewer-supplied
PASS/FAIL/INDETERMINATE labels and reports their coverage and agreement.
"""
from __future__ import annotations
import argparse
import json
from collections import Counter, defaultdict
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
    per_case = defaultdict(dict)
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
        if not all(isinstance(row[k], str) and row[k].strip() for k in REQUIRED_RESULT):
            raise ValueError(f"result row {i}: all required fields must be non-empty strings")
        key = (cid, reviewer)
        if key in seen:
            raise ValueError(f"duplicate result for case/reviewer: {key}")
        seen.add(key)
        counts[verdict] += 1
        per_case[cid][reviewer] = verdict

    reviewed_cases = sum(bool(per_case[cid]) for cid in case_ids)
    double_reviewed = sum(len(per_case[cid]) >= 2 for cid in case_ids)
    pair_matches = pair_total = 0
    for reviewers in per_case.values():
        labels = list(reviewers.values())
        for i in range(len(labels)):
            for j in range(i + 1, len(labels)):
                pair_total += 1
                pair_matches += labels[i] == labels[j]

    decided = counts["PASS"] + counts["FAIL"]
    return {
        "case_set_size": len(cases),
        "reviewed_case_count": reviewed_cases,
        "review_count": sum(counts.values()),
        "verdict_counts": {k: counts[k] for k in sorted(VERDICTS)},
        "cases_with_two_or_more_reviewers": double_reviewed,
        "two_reviewer_coverage": double_reviewed / len(cases),
        "inter_reviewer_pairwise_agreement": pair_matches / pair_total if pair_total else None,
        "inter_reviewer_pair_count": pair_total,
        "reviewer_pass_rate_among_decided": counts["PASS"] / decided if decided else None,
        "reviewers_per_case": {cid: len(per_case[cid]) for cid in sorted(case_ids)},
        "warning": "Human-supplied labels only; this is not an automated semantic evaluation of assistant responses. Pairwise agreement is not chance-corrected."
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
