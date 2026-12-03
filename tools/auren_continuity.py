#!/usr/bin/env python3
"""AUREN v3 task-continuity adapter; no schema migration or automatic DB creation."""
import argparse
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

VALID_STATUS = {"PLANNED", "RUNNING", "BLOCKED", "COMPLETED", "FAILED", "CANCELLED"}
EXPECTED_MIGRATIONS = [(1, "Initial AUREN schema: provenance, claims, evidence, memory, task state, evaluation and FTS5"),
                       (2, "Add bounded source discovery candidates and ingestion run audit records"),
                       (3, "Add auditable claim-evidence adjudication proposals; no automatic truth promotion")]

def connect(db, readonly=False):
    path = Path(db).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Database does not exist; refusing to create or initialize it: {path}")
    if readonly:
        con = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    else:
        con = sqlite3.connect(str(path))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def require_v3(con):
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    required = {"schema_migrations", "tasks", "memory_items", "research_fts", "change_events"}
    missing = sorted(required - tables)
    if missing:
        raise RuntimeError("UNSUPPORTED_SCHEMA: missing tables: " + ", ".join(missing))
    rows = [(r[0], r[1]) for r in con.execute(
        "SELECT version, description FROM schema_migrations ORDER BY version")]
    if rows != EXPECTED_MIGRATIONS:
        raise RuntimeError("UNSUPPORTED_SCHEMA_HISTORY: expected exact AUREN v1-v3 history; got " + repr(rows))
    required_columns = {
        "tasks": {"task_id", "title", "status", "checkpoint", "next_action", "updated_at"},
        "memory_items": {"memory_id", "memory_type", "title", "body", "status", "scope", "valid_from", "valid_until"},
        "change_events": {"event_id", "entity_type", "entity_id", "action", "before_json", "after_json", "reason"},
    }
    for table, expected in required_columns.items():
        actual = {r[1] for r in con.execute("PRAGMA table_info(" + table + ")")}
        if not expected.issubset(actual):
            raise RuntimeError("UNSUPPORTED_SCHEMA_COLUMNS: " + table + " missing " + repr(sorted(expected - actual)))
    triggers = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
    if not {"memories_ai", "memories_au", "memories_ad", "change_events_no_update", "change_events_no_delete"}.issubset(triggers):
        raise RuntimeError("UNSUPPORTED_SCHEMA_TRIGGERS: required FTS or append-only triggers missing")
    quick = con.execute("PRAGMA integrity_check(1)").fetchone()[0]
    if quick != "ok":
        raise RuntimeError("DATABASE_INTEGRITY_CHECK_FAILED: " + str(quick))
    fk_errors = list(con.execute("PRAGMA foreign_key_check"))
    if fk_errors:
        raise RuntimeError("DATABASE_FOREIGN_KEY_CHECK_FAILED: " + repr(fk_errors[:10]))
    return True

def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

