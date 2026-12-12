#!/usr/bin/env python3
"""Fail-closed purpose-drift gate for major AUREN tasks.

This validates the completeness and decision consequences of a human-authored
six-question record. It does not judge whether cited evidence is truthful.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

QUESTION_IDS = ("1", "2", "3", "4", "5", "6")
STATUSES = {"PASS", "OPEN", "FAIL"}


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def evaluate_record(record: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(record, dict):
        raise ValueError("record must be an object")
    task_id = record.get("task_id")
    if not _nonempty_string(task_id):
        raise ValueError("task_id must be a non-empty string")
    questions = record.get("questions")
    if not isinstance(questions, dict):
        raise ValueError("questions must be an object keyed by '1' through '6'")
    missing = [qid for qid in QUESTION_IDS if qid not in questions]
    extra = [qid for qid in questions if qid not in QUESTION_IDS]
    if missing or extra:
        raise ValueError(f"question keys invalid; missing={missing}, extra={extra}")

    normalized: dict[str, dict[str, Any]] = {}
    for qid in QUESTION_IDS:
        item = questions[qid]
        if not isinstance(item, dict):
            raise ValueError(f"question {qid} must be an object")
        status = item.get("status")
        if status not in STATUSES:
            raise ValueError(f"question {qid}: status must be PASS, OPEN, or FAIL")
        note = item.get("note")
        if not _nonempty_string(note):
            raise ValueError(f"question {qid}: note must explain the judgment")
        refs = item.get("evidence_refs", [])
        if not isinstance(refs, list) or any(not _nonempty_string(ref) for ref in refs):
            raise ValueError(f"question {qid}: evidence_refs must be a list of non-empty strings")
        if status == "PASS" and not refs:
            raise ValueError(f"question {qid}: PASS requires at least one evidence_ref")
        if status == "OPEN" and not _nonempty_string(item.get("evidence_gap")):
            raise ValueError(f"question {qid}: OPEN requires evidence_gap")
        if status == "FAIL" and not _nonempty_string(item.get("corrective_action")):
            raise ValueError(f"question {qid}: FAIL requires corrective_action")
        normalized[qid] = {
            "status": status,
            "note": note.strip(),
            "evidence_refs": refs,
            **({"evidence_gap": item["evidence_gap"].strip()} if status == "OPEN" else {}),
            **({"corrective_action": item["corrective_action"].strip()} if status == "FAIL" else {}),
        }

    statuses = {qid: normalized[qid]["status"] for qid in QUESTION_IDS}
    blockers = []
    if any(statuses[qid] == "FAIL" for qid in ("1", "2", "3")):
        blockers.append("Q1_Q3_FAIL_SCOPE_EXPANSION_BLOCKED")
    if statuses["5"] == "FAIL":
        blockers.append("Q5_UNKNOWN_OR_FAILURE_IMPROPERLY_CLOSED")
    if statuses["6"] == "FAIL":
        decision = "REDIRECT_TO_SIMPLER_OR_MORE_EFFECTIVE_ALTERNATIVE"
    elif blockers:
        decision = "BLOCK_AND_CORRECT"
    elif any(statuses[qid] == "OPEN" for qid in ("1", "2", "3", "6")):
        decision = "PAUSE_PENDING_REQUIRED_EVIDENCE"
    elif statuses["4"] == "FAIL":
        decision = "REASSESS_NO_MEASURED_IMPROVEMENT"
    else:
        decision = "PROCEED_WITH_RECORDED_CONDITIONS"

    improvement_claim = record.get("improvement_claim", False)
    if not isinstance(improvement_claim, bool):
        raise ValueError("improvement_claim must be boolean")
    claim_allowed = statuses["4"] == "PASS"
    if improvement_claim and not claim_allowed:
        blockers.append("IMPROVEMENT_CLAIM_NOT_SUPPORTED_BY_Q4")
        if decision == "PROCEED_WITH_RECORDED_CONDITIONS":
            decision = "BLOCK_UNSUPPORTED_IMPROVEMENT_CLAIM"

    return {
        "schema_version": "1.0",
        "task_id": task_id,
        "decision": decision,
        "scope_expansion_allowed": decision == "PROCEED_WITH_RECORDED_CONDITIONS",
        "improvement_claim_allowed": claim_allowed,
        "open_unknowns_must_remain_visible": statuses["5"] == "OPEN",
        "blockers": blockers,
        "question_statuses": statuses,
        "questions": normalized,
        "evidence_semantics": (
            "Evidence references are declarations only; this gate does not verify "
            "source existence, authenticity, relevance, or causal sufficiency."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, help="JSON purpose-drift record")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.record.read_text(encoding="utf-8"))
        result = evaluate_record(data)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "INVALID_INPUT", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
