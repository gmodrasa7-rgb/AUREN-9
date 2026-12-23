#!/usr/bin/env python3
"""Structural IVS-0R audit for AUREN execution records (stdlib only).

This tool can FAIL inconsistent evidence. It deliberately cannot return PASS:
caller-supplied receipts and remote-state references are not independently
authenticated or re-executed by this local process.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sqlite3

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
GIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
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
REQUIRED_STAGES = {
    "INVESTIGATED": "INVESTIGATION", "DESIGNED": "DESIGN",
    "IMPLEMENTED": "IMPLEMENTATION", "TESTED": "TEST",
    "VERIFIED": "VERIFICATION", "COMMITTED": "COMMIT",
    "PERSISTED": "PERSISTENCE",
}
REQUIRED_TRIGGERS = {
    "execution_tasks_state_guard",
    "execution_events_no_update",
    "execution_events_no_delete",
    "execution_receipts_no_update",
    "execution_receipts_no_delete",
}
REQUIRED_TRIGGER_SQL = {
    "execution_tasks_state_guard": (
        "before update of state on execution_tasks",
        "new.state <> old.state",
        "raise(abort",
    ),
    "execution_events_no_update": (
        "before update on execution_events",
        "raise(abort",
    ),
    "execution_events_no_delete": (
        "before delete on execution_events",
        "raise(abort",
    ),
    "execution_receipts_no_update": (
        "before update on execution_receipts",
        "raise(abort",
    ),
    "execution_receipts_no_delete": (
        "before delete on execution_receipts",
        "raise(abort",
    ),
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

def _sha256(value):
    return isinstance(value, str) and bool(SHA256_RE.fullmatch(value.lower()))

def _probe_trigger_rejection(con, label, insert_sql, insert_params, mutation_sql, mutation_params, findings):
    """Verify a trigger only after the probe row was inserted successfully."""
    savepoint = "ivs0r_probe"
    con.execute(f"SAVEPOINT {savepoint}")
    try:
        try:
            con.execute(insert_sql, insert_params)
        except sqlite3.DatabaseError as exc:
            findings.append(
                f"integrity trigger behavior probe unavailable: {label}: "
                f"probe row insertion failed: {exc}"
            )
            return
        try:
            con.execute(mutation_sql, mutation_params)
        except sqlite3.IntegrityError:
            return
        except sqlite3.DatabaseError as exc:
            findings.append(
                f"integrity trigger behavior probe unavailable: {label}: "
                f"mutation attempt failed for another database error: {exc}"
            )
        else:
            findings.append(
                f"integrity trigger behavior failure: {label} allowed a forbidden mutation"
            )
    finally:
        con.execute(f"ROLLBACK TO {savepoint}")
        con.execute(f"RELEASE {savepoint}")
def audit_task(db_path: str, task_id: str) -> dict:
    findings, warnings = [], []
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        # Treat the source file as untrusted input and enforce read-only audit access.
        con.execute("PRAGMA trusted_schema=OFF")
        con.execute("PRAGMA query_only=ON")
        trigger_rows = con.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='trigger'"
        ).fetchall()
        trigger_sql = {row["name"]: (row["sql"] or "") for row in trigger_rows}
        installed_triggers = set(trigger_sql)
        missing_triggers = sorted(REQUIRED_TRIGGERS - installed_triggers)
        for name in missing_triggers:
            findings.append(f"required integrity trigger is missing: {name}")
        for name, required_fragments in REQUIRED_TRIGGER_SQL.items():
            if name not in trigger_sql:
                continue
            # Stored SQL comments are not executable trigger logic.
            executable_sql = re.sub(r"\x27(?:\x27\x27|[^\x27])*\x27|/\*.*?\*/|--[^\n]*", " ", trigger_sql[name], flags=re.S)
            normalized_sql = re.sub(r"\s+", " ", executable_sql.lower())
            if any(fragment not in normalized_sql for fragment in required_fragments):
                findings.append(f"integrity trigger definition mismatch: {name}")

        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            findings.append(f"SQLite integrity_check={integrity}")
        fk = con.execute("PRAGMA foreign_key_check").fetchall()
        if fk:
            findings.append(f"foreign_key_check returned {len(fk)} violation(s)")
        task = con.execute("SELECT * FROM execution_tasks WHERE task_id=?", (task_id,)).fetchone()
        if not task:
            return {"task_id": task_id, "verdict": "FAIL", "structural_status": "FAIL", "findings": ["task not found"], "warnings": []}


        # Exercise triggers on an in-memory snapshot; never write probes to the user's database.
        probe_con = sqlite3.connect(":memory:")
        try:
            probe_con.execute("PRAGMA foreign_keys=ON")
            probe_con.execute("PRAGMA trusted_schema=OFF")
            con.backup(probe_con)
            probe_con.row_factory = sqlite3.Row
            probe_event_id = "ivs0r_probe_" + task_id
            next_sequence = probe_con.execute("SELECT COALESCE(MAX(sequence),0)+1 FROM execution_events WHERE task_id=?", (task_id,)).fetchone()[0]
            probe_event = (probe_event_id, task_id, next_sequence, task["state"], task["state"], "IVS0R_PROBE", "{}", "2000-01-01T00:00:00Z")
            _probe_trigger_rejection(probe_con, "execution_events_no_update",
                "INSERT INTO execution_events(event_id,task_id,sequence,from_state,to_state,action,payload_json,created_at) VALUES(?,?,?,?,?,?,?,?)",
                probe_event, "UPDATE execution_events SET payload_json='{}' WHERE event_id=?", (probe_event_id,), findings)
            _probe_trigger_rejection(probe_con, "execution_events_no_delete",
                "INSERT INTO execution_events(event_id,task_id,sequence,from_state,to_state,action,payload_json,created_at) VALUES(?,?,?,?,?,?,?,?)",
                probe_event, "DELETE FROM execution_events WHERE event_id=?", (probe_event_id,), findings)
            probe_receipt_id = "ivs0r_probe_" + task_id
            probe_receipt = (probe_receipt_id, task_id, "TEST", "{}", "0"*64, "2000-01-01T00:00:00Z")
            _probe_trigger_rejection(probe_con, "execution_receipts_no_update",
                "INSERT INTO execution_receipts(receipt_id,task_id,stage,payload_json,payload_sha256,recorded_at) VALUES(?,?,?,?,?,?)",
                probe_receipt, "UPDATE execution_receipts SET payload_json='{}' WHERE receipt_id=?", (probe_receipt_id,), findings)
            _probe_trigger_rejection(probe_con, "execution_receipts_no_delete",
                "INSERT INTO execution_receipts(receipt_id,task_id,stage,payload_json,payload_sha256,recorded_at) VALUES(?,?,?,?,?,?)",
                probe_receipt, "DELETE FROM execution_receipts WHERE receipt_id=?", (probe_receipt_id,), findings)
            invalid_targets = sorted(set(TRANSITIONS) - TRANSITIONS.get(task["state"], set()) - {task["state"]})
            if invalid_targets:
                probe_con.execute("SAVEPOINT ivs0r_state_probe")
                try:
                    try:
                        probe_con.execute("UPDATE execution_tasks SET state=?,updated_at='2000-01-01T00:00:00Z' WHERE task_id=?", (invalid_targets[0], task_id))
                    except sqlite3.IntegrityError:
                        pass
                    else:
                        findings.append("integrity trigger behavior failure: execution_tasks_state_guard allowed an illegal transition")
                finally:
                    probe_con.execute("ROLLBACK TO ivs0r_state_probe")
                    probe_con.execute("RELEASE ivs0r_state_probe")
        except sqlite3.DatabaseError as exc:
            findings.append(f"integrity trigger behavior probe unavailable: {exc}")
        finally:
            probe_con.close()

        try:
            acceptance = json.loads(task["acceptance_json"])
        except (TypeError, json.JSONDecodeError) as exc:
            findings.append(f"acceptance_json is invalid JSON: {exc}")
            acceptance = []
        if not isinstance(acceptance, list) or not acceptance or any(not isinstance(x, str) or not x.strip() for x in acceptance):
            findings.append("acceptance criteria must be a non-empty array of non-empty strings")
            acceptance = []

        request = {
            "objective": task["objective"],
            "implementer_id": task["implementer_id"],
            "repo": task["canonical_repo"],
            "base_ref": task["base_ref"],
            "base_sha": task["base_sha"],
            "acceptance": acceptance,
        }
        request_hash = hashlib.sha256(json.dumps(request, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        if request_hash != task["request_hash"]:
            findings.append("task request_hash does not match immutable task request fields")

        events = con.execute(
            "SELECT sequence,from_state,to_state,action,payload_json FROM execution_events WHERE task_id=? ORDER BY sequence",
            (task_id,),
        ).fetchall()
        receipts = con.execute(
            "SELECT receipt_id,stage,payload_json,payload_sha256 FROM execution_receipts WHERE task_id=? ORDER BY recorded_at,rowid",
            (task_id,),
        ).fetchall()

        state = None
        blocked_resume_state = None
        for expected_seq, event in enumerate(events, 1):
            if event["sequence"] != expected_seq:
                findings.append(f"event sequence gap: expected {expected_seq}, got {event['sequence']}")
            payload = _json_object(event["payload_json"], f"event {event['sequence']} payload", findings)
            if event["action"] == "TASK_CREATED":
                if expected_seq != 1 or event["to_state"] != "PROPOSED" or event["from_state"] is not None:
                    findings.append("invalid TASK_CREATED event")
                state = "PROPOSED"
            elif event["action"] == "STATE_TRANSITION":
                if event["from_state"] != state:
                    findings.append(f"event {expected_seq}: from_state does not match reconstructed state")
                if event["to_state"] not in TRANSITIONS.get(state, set()):
                    findings.append(f"event {expected_seq}: illegal transition {state} -> {event['to_state']}")
                if event["to_state"] == "BLOCKED":
                    if payload.get("resume_state") != event["from_state"]:
                        findings.append(f"event {expected_seq}: blocked resume_state must equal the state from which it was blocked")
                    blocked_resume_state = payload.get("resume_state")
                elif event["from_state"] == "BLOCKED":
                    if event["to_state"] != blocked_resume_state and event["to_state"] != "CANCELLED":
                        findings.append(f"event {expected_seq}: blocked task resumed to the wrong state")
                    blocked_resume_state = None
                state = event["to_state"]
                if event["to_state"] in REQUIRED_STAGES:
                    receipt_id = payload.get("receipt_id")
                    receipt_hash = payload.get("receipt_sha256")
                    if not receipt_id or not _sha256(receipt_hash):
                        findings.append(f"event {expected_seq}: transition lacks receipt ID or digest")
            elif event["action"] == "RECEIPT_RECORDED":
                if event["from_state"] != state or event["to_state"] != state:
                    findings.append(f"event {expected_seq}: receipt event changed or mismatched task state")
            else:
                findings.append(f"event {expected_seq}: unsupported action {event['action']}")
        if not events:
            findings.append("execution event history is empty")
        if state != task["state"]:
            findings.append(f"task state mismatch: ledger={task['state']} reconstructed={state}")

        try:
            block = con.execute("SELECT resume_state FROM execution_task_blocks WHERE task_id=?", (task_id,)).fetchone()
        except sqlite3.OperationalError:
            block = None
            findings.append("schema v5 execution_task_blocks table is missing")
        if task["state"] == "BLOCKED":
            if not block or block["resume_state"] != blocked_resume_state:
                findings.append("active blocked-task resume state is missing or inconsistent")
        elif block:
            findings.append("non-BLOCKED task retains an active blocked-task record")


        by_stage = {}
        receipt_ids = set()
        receipt_by_id = {}
        receipt_payload_by_id = {}
        referenced_receipts = set()
        allowed_receipt_stages = set(REQUIRED_STAGES.values()) | {"FAILURE"}
        for receipt in receipts:
            raw = receipt["payload_json"]
            actual = hashlib.sha256(raw.encode("utf-8")).hexdigest()
            if actual != receipt["payload_sha256"]:
                findings.append(f"receipt {receipt['receipt_id']}: SHA-256 mismatch")
            if receipt["stage"] not in allowed_receipt_stages:
                findings.append(f"receipt {receipt['receipt_id']}: unsupported stage {receipt['stage']}")
            receipt_ids.add(receipt["receipt_id"])
            receipt_by_id[receipt["receipt_id"]] = receipt
            parsed = _json_object(raw, f"receipt {receipt['receipt_id']}", findings)
            receipt_payload_by_id[receipt["receipt_id"]] = parsed
            by_stage[receipt["stage"]] = parsed

        # Standalone receipts must be referenced by a matching append-only ledger event.
        for event in events:
            if event["action"] != "RECEIPT_RECORDED":
                continue
            payload = _json_object(event["payload_json"], f"event {event['sequence']} payload", findings)
            receipt_id = payload.get("receipt_id")
            if receipt_id not in receipt_ids:
                findings.append(f"event {event['sequence']}: recorded receipt is missing")
                continue
            stored = receipt_by_id[receipt_id]
            if payload.get("stage") != stored["stage"]:
                findings.append(f"event {event['sequence']}: recorded receipt stage does not match stored receipt")
            if payload.get("payload_sha256") != stored["payload_sha256"]:
                findings.append(f"event {event['sequence']}: recorded receipt digest does not match stored receipt")
            referenced_receipts.add(receipt_id)

        # Every transition to an evidence-bearing stage must point to a stored receipt.
        for event in events:
            if event["action"] == "STATE_TRANSITION" and event["to_state"] in REQUIRED_STAGES:
                payload = _json_object(event["payload_json"], f"event {event['sequence']} payload", findings)
                receipt_id = payload.get("receipt_id")
                if receipt_id not in receipt_ids:
                    findings.append(f"event {event['sequence']}: referenced receipt is missing")
                else:
                    referenced_receipts.add(receipt_id)
                    stored = receipt_by_id[receipt_id]
                    expected_stage = REQUIRED_STAGES[event["to_state"]]
                    if stored["stage"] != expected_stage:
                        findings.append(f"event {event['sequence']}: receipt stage does not match transition")
                    if payload.get("receipt_sha256") != stored["payload_sha256"]:
                        findings.append(f"event {event['sequence']}: receipt digest reference does not match stored receipt")
                    embedded = payload.get("evidence")
                    stored_payload = receipt_payload_by_id[receipt_id]
                    if embedded != stored_payload:
                        findings.append(f"event {event['sequence']}: embedded evidence differs from stored receipt")

        for receipt_id in receipt_ids:
            if receipt_id not in referenced_receipts:
                findings.append(f"receipt {receipt_id}: no matching ledger event references this receipt")

        current = task["state"]
        reached = set()
        for event in events:
            if event["action"] == "STATE_TRANSITION":
                reached.add(event["to_state"])
        for state_name, stage in REQUIRED_STAGES.items():
            if state_name in reached and stage not in by_stage:
                findings.append(f"missing required {stage} receipt")

        if current in {"INVESTIGATED", "DESIGNED", "IMPLEMENTED", "TESTED", "VERIFIED", "COMMITTED", "PERSISTED"}:
            investigation = by_stage.get("INVESTIGATION", {})
            context = investigation.get("context_retrieval")
            if not isinstance(context, dict):
                findings.append("INVESTIGATION lacks structured context_retrieval evidence")
            else:
                outcome = context.get("outcome")
                if outcome not in {"FOUND", "NOT_FOUND"}:
                    findings.append("context retrieval outcome is not a completed FOUND/NOT_FOUND result")
                if context.get("search_completed") is not True:
                    findings.append("context retrieval search_completed is not true")
                searched = context.get("searched_sources")
                if not isinstance(searched, list) or not searched or any(not isinstance(x, str) or not x.strip() for x in searched):
                    findings.append("context retrieval lacks searched_sources")
                if not str(context.get("retrieval_method", "")).strip():
                    findings.append("context retrieval lacks retrieval_method")
                if context.get("scope_match") is not True:
                    findings.append("context retrieval scope does not match the task")
                if outcome == "FOUND":
                    refs = context.get("source_refs")
                    if not isinstance(refs, list) or not refs or any(not isinstance(x, str) or not x.strip() for x in refs):
                        findings.append("FOUND context retrieval lacks source_refs")
                    if context.get("record_state") != "CURRENT":
                        findings.append("FOUND context is not adjudicated CURRENT")
                elif outcome == "NOT_FOUND" and context.get("record_state") not in {None, "NONE"}:
                    findings.append("NOT_FOUND context must use record_state NONE")

        if current in {"TESTED", "VERIFIED", "COMMITTED", "PERSISTED"}:
            test = by_stage.get("TEST", {})
            if test.get("exit_code") != 0 or isinstance(test.get("exit_code"), bool):
                findings.append("TEST receipt does not establish integer exit_code=0")
            if not str(test.get("command", "")).strip() or not str(test.get("environment", "")).strip():
                findings.append("TEST receipt lacks command or environment")
            if not _sha256(test.get("output_sha256")) or not test.get("output_reference"):
                findings.append("TEST receipt lacks output SHA-256 or immutable output reference")

        if current in {"VERIFIED", "COMMITTED", "PERSISTED"}:
            verify = by_stage.get("VERIFICATION", {})
            if not verify.get("verifier_id") or verify.get("verifier_id") == task["implementer_id"]:
                findings.append("VERIFICATION verifier_id is missing or equals implementer_id")
            if not verify.get("verifier_role") or not verify.get("verification_method"):
                findings.append("VERIFICATION lacks verifier role or method")
            refs = verify.get("evidence_refs")
            if not isinstance(refs, list) or not refs:
                findings.append("VERIFICATION lacks evidence_refs")
            results = verify.get("acceptance_results")
            if not isinstance(results, list):
                findings.append("VERIFICATION acceptance_results must be a list")
            else:
                passed = {
                    item.get("criterion") for item in results
                    if isinstance(item, dict) and item.get("result") == "PASS" and item.get("evidence_ref")
                }
                missing = [criterion for criterion in acceptance if criterion not in passed]
                if missing:
                    findings.append("acceptance criteria lack criterion-level PASS evidence: " + "; ".join(missing))

        if current in {"COMMITTED", "PERSISTED"}:
            commit = by_stage.get("COMMIT", {})
            if not GIT_SHA_RE.fullmatch(str(commit.get("commit_sha", "")).lower()):
                findings.append("COMMIT receipt lacks valid 40-character commit SHA")
            if not str(commit.get("commit_url", "")).startswith("https://"):
                findings.append("COMMIT receipt lacks canonical HTTPS URL")

        if current == "PERSISTED":
            persistence = by_stage.get("PERSISTENCE", {})
            expected, observed = persistence.get("expected_sha256"), persistence.get("observed_sha256")
            if not _sha256(expected) or not _sha256(observed):
                findings.append("PERSISTENCE receipt lacks valid expected/observed SHA-256 digests")
            elif expected.lower() != observed.lower():
                findings.append("PERSISTENCE expected/observed digests differ")
            if not persistence.get("readback_reference"):
                findings.append("PERSISTENCE receipt lacks readback_reference")

        if findings:
            structural_status, verdict = "FAIL", "FAIL"
        else:
            structural_status, verdict = "PASS", "INDETERMINATE"
            warnings.append("Structural ledger checks passed; this local audit cannot independently rerun tests, authenticate verifier identity, or fetch the referenced remote object.")
        return {
            "task_id": task_id, "state": current, "verdict": verdict,
            "structural_status": structural_status,
            "acceptance_criteria_count": len(acceptance),
            "event_count": len(events), "receipt_count": len(receipts),
            "findings": findings, "warnings": warnings,
            "limits": ["PASS requires a separate independent verifier and a fresh remote read-back; this tool reports structural consistency only."],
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