def save_checkpoint(args):
    try:
        record = json.loads(args.record_json)
    except json.JSONDecodeError as exc:
        raise SystemExit("record-json must be valid JSON: " + str(exc))
    if not isinstance(record, dict):
        raise SystemExit("record-json must be a JSON object")
    for key in ("task_id", "title", "status", "objective", "next_action", "source_revision", "scope"):
        if not isinstance(record.get(key), str) or not record[key].strip():
            raise SystemExit("required non-empty string field: " + key)
    if record["status"] not in VALID_STATUS:
        raise SystemExit("invalid status")
    if not isinstance(record.get("acceptance_criteria", []), list):
        raise SystemExit("acceptance_criteria must be an array")
    for key in ("completed", "failed", "decisions", "unresolved", "blockers"):
        if key in record and not isinstance(record[key], list):
            raise SystemExit(key + " must be an array")
    record["updated_at_utc"] = utc_now()
    payload = json.dumps(record, ensure_ascii=False, sort_keys=True)
    event_id = "evt_" + uuid.uuid4().hex[:20]
    con = connect(args.db)
    try:
        con.execute("BEGIN IMMEDIATE")
        require_v3(con)
        old = con.execute("SELECT * FROM tasks WHERE task_id=?", (record["task_id"],)).fetchone()
        before = None if old is None else dict(old)
        con.execute(
            """INSERT INTO tasks(task_id,title,status,checkpoint,next_action,updated_at)
               VALUES(?,?,?,?,?,?)
               ON CONFLICT(task_id) DO UPDATE SET
                 title=excluded.title,status=excluded.status,
                 checkpoint=excluded.checkpoint,next_action=excluded.next_action,
                 updated_at=excluded.updated_at""",
            (record["task_id"], record["title"], record["status"], payload,
             record["next_action"], record["updated_at_utc"]))
        after = dict(con.execute("SELECT * FROM tasks WHERE task_id=?", (record["task_id"],)).fetchone())
        con.execute(
            """INSERT INTO change_events(event_id,entity_type,entity_id,action,before_json,after_json,reason)
               VALUES(?,?,?,?,?,?,?)""",
            (event_id, "task", record["task_id"], "CHECKPOINT_SAVED",
             json.dumps(before, ensure_ascii=False, sort_keys=True) if before else None,
             json.dumps(after, ensure_ascii=False, sort_keys=True),
             "Continuity checkpoint saved through a v3-compatible adapter"))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    print(json.dumps({"saved": True, "task_id": record["task_id"],
                      "event_id": event_id, "updated_at_utc": record["updated_at_utc"]},
                     ensure_ascii=False, indent=2))

def revise_memory(args):
    if args.memory_type not in {"SEMANTIC", "EPISODIC", "PROCEDURAL", "NEGATIVE", "TEMPORAL"}:
        raise SystemExit("invalid memory_type")
    if not args.reason.strip() or not args.title.strip() or not args.body.strip() or not args.scope.strip():
        raise SystemExit("reason, title, body and scope must be non-empty")
    new_id = "mem_" + uuid.uuid4().hex[:20]
    now = utc_now()
    con = connect(args.db)
    try:
        require_v3(con)
        con.execute("BEGIN IMMEDIATE")
        old = con.execute("SELECT memory_id,status FROM memory_items WHERE memory_id=?", (args.old_id,)).fetchone()
        if old is None:
            raise RuntimeError("memory not found")
        if old["status"] != "ACTIVE":
            raise RuntimeError("only ACTIVE memory can be revised")
        con.execute("UPDATE memory_items SET status='SUPERSEDED',updated_at=? WHERE memory_id=? AND status='ACTIVE'",
                    (now, args.old_id))
        con.execute(
            """INSERT INTO memory_items(memory_id,memory_type,title,body,status,scope,valid_from)
               VALUES(?,?,?,?,'ACTIVE',?,?)""",
            (new_id, args.memory_type, args.title, args.body, args.scope, now))
        relation = {"supersedes_memory_id": args.old_id, "new_memory_id": new_id,
                    "reason": args.reason, "scope": args.scope, "updated_at_utc": now}
        con.execute(
            """INSERT INTO change_events(event_id,entity_type,entity_id,action,before_json,after_json,reason)
               VALUES(?,?,?,?,?,?,?)""",
            ("evt_" + uuid.uuid4().hex[:20], "memory", new_id, "MEMORY_REVISED",
             json.dumps({"memory_id": args.old_id, "status": "ACTIVE"}),
             json.dumps(relation, ensure_ascii=False, sort_keys=True), args.reason))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    print(json.dumps({"revised": True, **relation}, ensure_ascii=False, indent=2))

