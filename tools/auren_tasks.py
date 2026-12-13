#!/usr/bin/env python3
"""Durable, evidence-gated task lifecycle for AUREN-9 (stdlib only)."""
from __future__ import annotations
import argparse
import hashlib
import json
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from purpose_drift_gate import evaluate_record

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"
STATES = {"PROPOSED", "INVESTIGATED", "DESIGNED", "IMPLEMENTED", "TESTED", "VERIFIED", "COMMITTED", "PERSISTED", "BLOCKED", "FAILED", "CANCELLED"}
TRANSITIONS = {
    "PROPOSED": {"INVESTIGATED", "BLOCKED", "CANCELLED"},
    "INVESTIGATED": {"DESIGNED", "BLOCKED", "CANCELLED"},
    "DESIGNED": {"IMPLEMENTED", "BLOCKED", "CANCELLED"},
    "IMPLEMENTED": {"TESTED", "BLOCKED", "FAILED"},
    "TESTED": {"VERIFIED", "IMPLEMENTED", "BLOCKED", "FAILED"},
    "VERIFIED": {"COMMITTED", "BLOCKED", "FAILED"},
    "COMMITTED": {"PERSISTED", "BLOCKED"},
    "BLOCKED": {"PROPOSED", "INVESTIGATED", "DESIGNED", "IMPLEMENTED", "TESTED", "VERIFIED", "COMMITTED", "CANCELLED"},
    "FAILED": set(), "PERSISTED": set(), "CANCELLED": set(),
}

def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

