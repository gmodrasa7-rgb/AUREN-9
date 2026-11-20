"""Fail-closed, durable AUREN session bootstrap and closeout ledger.

This module is an adapter-neutral persistence primitive. A trusted host must
supply a fresh repository/runtime snapshot; this module does not fetch GitHub,
schedule itself, call an LLM, or execute external actions.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0.0"
COMPLETION_STATES = {
    "PERSISTED_AND_VERIFIED", "PERSISTED_UNVERIFIED",
    "PREPARED_NOT_PERSISTED", "BLOCKED", "ONE_OFF_BY_DESIGN",
}
REQUIRED_SNAPSHOT_FIELDS = {
    "repository", "default_branch", "branch", "head_sha", "base_sha",
    "state_version", "ci_status", "files", "pull_requests",
    "known_failures", "open_tasks", "conflicts", "permissions",
}


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be non-empty text")
    return value.strip()


def validate_bootstrap(manifest: dict, snapshot: dict) -> list[str]:
    """Return stable blocker codes. Empty means the snapshot is admissible."""
    if not isinstance(manifest, dict) or not isinstance(snapshot, dict):
        raise ValueError("manifest and snapshot must be objects")
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported or missing manifest schema_version")
    for key in ("repository", "default_branch", "required_artifacts"):
        if key not in manifest:
            raise ValueError(f"manifest missing {key}")
    if not isinstance(manifest["required_artifacts"], list):
        raise ValueError("required_artifacts must be a list")

    missing = REQUIRED_SNAPSHOT_FIELDS - set(snapshot)
    if missing:
        return ["SNAPSHOT_FIELDS_MISSING:" + ",".join(sorted(missing))]

    blockers: list[str] = []
    for field in ("repository", "default_branch"):
        if snapshot.get(field) != manifest.get(field):
            blockers.append("IDENTITY_MISMATCH:" + field)
    if manifest.get("expected_branch") and snapshot.get("branch") != manifest["expected_branch"]:
        blockers.append("BRANCH_MISMATCH")
    if manifest.get("expected_base_sha") and snapshot.get("base_sha") != manifest["expected_base_sha"]:
        blockers.append("STALE_BASE_SHA")
    if manifest.get("expected_head_sha") and snapshot.get("head_sha") != manifest["expected_head_sha"]:
        blockers.append("STALE_HEAD_SHA")
    if manifest.get("expected_state_version") and snapshot.get("state_version") != manifest["expected_state_version"]:
        blockers.append("STALE_STATE_VERSION")

    files = snapshot.get("files")
    if not isinstance(files, dict):
        blockers.append("FILES_SNAPSHOT_INVALID")
        files = {}
    for item in manifest["required_artifacts"]:
        if not isinstance(item, dict) or not item.get("path") or not item.get("sha"):
            raise ValueError("each required artifact needs path and sha")
        path = item["path"]
        if path not in files:
            blockers.append("REQUIRED_ARTIFACT_MISSING:" + path)
        elif files[path] != item["sha"]:
            blockers.append("REQUIRED_ARTIFACT_STALE:" + path)

    prs = snapshot.get("pull_requests")
    if not isinstance(prs, list):
        blockers.append("PR_SNAPSHOT_INVALID")
        prs = []
    by_number = {p.get("number"): p for p in prs if isinstance(p, dict)}
    for expected in manifest.get("required_pr_stack", []):
        if not isinstance(expected, dict) or "number" not in expected:
            raise ValueError("required_pr_stack entries need number")
        actual = by_number.get(expected["number"])
        if actual is None:
            blockers.append(f"PR_MISSING:{expected['number']}")
            continue
        for field in ("head_sha", "base_sha", "state", "draft", "merged"):
            if field in expected and actual.get(field) != expected[field]:
                blockers.append(f"PR_DRIFT:{expected['number']}:{field}")

    for field in ("known_failures", "open_tasks", "conflicts"):
        if not isinstance(snapshot.get(field), list):
            blockers.append("STATE_FIELD_INVALID:" + field)
    if snapshot.get("conflicts"):
        blockers.append("UNRESOLVED_STATE_CONFLICTS")
    if manifest.get("require_ci_success", True) and snapshot.get("ci_status") != "success":
        blockers.append("CI_NOT_VERIFIED_SUCCESS")
    permissions = snapshot.get("permissions")
    if not isinstance(permissions, dict):
        blockers.append("PERMISSION_SNAPSHOT_INVALID")
    else:
        if permissions.get("write") is True or permissions.get("execute") is True:
            blockers.append("BOOTSTRAP_PERMISSION_EXCEEDS_READ_ONLY")
        if permissions.get("read") is not True:
            blockers.append("BOOTSTRAP_READ_PERMISSION_UNCONFIRMED")
    return sorted(set(blockers))


class SessionLedger:
    """Append-only session event ledger; SQLite file is durable across process restarts."""

    def __init__(self, path: str | Path):
        if str(path) == ":memory:":
            raise ValueError("file-backed database required")
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._db() as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS sessions(
                    session_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    manifest_digest TEXT NOT NULL,
                    snapshot_digest TEXT NOT NULL,
                    snapshot_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS session_events(
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL REFERENCES sessions(session_id),
                    event_type TEXT NOT NULL CHECK(event_type IN
                      ('BOOTSTRAP_BLOCKED','SESSION_STARTED','SESSION_CLOSED')),
                    occurred_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    payload_digest TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_session_events
                    ON session_events(session_id,seq);
                CREATE TRIGGER IF NOT EXISTS session_events_no_update
                    BEFORE UPDATE ON session_events
                    BEGIN SELECT RAISE(ABORT,'session events are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS session_events_no_delete
                    BEFORE DELETE ON session_events
                    BEGIN SELECT RAISE(ABORT,'session events are append-only'); END;
            """)
            row = con.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
            if row is None:
                con.execute("INSERT INTO meta VALUES('schema_version',?)", (SCHEMA_VERSION,))
            elif row["value"] != SCHEMA_VERSION:
                raise RuntimeError("unsupported session ledger schema")

    @contextmanager
    def _db(self):
        con = sqlite3.connect(self.path, timeout=20)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        try:
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()

    def start(self, *, session_id: str, manifest: dict, snapshot: dict,
              at: str) -> dict:
        session_id, at = _text(session_id, "session_id"), _text(at, "at")
        blockers = validate_bootstrap(manifest, snapshot)
        md, sd = digest(manifest), digest(snapshot)
        with self._db() as con:
            existing = con.execute(
                "SELECT * FROM sessions WHERE session_id=?", (session_id,)
            ).fetchone()
            if existing:
                if existing["manifest_digest"] != md or existing["snapshot_digest"] != sd:
                    raise ValueError("session_id replayed with different input")
                events = con.execute(
                    "SELECT event_type,payload_json FROM session_events WHERE session_id=? ORDER BY seq",
                    (session_id,),
                ).fetchall()
                return {"session_id": session_id,
                        "status": "BLOCKED" if blockers else "READY",
                        "blockers": blockers, "idempotent_replay": True,
                        "events": [dict(e) for e in events]}
            con.execute("INSERT INTO sessions VALUES(?,?,?,?,?)",
                        (session_id, at, md, sd, canonical_json(snapshot)))
            event = "BOOTSTRAP_BLOCKED" if blockers else "SESSION_STARTED"
            payload = {"blockers": blockers, "manifest_digest": md,
                       "snapshot_digest": sd, "state_version": snapshot.get("state_version")}
            con.execute(
                "INSERT INTO session_events(session_id,event_type,occurred_at,payload_json,payload_digest) VALUES(?,?,?,?,?)",
                (session_id, event, at, canonical_json(payload), digest(payload)),
            )
        return {"session_id": session_id, "status": "BLOCKED" if blockers else "READY",
                "blockers": blockers, "idempotent_replay": False}

    def close(self, *, session_id: str, closeout: dict, at: str) -> dict:
        session_id, at = _text(session_id, "session_id"), _text(at, "at")
        if not isinstance(closeout, dict):
            raise ValueError("closeout must be an object")
        required = {"task_statuses", "preserved_failures", "unresolved",
                    "verified_checks", "next_actions", "permissions_used"}
        missing = required - set(closeout)
        if missing:
            raise ValueError("closeout missing required fields: " + ",".join(sorted(missing)))
        statuses = closeout["task_statuses"]
        if not isinstance(statuses, dict) or any(v not in COMPLETION_STATES for v in statuses.values()):
            raise ValueError("invalid task completion state")
        if not all(isinstance(closeout[k], list) for k in
                   ("preserved_failures", "unresolved", "verified_checks", "next_actions")):
            raise ValueError("closeout lists must be lists")
        checks = closeout["verified_checks"]
        if not isinstance(closeout["permissions_used"], dict):
            raise ValueError("permissions_used must be an object")
        for task, status in statuses.items():
            if status == "PERSISTED_AND_VERIFIED":
                proof = [c for c in checks if isinstance(c, dict) and c.get("task_id") == task]
                if not proof or not any(c.get("independent_readback") is True and
                                        c.get("tests_passed") is True for c in proof):
                    raise PermissionError("verified status requires readback and passing tests: " + task)
        payload = dict(closeout)
        payload_digest = digest(payload)
        with self._db() as con:
            session = con.execute("SELECT * FROM sessions WHERE session_id=?", (session_id,)).fetchone()
            if session is None:
                raise KeyError("unknown session")
            events = con.execute(
                "SELECT event_type,payload_digest FROM session_events WHERE session_id=? ORDER BY seq",
                (session_id,),
            ).fetchall()
            if not events or events[0]["event_type"] != "SESSION_STARTED":
                raise PermissionError("blocked or unstarted session cannot close")
            snapshot = json.loads(session["snapshot_json"])
            missing_failures = [failure for failure in snapshot.get("known_failures", [])
                                if failure not in closeout["preserved_failures"]]
            if missing_failures:
                raise PermissionError("closeout omitted known failures")
            open_tasks = snapshot.get("open_tasks", [])
            required_task_ids = set()
            for task in open_tasks:
                if not isinstance(task, dict) or not isinstance(task.get("id"), str) or not task["id"]:
                    raise PermissionError("every recovered open task needs a stable id")
                required_task_ids.add(task["id"])
            if not required_task_ids.issubset(set(statuses)):
                raise PermissionError("closeout must classify every recovered open task")
            if open_tasks and not closeout["next_actions"]:
                raise PermissionError("open tasks require explicit next_actions")
            closed = [e for e in events if e["event_type"] == "SESSION_CLOSED"]
            if closed:
                if closed[-1]["payload_digest"] != payload_digest:
                    raise ValueError("session already closed with different closeout")
                return {"session_id": session_id, "status": "CLOSED",
                        "idempotent_replay": True, "closeout_digest": payload_digest}
            con.execute(
                "INSERT INTO session_events(session_id,event_type,occurred_at,payload_json,payload_digest) VALUES(?,?,?,?,?)",
                (session_id, "SESSION_CLOSED", at, canonical_json(payload), payload_digest),
            )
        return {"session_id": session_id, "status": "CLOSED",
                "idempotent_replay": False, "closeout_digest": payload_digest}

    def recover(self) -> dict:
        with self._db() as con:
            sessions = con.execute("SELECT * FROM sessions ORDER BY started_at,session_id").fetchall()
            result = []
            for session in sessions:
                events = con.execute(
                    "SELECT seq,event_type,occurred_at,payload_json,payload_digest FROM session_events WHERE session_id=? ORDER BY seq",
                    (session["session_id"],),
                ).fetchall()
                parsed = [dict(e) for e in events]
                for event in parsed:
                    event["payload"] = json.loads(event.pop("payload_json"))
                closed = any(e["event_type"] == "SESSION_CLOSED" for e in parsed)
                result.append({
                    "session_id": session["session_id"],
                    "started_at": session["started_at"],
                    "manifest_digest": session["manifest_digest"],
                    "snapshot_digest": session["snapshot_digest"],
                    "status": "CLOSED" if closed else
                              ("BLOCKED" if parsed and parsed[0]["event_type"] == "BOOTSTRAP_BLOCKED"
                               else "INTERRUPTED"),
                    "events": parsed,
                })
            return {"sessions": result,
                    "interrupted_session_ids": [s["session_id"] for s in result
                                                if s["status"] == "INTERRUPTED"]}