def forget_memory(args):
    if not args.reason.strip():
        raise SystemExit("reason must be non-empty")
    now = utc_now()
    con = connect(args.db)
    try:
        require_v3(con)
        con.execute("BEGIN IMMEDIATE")
        old = con.execute("SELECT memory_id,status FROM memory_items WHERE memory_id=?", (args.memory_id,)).fetchone()
        if old is None:
            raise RuntimeError("memory not found")
        if old["status"] == "REJECTED":
            raise RuntimeError("memory is already rejected/forgotten")
        con.execute(
            """UPDATE memory_items
               SET title='[FORGOTTEN]', body='[FORGOTTEN]', status='REJECTED',
                   scope='', confidence=NULL, valid_until=?, updated_at=?
               WHERE memory_id=?""",
            (now, now, args.memory_id))
        # Deliberately never copy the forgotten content into the audit event.
        con.execute(
            """INSERT INTO change_events(event_id,entity_type,entity_id,action,before_json,after_json,reason)
               VALUES(?,?,?,?,?,?,?)""",
            ("evt_" + uuid.uuid4().hex[:20], "memory", args.memory_id, "MEMORY_FORGOTTEN",
             json.dumps({"memory_id": args.memory_id, "prior_status": old["status"]}),
             json.dumps({"memory_id": args.memory_id, "status": "REJECTED", "content_redacted": True}),
             args.reason))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    print(json.dumps({"forgotten_logically": True, "memory_id": args.memory_id,
                      "status": "REJECTED", "content_redacted": True,
                      "physical_erasure": False,
                      "warning": "This v3 operation does not erase copies in backups, WAL files, exports, task checkpoints, or other records."},
                     ensure_ascii=False, indent=2))


def resume(args):
    con = connect(args.db, readonly=True)
    try:
        con.execute("BEGIN")
        require_v3(con)
        task = con.execute("SELECT * FROM tasks WHERE task_id=?", (args.task_id,)).fetchone()
        if task is None:
            raise SystemExit("task not found")
        try:
            checkpoint = json.loads(task["checkpoint"])
        except (TypeError, json.JSONDecodeError):
            checkpoint = {"legacy_checkpoint_text": task["checkpoint"],
                          "warning": "Checkpoint is not structured JSON"}
        memories = []
        task_scope = checkpoint.get("scope", "")
        if args.query.strip() and task_scope:
            rows = con.execute(
                """SELECT m.memory_id,m.memory_type,m.title,m.body,m.scope,m.valid_from,m.valid_until
                   FROM research_fts f JOIN memory_items m ON m.memory_id=f.entity_id
                   WHERE research_fts MATCH ? AND f.entity_type='memory'
                     AND m.status='ACTIVE'
                     AND m.scope = ?
                     AND (m.valid_from IS NULL OR m.valid_from <= ?)
                     AND (m.valid_until IS NULL OR m.valid_until > ?)
                   ORDER BY rank LIMIT ?""",
                (args.query, task_scope, utc_now(), utc_now(), args.limit)).fetchall()
            memories = [dict(r) for r in rows]
        print(json.dumps({"task": dict(task), "checkpoint": checkpoint,
                          "retrieved_active_memories": memories,
                          "retrieval_note": ("Only ACTIVE, currently valid memories in the exact task scope are returned. " +
                              ("No scope was recorded; retrieval failed closed." if not task_scope else "") +
                              "Source provenance and formal supersession links remain unavailable in v3.")},
                         ensure_ascii=False, indent=2))
    finally:
        con.close()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("save", help="save a structured checkpoint and append a change event")
    p.add_argument("--db", default="data/auren.sqlite")
    p.add_argument("--record-json", required=True)
    p.set_defaults(func=save_checkpoint)
    p = sub.add_parser("revise-memory", help="supersede one active memory and create its replacement atomically")
    p.add_argument("--db", default="data/auren.sqlite")
    p.add_argument("--old-id", required=True)
    p.add_argument("--memory-type", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--body", required=True)
    p.add_argument("--scope", default="")
    p.add_argument("--reason", required=True)
    p.set_defaults(func=revise_memory)
    p = sub.add_parser("forget-memory", help="logically redact one memory; not physical erasure")
    p.add_argument("--db", default="data/auren.sqlite")
    p.add_argument("--memory-id", required=True)
    p.add_argument("--reason", required=True)
    p.set_defaults(func=forget_memory)
    p = sub.add_parser("resume", help="read a checkpoint and retrieve valid active memories")
    p.add_argument("--db", default="data/auren.sqlite")
    p.add_argument("--task-id", required=True)
    p.add_argument("--query", default="")
    p.add_argument("--limit", type=int, default=10)
    p.set_defaults(func=resume)
    args = parser.parse_args()
    if getattr(args, "limit", 1) < 1 or getattr(args, "limit", 1) > 100:
        parser.error("--limit must be between 1 and 100")
    args.func(args)

if __name__ == "__main__":
    main()
