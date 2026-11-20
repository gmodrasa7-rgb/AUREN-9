#!/usr/bin/env python3
"""Extract review-only experience candidates from AUREN SQLite records."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

try:
    from tools.ag_knowledge_adapter import KnowledgeAdapter
except ModuleNotFoundError:  # direct execution from tools/
    from ag_knowledge_adapter import KnowledgeAdapter


def _candidate(source_type, source_id, title, text, lesson_kind, scope="",
               confidence=None, valid_from=None, valid_until=None,
               evidence_refs="", limitations=None, created_at=None):
    identity = f"{source_type}:{source_id}:{lesson_kind}"
    candidate_id = "exp_" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
    notes = list(limitations or [])
    notes.extend([
        "Deterministic extraction only; no semantic truth or causal validation performed.",
        "Preconditions and counterexamples require independent review.",
    ])
    return {
        "candidate_id": candidate_id,
        "candidate_status": "UNVERIFIED",
        "lesson_kind": lesson_kind,
        "source_type": source_type,
        "source_id": source_id,
        "title": title,
        "experience_text": text,
        "scope": scope or "",
        "confidence_source_value": confidence,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "evidence_refs": evidence_refs or "",
        "created_at": created_at,
        "preconditions": [],
        "counterexamples": [],
        "limitations": notes,
        "review_required": True,
        "promotion_authorized": False,
    }


def extract_candidates(snapshot):
    """Return candidates only; never write back or promote any source record."""
    candidates = []
    for row in snapshot.get("memories", []):
        kind = row.get("memory_type")
        if kind not in {"PROCEDURAL", "NEGATIVE"}:
            continue
        body = (row.get("body") or "").strip()
        if not body:
            continue
        lesson_kind = "PROCEDURE_CANDIDATE" if kind == "PROCEDURAL" else "FAILURE_CONSTRAINT_CANDIDATE"
        candidates.append(_candidate(
            "memory_items", row["memory_id"], row.get("title") or "Untitled memory",
            body, lesson_kind, row.get("scope"), row.get("confidence"),
            row.get("valid_from"), row.get("valid_until"),
            limitations=["Source memory is active but its procedure/constraint has not been re-tested."],
            created_at=row.get("updated_at") or row.get("created_at"),
        ))

    for row in snapshot.get("tasks", []):
        status = row.get("status")
        if status not in {"COMPLETED", "FAILED"}:
            continue
        details = [f"Recorded task status: {status}."]
        if row.get("checkpoint"):
            details.append("Checkpoint: " + str(row["checkpoint"]))
        if row.get("next_action"):
            details.append("Recorded next action: " + str(row["next_action"]))
        candidates.append(_candidate(
            "tasks", row["task_id"], row.get("title") or "Untitled task",
            " ".join(details), "SUCCESS_EPISODE_CANDIDATE" if status == "COMPLETED" else "FAILURE_EPISODE_CANDIDATE",
            limitations=["Task status is not proof of outcome quality; inspect linked artifacts and verification."],
            created_at=row.get("updated_at"),
        ))

    for row in snapshot.get("decisions", []):
        rationale = (row.get("rationale") or "").strip()
        if not rationale:
            continue
        candidates.append(_candidate(
            "decisions", row["decision_id"], row.get("subject") or "Untitled decision",
            f"Decision: {row.get('decision')}. Rationale: {rationale}",
            "DECISION_PATTERN_CANDIDATE", evidence_refs=row.get("evidence_refs"),
            limitations=["Decision rationale may be incomplete or superseded; verify referenced evidence and current validity."],
            created_at=row.get("created_at"),
        ))

    # Evaluations, adjudications, and change events remain evidence/context, not reusable strategies.
    return sorted(candidates, key=lambda item: (item["source_type"], item["source_id"], item["candidate_id"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/auren.sqlite")
    parser.add_argument("--limit-per-table", type=int, default=500)
    parser.add_argument("--output", help="Optional JSONL path; omitted means stdout.")
    args = parser.parse_args()
    with KnowledgeAdapter(args.db) as adapter:
        snapshot = adapter.read_experiences(args.limit_per_table)
    candidates = extract_candidates(snapshot)
    stream = open(args.output, "w", encoding="utf-8") if args.output else sys.stdout
    try:
        for candidate in candidates:
            stream.write(json.dumps(candidate, ensure_ascii=False, sort_keys=True) + "\n")
    finally:
        if args.output:
            stream.close()
    print(json.dumps({"candidate_count": len(candidates), "source_counts": {
        key: len(value) for key, value in snapshot.items()
    }, "promotion_authorized": False}, ensure_ascii=False), file=sys.stderr)


if __name__ == "__main__":
    main()
