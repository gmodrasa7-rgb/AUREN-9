#!/usr/bin/env python3
"""Independent structural/evidence audit for AUREN-9 execution ledger (stdlib only)."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sqlite3
from pathlib import Path

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
GIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
COMPLETE_STATES = {"PERSISTED"}
REQUIRED_STAGES = {
    "INVESTIGATED": "INVESTIGATION",
    "DESIGNED": "DESIGN",
    "IMPLEMENTED": "IMPLEMENTATION",
    "TESTED": "TEST",
    "VERIFIED": "VERIFICATION",
    "COMMITTED": "COMMIT",
    "PERSISTED": "PERSISTENCE",
}

def _json_object(raw, label, findings):
    try:
        value = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        findings.append(f"{label}: invalid JSON ({exc})")
        return {}
    if not isinstance(value, dict):
        findings.append(f"{label}: expected JSON object")
        return {}
    return value

def audit_task(db_path: str, task_id: str) -> dict:
    findings, warnings = [], []
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            findings.append(f"SQLite integrity_check={integrity}")
        fk = con.execute("PRAGMA foreign_key_check").fetchall()
        if fk:
            findings.append(f"foreign_key_check returned {len(fk)} violation(s)")
        task = con.execute("SELECT * FROM execution_tasks WHERE task_id=?", (task_id,)).fetchone()
        if not task:
            return {"task_id": task_id, "verdict": "FAIL", "findings": ["task not found"], "warnings": []}
        events = con.execute(
            "SELECT sequence,from_state,to_state,action,payload_json FROM execution_events WHERE task_id=? ORDER BY sequence",
            (task_id,),
        ).fetchall()
        receipts = con.execute(
            "SELECT receipt_id,stage,payload_json,payload_sha256 FROM execution_receipts WHERE task_id=? ORDER BY recorded_at,rowid",
            (task_id,),
        ).fetchall()
        acceptance = _json_object(task["acceptance_json"], "acceptance_json", findings)
        if not isinstance(acceptance, dict):
            # Current schema stores an array; json.loads is handled separately below.
            try:
                acceptance = json.loads(task["acceptance_json"])
            except Exception:
                acceptance = []
        if not isinstance(acceptance, list):
            findings.append("acceptance criteria must be a JSON array")
            acceptance = []

        state = None
        for expected_seq, event in enumerate(events, 1):
            if event["sequence"] != expected_seq:
                findings.append(f"event sequence gap: expected {expected_seq}, got {event['sequence']}")
            _json_object(event["payload_json"], f"event {event['sequence']} payload", findings)
            if event["action"] == "TASK_CREATED":
                if expected_seq != 1 or event["to_state"] != "PROPOSED" or event["from_state"] is not None:
                    findings.append("invalid TASK_CREATED event")
                state = "PROPOSED"
            elif event["action"] == "STATE_TRANSITION":
                if event["from_state"] != state:
                    findings.append(f"event {expected_seq}: from_state does not match reconstructed state")
                state = event["to_state"]
            elif event["action"] == "RECEIPT_RECORDED":
                if event["from_state"] != state or event["to_state"] != state:
                    findings.append(f"event {expected_seq}: receipt event changed or mismatched task state")
            else:
                warnings.append(f"event {expected_seq}: unknown action {event['action']}")
        if not events:
            findings.append("execution event history is empty")
        if state != task["state"]:
            findings.append(f"task state mismatch: ledger={task['state']} reconstructed={state}")

        by_stage = {}
        for receipt in receipts:
            raw = receipt["payload_json"]
            actual = hashlib.sha256(raw.encode("utf-8")).hexdigest()
            if actual != receipt["payload_sha256"]:
                findings.append(f"receipt {receipt['receipt_id']}: SHA-256 mismatch")
            payload = _json_object(raw, f"receipt {receipt['receipt_id']}", findings)
            by_stage[receipt["stage"]] = payload

        current = task["state"]
        if current in COMPLETE_STATES:
            for state_name, stage in REQUIRED_STAGES.items():
                if state_name in {"INVESTIGATED", "DESIGNED", "IMPLEMENTED", "TESTED", "VERIFIED", "COMMITTED", "PERSISTED"} and stage not in by_stage:
                    findings.append(f"missing required {stage} receipt")
        if current in {"TESTED", "VERIFIED", "COMMITTED", "PERSISTED"}:
            test = by_stage.get("TEST", {})
            if test.get("exit_code") != 0:
                findings.append("TEST receipt does not establish exit_code=0")
            if not isinstance(test.get("command"), str) or not test["command"].strip():
                findings.append("TEST receipt lacks command")
            if not isinstance(test.get("environment"), str) or not test["environment"].strip():
                findings.append("TEST receipt lacks environment")
            if not SHA256_RE.fullmatch(str(test.get("output_sha256", ""))):
                warnings.append("TEST receipt lacks immutable output_sha256; test execution cannot be independently reproduced from this ledger")
        if current in {"VERIFIED", "COMMITTED", "PERSISTED"}:
            verify = by_stage.get("VERIFICATION", {})
            verifier = verify.get("verifier_id")
            if not verifier or not verify.get("verifier_role") or not verify.get("verification_method"):
                warnings.append("verification lacks independent verifier identity/role/method")
            if verify.get("independent_check") is not True:
                findings.append("verification does not assert independent_check=true")
            results = verify.get("acceptance_results")
            if not isinstance(results, (list, dict)) or not results:
                warnings.append("criterion-level acceptance_results missing")
            elif isinstance(results, list) and any(not (x is True or (isinstance(x, dict) and x.get("result") == "PASS")) for x in results):
                findings.append("one or more acceptance results are not PASS")
            elif isinstance(results, dict) and any(v is not True and v != "PASS" for v in results.values()):
                findings.append("one or more acceptance results are not PASS")
            refs = verify.get("evidence_refs")
            if not isinstance(refs, list) or not refs:
                warnings.append("independent verification evidence_refs missing")
            executor = task["created_by"] if "created_by" in task.keys() else None
            if executor and verifier == executor:
                findings.append("verifier identity equals task creator; independence not established")
        if current in {"COMMITTED", "PERSISTED"}:
            commit = by_stage.get("COMMIT", {})
            if not GIT_SHA_RE.fullmatch(str(commit.get("commit_sha", ""))):
                findings.append("COMMIT receipt lacks valid 40-character commit SHA")
            if not str(commit.get("commit_url", "")).startswith("https://"):
                findings.append("COMMIT receipt lacks canonical HTTPS URL")
        if current == "PERSISTED":
            persistence = by_stage.get("PERSISTENCE", {})
            if persistence.get("readback_match") is not True:
                findings.append("PERSISTENCE receipt does not establish readback_match=true")
            expected = persistence.get("expected_sha256")
            observed = persistence.get("readback_sha256")
            if not SHA256_RE.fullmatch(str(expected or "")) or not SHA256_RE.fullmatch(str(observed or "")):
                warnings.append("persistence lacks expected/read-back SHA-256 digests")
            elif expected != observed:
                findings.append("persistence expected/read-back digests differ")
            if not persistence.get("readback_reference"):
                findings.append("PERSISTENCE receipt lacks readback_reference")

        if findings:
            verdict = "FAIL"
        elif warnings or current != "PERSISTED":
            verdict = "INDETERMINATE"
        else:
            verdict = "PASS"
        return {
            "task_id": task_id,
            "state": current,
            "verdict": verdict,
            "acceptance_criteria_count": len(acceptance),
            "event_count": len(events),
            "receipt_count": len(receipts),
            "findings": findings,
            "warnings": warnings,
            "limits": ["This audit validates ledger consistency and evidence completeness, not the truth of caller-supplied evidence or the actual external system state."],
        }
    finally:
        con.close()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/auren.sqlite")
    parser.add_argument("--task", required=True)
    args = parser.parse_args()
    result = audit_task(args.db, args.task)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["verdict"] == "PASS" else 2 if result["verdict"] == "INDETERMINATE" else 1)

if __name__ == "__main__":
    main()
