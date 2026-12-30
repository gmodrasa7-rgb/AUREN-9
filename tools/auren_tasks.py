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

def validate_context_retrieval(context):
    """Validate context provenance before a task can leave PROPOSED."""
    if not isinstance(context, dict):
        raise ValueError("evidence-gate: context_retrieval must be an object")
    outcome = context.get("outcome")
    if outcome not in {"FOUND", "NOT_FOUND"}:
        raise ValueError("evidence-gate: context outcome must be FOUND or a completed NOT_FOUND search; NOT_RETRIEVED/ACCESS_BLOCKED fail closed")
    if context.get("search_completed") is not True:
        raise ValueError("evidence-gate: context search must be explicitly completed")
    searched = context.get("searched_sources")
    if not isinstance(searched, list) or not searched or any(not isinstance(x, str) or not x.strip() for x in searched):
        raise ValueError("evidence-gate: searched_sources must list the repositories or records actually checked")
    if not isinstance(context.get("retrieval_method"), str) or not context["retrieval_method"].strip():
        raise ValueError("evidence-gate: retrieval_method is required")
    if context.get("scope_match") is not True:
        raise ValueError("evidence-gate: context search scope must match the task")
    if outcome == "FOUND":
        refs = context.get("source_refs")
        if not isinstance(refs, list) or not refs or any(not isinstance(x, str) or not x.strip() for x in refs):
            raise ValueError("evidence-gate: FOUND context requires source_refs")
        if context.get("record_state") != "CURRENT":
            raise ValueError("evidence-gate: stale, superseded, expired, poisoned, or contradictory context must be adjudicated before progression")
    elif context.get("record_state") not in {None, "NONE"}:
        raise ValueError("evidence-gate: NOT_FOUND context must use record_state NONE")
    return context


def gate(con, task_id, target, supplied):
    required = {
        "INVESTIGATED": ("INVESTIGATION", ("sources", "search_scope", "prior_work_reviewed", "context_retrieval")),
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
    if target == "INVESTIGATED":
        if receipt["prior_work_reviewed"] is not True or not isinstance(receipt["sources"], list) or not receipt["sources"]:
            raise ValueError("evidence-gate: INVESTIGATED requires reviewed prior work and a non-empty source list")
        validate_context_retrieval(receipt["context_retrieval"])
    if target == "DESIGNED":
        task = con.execute("SELECT acceptance_json FROM execution_tasks WHERE task_id=?", (task_id,)).fetchone()
        if receipt["acceptance_criteria"] != json.loads(task["acceptance_json"]):
            raise ValueError("evidence-gate: design acceptance_criteria must exactly match task acceptance criteria")
    if target == "IMPLEMENTED" and not isinstance(receipt["changed_paths"], list):
        raise ValueError("evidence-gate: changed_paths must be a list")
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

def next_task(a):
    """Return the next evidence-gated action for pending work."""
    next_steps = {
        "PROPOSED": ("INVESTIGATED", "recover prior work; verify context freshness, scope, and primary sources", "INVESTIGATION"),
        "INVESTIGATED": ("DESIGNED", "freeze acceptance criteria, competing hypothesis, and falsification test", "DESIGN"),
        "DESIGNED": ("IMPLEMENTED", "make the smallest authorized change", "IMPLEMENTATION"),
        "IMPLEMENTED": ("TESTED", "run focused and regression tests; retain immutable output", "TEST"),
        "TESTED": ("VERIFIED", "obtain independent verification against every acceptance criterion", "VERIFICATION"),
        "VERIFIED": ("COMMITTED", "commit the verified change", "COMMIT"),
        "COMMITTED": ("PERSISTED", "read back the remote object and compare its digest", "PERSISTENCE"),
        "BLOCKED": (None, "resolve the recorded blocker, then resume only to the saved state", None),
    }
    terminal = {"PERSISTED", "FAILED", "CANCELLED"}
    with connect(a.db) as con:
        if a.task:
            rows = con.execute("SELECT * FROM execution_tasks WHERE task_id=?", (a.task,)).fetchall()
        else:
            rows = con.execute(
                "SELECT * FROM execution_tasks WHERE state NOT IN ('PERSISTED','FAILED','CANCELLED') ORDER BY updated_at, created_at"
            ).fetchall()
        tasks = []
        for row in rows:
            item = dict(row)
            item["acceptance"] = json.loads(item.pop("acceptance_json"))
            state = item["state"]
            if state in terminal:
                item.update(next_state=None, next_action="terminal; no automatic continuation", required_receipt_stage=None)
            else:
                target, action, stage = next_steps[state]
                item.update(next_state=target, next_action=action, required_receipt_stage=stage)
            if state == "BLOCKED":
                block = con.execute(
                    "SELECT resume_state,blocker FROM execution_task_blocks WHERE task_id=?",
                    (item["task_id"],),
                ).fetchone()
                item["resume_state"] = block["resume_state"] if block else None
                item["blocker"] = block["blocker"] if block else item.get("last_error")
            tasks.append(item)
    return {"count": len(tasks), "tasks": tasks}

def build_parser():
    p = argparse.ArgumentParser(description=__doc__); sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("init"); q.add_argument("--db", default="data/auren.sqlite")
    q = sub.add_parser("create"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--objective", required=True); q.add_argument("--implementer-id", required=True); q.add_argument("--idempotency-key", required=True); q.add_argument("--repo", default=""); q.add_argument("--base-ref", default=""); q.add_argument("--base-sha", default=""); q.add_argument("--acceptance-json", default="[]")
    q = sub.add_parser("receipt"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task", required=True); q.add_argument("--stage", required=True, choices=["INVESTIGATION","DESIGN","IMPLEMENTATION","TEST","VERIFICATION","COMMIT","PERSISTENCE","FAILURE"]); q.add_argument("--payload-json", required=True)
    q = sub.add_parser("transition"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task", required=True); q.add_argument("--to-state", required=True, choices=sorted(STATES)); q.add_argument("--evidence-json", default="{}")
    q = sub.add_parser("show"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task", required=True)
    q = sub.add_parser("next"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task", default="")
    return p

def main():
    a = build_parser().parse_args()
    if a.cmd == "init": result = initialize(a.db)
    elif a.cmd == "create": result = create_task(a)
    elif a.cmd == "receipt": result = add_receipt(a)
    elif a.cmd == "transition": result = transition(a)
    elif a.cmd == "next": result = next_task(a)
    else: result = show_task(a)
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    try: main()
    except Exception as exc:
        print(json.dumps({"status":"ERROR","error_type":type(exc).__name__,"error":str(exc)},ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