def digest_text(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def connect(path):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(p), timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=30000")
    return con

def initialize(path):
    if not SCHEMA.exists():
        raise FileNotFoundError(f"schema not found: {SCHEMA}")
    with connect(path) as con:
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        violations = con.execute("PRAGMA foreign_key_check").fetchall()
    if integrity != "ok" or violations:
        raise RuntimeError(f"database validation failed: integrity={integrity}, fk={len(violations)}")
    return {"database": str(path), "integrity_check": integrity, "foreign_key_violations": len(violations)}

def add_event(con, task_id, old_state, new_state, action, payload):
    seq = con.execute("SELECT COALESCE(MAX(sequence),0)+1 FROM execution_events WHERE task_id=?", (task_id,)).fetchone()[0]
    con.execute("INSERT INTO execution_events(event_id,task_id,sequence,from_state,to_state,action,payload_json,created_at) VALUES(?,?,?,?,?,?,?,?)",
                ("evt_" + uuid.uuid4().hex, task_id, seq, old_state, new_state, action, canonical_json(payload), now()))

def create_task(a):
    acceptance = json.loads(a.acceptance_json or "[]")
    if not isinstance(acceptance, list):
        raise ValueError("acceptance-json must be a JSON array")
    if not acceptance or any(not isinstance(x, str) or not x.strip() for x in acceptance):
        raise ValueError("acceptance-json must contain at least one non-empty string criterion")
    request = {"objective": a.objective, "implementer_id": a.implementer_id, "repo": a.repo, "base_ref": a.base_ref, "base_sha": a.base_sha, "acceptance": acceptance}
    request_hash = digest_text(canonical_json(request))
    task_id = "tsk_" + uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        con.execute("BEGIN IMMEDIATE")
        old = con.execute("SELECT task_id,request_hash FROM execution_tasks WHERE idempotency_key=?", (a.idempotency_key,)).fetchone()
        if old:
            if old["request_hash"] != request_hash:
                raise ValueError("idempotency-key-conflict: same key was used with different task content")
            result = {"task_id": old["task_id"], "status": "EXISTING", "idempotent_replay": True}
        else:
            con.execute("INSERT INTO execution_tasks(task_id,idempotency_key,request_hash,objective,implementer_id,canonical_repo,base_ref,base_sha,acceptance_json,state,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (task_id, a.idempotency_key, request_hash, a.objective, a.implementer_id, a.repo, a.base_ref, a.base_sha, canonical_json(acceptance), "PROPOSED", now(), now()))
            add_event(con, task_id, None, "PROPOSED", "TASK_CREATED", request)
            result = {"task_id": task_id, "status": "CREATED", "idempotent_replay": False}
    return result

def add_receipt(a):
    payload = json.loads(a.payload_json)
    if not isinstance(payload, dict):
        raise ValueError("receipt payload must be a JSON object")
    raw = canonical_json(payload)
    rid = "rcp_" + uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        con.execute("BEGIN IMMEDIATE")
        task = con.execute("SELECT state FROM execution_tasks WHERE task_id=?", (a.task,)).fetchone()
        if not task:
            raise ValueError("task not found")
        con.execute("INSERT INTO execution_receipts(receipt_id,task_id,stage,payload_json,payload_sha256,recorded_at) VALUES(?,?,?,?,?,?)",
                    (rid, a.task, a.stage.upper(), raw, digest_text(raw), now()))
        add_event(con, a.task, task["state"], task["state"], "RECEIPT_RECORDED", {"receipt_id": rid, "stage": a.stage.upper(), "payload_sha256": digest_text(raw)})
    return {"receipt_id": rid, "task_id": a.task, "stage": a.stage.upper(), "payload_sha256": digest_text(raw)}

def latest_receipt(con, task_id, stage):
    row = con.execute("SELECT payload_json FROM execution_receipts WHERE task_id=? AND stage=? ORDER BY recorded_at DESC,rowid DESC LIMIT 1", (task_id, stage)).fetchone()
    return json.loads(row[0]) if row else None

def purpose_scope_digest(con, task_id, target, receipt):
    task = con.execute(
        "SELECT objective,canonical_repo,base_ref,base_sha,acceptance_json FROM execution_tasks WHERE task_id=?",
        (task_id,),
    ).fetchone()
    if not task:
        raise ValueError("purpose-gate: task not found for scope binding")
    stage_evidence = {
        key: value for key, value in receipt.items()
        if key not in {"purpose_gate", "purpose_gate_result"}
    }
    binding = {
        "task_id": task_id,
        "target_state": target,
        "objective": task["objective"],
        "repo": task["canonical_repo"],
        "base_ref": task["base_ref"],
        "base_sha": task["base_sha"],
        "acceptance": json.loads(task["acceptance_json"]),
        "stage_evidence": stage_evidence,
    }
    return digest_text(canonical_json(binding))


def purpose_binding(a):
    payload = json.loads(a.evidence_json or "{}")
    if not isinstance(payload, dict):
        raise ValueError("evidence-json must be a JSON object")
    with connect(a.db) as con:
        digest = purpose_scope_digest(con, a.task, a.to_state.upper(), payload)
    return {
        "task_id": a.task,
        "target_state": a.to_state.upper(),
        "scope_digest": digest,
        "note": "Bind the six-question record to this exact task, target transition, and stage evidence. Recompute after any change.",
    }

def gate(con, task_id, target, supplied):
    required = {
        "INVESTIGATED": ("INVESTIGATION", ("sources", "search_scope", "prior_work_reviewed")),
        "DESIGNED": ("DESIGN", ("acceptance_criteria", "falsification_test", "competing_hypothesis")),
        "IMPLEMENTED": ("IMPLEMENTATION", ("changed_paths", "change_summary")),
        "TESTED": ("TEST", ("command", "exit_code", "environment", "output_sha256", "output_reference")),
        "VERIFIED": ("VERIFICATION", ("verifier_id", "verifier_role", "verification_method", "evidence_refs", "acceptance_results")),
        "COMMITTED": ("COMMIT", ("commit_sha", "commit_url")),
        "PERSISTED": ("PERSISTENCE", ("expected_sha256", "observed_sha256", "readback_reference")),
    }
    if target not in required:
        return
    stage, keys = required[target]
    receipt = supplied or latest_receipt(con, task_id, stage)
    if not receipt:
        raise ValueError(f"evidence-gate: {target} requires a {stage} receipt")
    missing = [key for key in keys if key not in receipt or receipt[key] in (None, "", [])]
    if missing:
        raise ValueError(f"evidence-gate: {target} receipt missing fields: {', '.join(missing)}")
    if target == "INVESTIGATED" and (receipt["prior_work_reviewed"] is not True or not isinstance(receipt["sources"], list) or not receipt["sources"]):
        raise ValueError("evidence-gate: INVESTIGATED requires reviewed prior work and a non-empty source list")
    if target in ("INVESTIGATED", "DESIGNED", "IMPLEMENTED", "COMMITTED", "PERSISTED"):
        purpose_record = receipt.get("purpose_gate")
        if not isinstance(purpose_record, dict):
            raise ValueError("purpose-gate: " + target + " requires an embedded six-question purpose_gate record")
        if purpose_record.get("task_id") != task_id:
            raise ValueError("purpose-gate: record task_id must match the execution task")
        expected_scope_digest = purpose_scope_digest(con, task_id, target, receipt)
        if purpose_record.get("scope_digest") != expected_scope_digest:
            raise ValueError("purpose-gate: scope_digest mismatch; record is stale or bound to different task evidence")
        purpose_result = evaluate_record(purpose_record)
        if not purpose_result["scope_expansion_allowed"]:
            raise ValueError("purpose-gate: task cannot enter " + target + "; decision=" + purpose_result["decision"])
        receipt = dict(receipt)
        receipt["purpose_gate_result"] = purpose_result

    if target == "DESIGNED":
        task = con.execute("SELECT acceptance_json FROM execution_tasks WHERE task_id=?", (task_id,)).fetchone()
        if receipt["acceptance_criteria"] != json.loads(task["acceptance_json"]):
            raise ValueError("evidence-gate: design acceptance_criteria must exactly match task acceptance criteria")
    if target == "IMPLEMENTED":
        changed_paths = receipt["changed_paths"]
        if not isinstance(changed_paths, list) or not changed_paths:
            raise ValueError("evidence-gate: changed_paths must be a non-empty list")
        if any(
            not isinstance(path, str)
            or not path.strip()
            or path != path.strip()
            or path.startswith("/")
            or "\\" in path
            or ".." in path.split("/")
            for path in changed_paths
        ):
            raise ValueError("evidence-gate: changed_paths must contain normalized repository-relative paths")
        if len(set(changed_paths)) != len(changed_paths):
            raise ValueError("evidence-gate: changed_paths must not contain duplicates")
        if not isinstance(receipt["change_summary"], str) or not receipt["change_summary"].strip():
            raise ValueError("evidence-gate: change_summary must be non-empty")
    if target == "TESTED" and (not isinstance(receipt["exit_code"], int) or isinstance(receipt["exit_code"], bool) or receipt["exit_code"] != 0):
        raise ValueError("evidence-gate: TESTED requires integer exit_code=0")
    if target in {"TESTED", "PERSISTED"}:
        for key in (["output_sha256"] if target == "TESTED" else ["expected_sha256", "observed_sha256"]):
            value = str(receipt[key]).lower()
            if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
                raise ValueError(f"evidence-gate: {key} must be a 64-character SHA-256")
    if target == "VERIFIED":
        task = con.execute("SELECT implementer_id,acceptance_json FROM execution_tasks WHERE task_id=?", (task_id,)).fetchone()
        if receipt["verifier_id"] == task["implementer_id"]:
            raise ValueError("evidence-gate: verifier_id must differ from implementer_id")
        results = receipt["acceptance_results"]
        if not isinstance(results, list):
            raise ValueError("evidence-gate: acceptance_results must be a list")
        expected = json.loads(task["acceptance_json"])
        passed = {item.get("criterion") for item in results if isinstance(item, dict) and item.get("result") == "PASS" and item.get("evidence_ref")}
        missing_criteria = [criterion for criterion in expected if criterion not in passed]
        if missing_criteria:
            raise ValueError("evidence-gate: missing independent PASS evidence for criteria: " + "; ".join(missing_criteria))
    if target == "PERSISTED" and receipt["expected_sha256"].lower() != receipt["observed_sha256"].lower():
        raise ValueError("evidence-gate: read-back digest mismatch; PERSISTED is not allowed")
    if target == "COMMITTED" and not (len(str(receipt["commit_sha"])) == 40 and all(c in "0123456789abcdef" for c in str(receipt["commit_sha"]).lower())):
        raise ValueError("evidence-gate: commit_sha must be a 40-character Git SHA")
    return receipt

def transition(a):
    target = a.to_state.upper()
    if target not in STATES:
        raise ValueError("unknown target state")
    payload = json.loads(a.evidence_json or "{}")
    if not isinstance(payload, dict):
        raise ValueError("evidence-json must be a JSON object")
    with connect(a.db) as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT state FROM execution_tasks WHERE task_id=?", (a.task,)).fetchone()
        if not row:
            raise ValueError("task not found")
        old = row["state"]
        if target not in TRANSITIONS[old]:
            raise ValueError(f"invalid transition: {old} -> {target}")
        if old == "BLOCKED":
            block = con.execute("SELECT resume_state FROM execution_task_blocks WHERE task_id=?", (a.task,)).fetchone()
            if not block:
                raise ValueError("blocked task has no recorded resume state")
            if target != block["resume_state"] and target != "CANCELLED":
                raise ValueError(f"blocked task may resume only to {block['resume_state']}, not {target}")
        if target == "BLOCKED" and not payload.get("blocker"):
            raise ValueError("BLOCKED requires evidence-json.blocker")
        if target == "FAILED" and not payload.get("failure"):
            raise ValueError("FAILED requires evidence-json.failure")
        if target == "CANCELLED" and not payload.get("reason"):
            raise ValueError("CANCELLED requires evidence-json.reason")
        if target == "BLOCKED":
            payload["resume_state"] = old
            con.execute("INSERT INTO execution_task_blocks(task_id,resume_state,blocker,created_at) VALUES(?,?,?,?)",
                        (a.task, old, payload["blocker"], now()))
        evidence = gate(con, a.task, target, payload if target in {"INVESTIGATED","DESIGNED","IMPLEMENTED","TESTED","VERIFIED","COMMITTED","PERSISTED"} else None)
        event_payload = payload
        if target in {"INVESTIGATED","DESIGNED","IMPLEMENTED","TESTED","VERIFIED","COMMITTED","PERSISTED"}:
            stage = {"INVESTIGATED":"INVESTIGATION","DESIGNED":"DESIGN","IMPLEMENTED":"IMPLEMENTATION","TESTED":"TEST","VERIFIED":"VERIFICATION","COMMITTED":"COMMIT","PERSISTED":"PERSISTENCE"}[target]
            raw = canonical_json(evidence)
            receipt_id = "rcp_" + uuid.uuid4().hex[:20]
            receipt_hash = digest_text(raw)
            con.execute("INSERT INTO execution_receipts(receipt_id,task_id,stage,payload_json,payload_sha256,recorded_at) VALUES(?,?,?,?,?,?)",
                        (receipt_id, a.task, stage, raw, receipt_hash, now()))
            event_payload = {"evidence": evidence, "receipt_id": receipt_id, "receipt_sha256": receipt_hash}
        add_event(con, a.task, old, target, "STATE_TRANSITION", event_payload)
        con.execute("UPDATE execution_tasks SET state=?,updated_at=?,last_error=? WHERE task_id=?", (target, now(), payload.get("failure") or payload.get("blocker") or "", a.task))
        if old == "BLOCKED":
            con.execute("DELETE FROM execution_task_blocks WHERE task_id=?", (a.task,))
    return {"task_id": a.task, "from": old, "to": target, "status": "TRANSITIONED"}

def show_task(a):
    with connect(a.db) as con:
        task = con.execute("SELECT * FROM execution_tasks WHERE task_id=?", (a.task,)).fetchone()
        if not task: raise ValueError("task not found")
        events = con.execute("SELECT sequence,from_state,to_state,action,payload_json,created_at FROM execution_events WHERE task_id=? ORDER BY sequence", (a.task,)).fetchall()
        receipts = con.execute("SELECT receipt_id,stage,payload_sha256,recorded_at FROM execution_receipts WHERE task_id=? ORDER BY recorded_at,rowid", (a.task,)).fetchall()
    result = dict(task)
    result["acceptance"] = json.loads(result.pop("acceptance_json"))
    result["events"] = [{**dict(x), "payload": json.loads(x["payload_json"])} for x in events]
    for x in result["events"]: x.pop("payload_json", None)
    result["receipts"] = [dict(x) for x in receipts]
    return result

def build_parser():
    p = argparse.ArgumentParser(description=__doc__); sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("init"); q.add_argument("--db", default="data/auren.sqlite")
    q = sub.add_parser("create"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--objective", required=True); q.add_argument("--implementer-id", required=True); q.add_argument("--idempotency-key", required=True); q.add_argument("--repo", default=""); q.add_argument("--base-ref", default=""); q.add_argument("--base-sha", default=""); q.add_argument("--acceptance-json", default="[]")
    q = sub.add_parser("receipt"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task", required=True); q.add_argument("--stage", required=True, choices=["INVESTIGATION","DESIGN","IMPLEMENTATION","TEST","VERIFICATION","COMMIT","PERSISTENCE","FAILURE"]); q.add_argument("--payload-json", required=True)
    q = sub.add_parser("purpose-binding"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task", required=True); q.add_argument("--to-state", required=True, choices=["INVESTIGATED","DESIGNED","IMPLEMENTED","COMMITTED","PERSISTED"]); q.add_argument("--evidence-json", default="{}")
    q = sub.add_parser("transition"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task", required=True); q.add_argument("--to-state", required=True, choices=sorted(STATES)); q.add_argument("--evidence-json", default="{}")
    q = sub.add_parser("show"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task", required=True)
    return p

def main():
    a = build_parser().parse_args()
    if a.cmd == "init": result = initialize(a.db)
    elif a.cmd == "create": result = create_task(a)
    elif a.cmd == "receipt": result = add_receipt(a)
    elif a.cmd == "purpose-binding": result = purpose_binding(a)
    elif a.cmd == "transition": result = transition(a)
    else: result = show_task(a)
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    try: main()
    except Exception as exc:
        print(json.dumps({"status":"ERROR","error_type":type(exc).__name__,"error":str(exc)},ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
