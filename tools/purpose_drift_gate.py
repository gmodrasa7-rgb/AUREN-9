#!/usr/bin/env python3
"""Fail-closed purpose-drift gate for major AUREN tasks.

Validates a human-authored six-question record and its decision consequences.
It does not authenticate evidence or judge semantic truth.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

QUESTION_IDS = ("1", "2", "3", "4", "5", "6")
STATUSES = {"PASS", "OPEN", "FAIL"}
STAGES = {"research", "design", "execution", "external_readback", "independent_verification"}
STAGE_STATES = {"NOT_STARTED", "IN_PROGRESS", "DONE", "BLOCKED", "NOT_APPLICABLE"}


def _nonempty(value: Any) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return math.isfinite(value)
    return False


def _require_text(mapping: dict[str, Any], key: str, label: str) -> None:
    if not isinstance(mapping.get(key), str) or not mapping[key].strip():
        raise ValueError(f"{label}: {key} must be a non-empty string")


def _validate_pass_evidence(qid: str, item: dict[str, Any]) -> None:
    if qid == "1":
        value = item.get("contribution")
        if not isinstance(value, dict):
            raise ValueError("question 1: PASS requires contribution")
        for key in ("top_level_objective", "causal_path", "expected_outcome"):
            _require_text(value, key, "question 1 contribution")
    elif qid == "2":
        value = item.get("recovery")
        if not isinstance(value, dict):
            raise ValueError("question 2: PASS requires recovery")
        refs = value.get("recovered_refs")
        if not isinstance(refs, list) or not refs or any(not _nonempty(ref) for ref in refs):
            raise ValueError("question 2: recovery.recovered_refs must be a non-empty list")
        _require_text(value, "reconciliation_note", "question 2 recovery")
    elif qid == "3":
        value = item.get("stage_states")
        if not isinstance(value, dict) or set(value) != STAGES:
            raise ValueError("question 3: PASS requires all five distinct stage_states")
        if any(not isinstance(state, str) or state not in STAGE_STATES for state in value.values()):
            raise ValueError("question 3: invalid stage state")
    elif qid == "4":
        value = item.get("measurement")
        if not isinstance(value, dict):
            raise ValueError("question 4: PASS requires measurement")
        for key in ("metric", "unit", "environment"):
            if not _nonempty(value.get(key)):
                raise ValueError(f"question 4: measurement.{key} is required")
        for key in ("baseline_value", "post_change_value"):
            number = value.get(key)
            if not isinstance(number, (int, float)) or isinstance(number, bool) or not math.isfinite(number):
                raise ValueError(f"question 4: measurement.{key} must be a finite number")
        for key in ("denominator", "post_change_denominator"):
            count = value.get(key)
            if not isinstance(count, int) or isinstance(count, bool) or count < 1:
                raise ValueError(f"question 4: measurement.{key} must be a positive integer")
        direction = value.get("direction")
        if not isinstance(direction, str) or direction not in ("LOWER_IS_BETTER", "HIGHER_IS_BETTER"):
            raise ValueError("question 4: measurement.direction must define metric direction")
        improved = value["post_change_value"] < value["baseline_value"] if direction == "LOWER_IS_BETTER" else value["post_change_value"] > value["baseline_value"]
        if not improved:
            raise ValueError("question 4: PASS requires post-change value to improve against baseline")
    elif qid == "5":
        open_items = item.get("open_items")
        if not isinstance(open_items, list) or any(not _nonempty(entry) for entry in open_items):
            raise ValueError("question 5: PASS requires an explicit open_items list (empty if none)")
    elif qid == "6":
        alternatives = item.get("alternatives_considered")
        if not isinstance(alternatives, list) or not alternatives or any(not _nonempty(v) for v in alternatives):
            raise ValueError("question 6: PASS requires alternatives_considered")
        _require_text(item, "selected_reason", "question 6")


def evaluate_record(record: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(record, dict):
        raise ValueError("record must be an object")
    task_id = record.get("task_id")
    if not isinstance(task_id, str) or not task_id.strip():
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
        if not isinstance(status, str) or status not in STATUSES:
            raise ValueError(f"question {qid}: status must be PASS, OPEN, or FAIL")
        _require_text(item, "note", f"question {qid}")
        refs = item.get("evidence_refs", [])
        if not isinstance(refs, list) or any(not isinstance(ref, str) or not ref.strip() for ref in refs):
            raise ValueError(f"question {qid}: evidence_refs must be a list of non-empty strings")
        if status == "PASS":
            if not refs:
                raise ValueError(f"question {qid}: PASS requires at least one evidence_ref")
            _validate_pass_evidence(qid, item)
        elif status == "OPEN":
            _require_text(item, "evidence_gap", f"question {qid}")
        else:
            _require_text(item, "corrective_action", f"question {qid}")
        normalized[qid] = {
            "status": status,
            "note": item["note"].strip(),
            "evidence_refs": refs,
            **({"evidence_gap": item["evidence_gap"].strip()} if status == "OPEN" else {}),
            **({"corrective_action": item["corrective_action"].strip()} if status == "FAIL" else {}),
            **({"contribution": item["contribution"]} if qid == "1" and status == "PASS" else {}),
            **({"recovery": item["recovery"]} if qid == "2" and status == "PASS" else {}),
            **({"stage_states": item["stage_states"]} if qid == "3" and status == "PASS" else {}),
            **({"measurement": item["measurement"]} if qid == "4" and status == "PASS" else {}),
            **({
                "alternatives_considered": item["alternatives_considered"],
                "selected_reason": item["selected_reason"],
            } if qid == "6" and status == "PASS" else {}),
        }

    statuses = {qid: normalized[qid]["status"] for qid in QUESTION_IDS}
    blockers = []
    if any(statuses[qid] == "FAIL" for qid in ("1", "2", "3")):
        blockers.append("Q1_Q3_FAIL_SCOPE_EXPANSION_BLOCKED")
    if statuses["5"] == "FAIL":
        blockers.append("Q5_UNKNOWN_OR_FAILURE_IMPROPERLY_CLOSED")
    if blockers:
        decision = "BLOCK_AND_CORRECT"
    elif any(statuses[qid] == "OPEN" for qid in ("1", "2", "3")):
        decision = "PAUSE_PENDING_REQUIRED_EVIDENCE"
    elif statuses["6"] == "FAIL":
        decision = "REDIRECT_TO_SIMPLER_OR_MORE_EFFECTIVE_ALTERNATIVE"
    elif statuses["6"] == "OPEN":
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
