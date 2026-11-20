"""Deterministic, user-governed prospective-intent registry.

This module stores explicit TIME and STATE intentions in SQLite and emits
read-only fire candidates. It does not schedule itself, monitor external
services, notify users, call models, or execute tools.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0.0"
TRIGGER_TYPES = {"TIME", "STATE"}
PERMISSION_LEVELS = {
    "OBSERVE", "ANALYZE", "RECOMMEND", "PREPARE",
    "EXECUTE_APPROVED", "EXECUTE_BOUNDED",
}


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _timestamp(value: Any, field: str) -> str:
    raw = _text(value, field)
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _seconds(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return value


def _positive_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{field} must be a positive integer")
    return value


def _unique_text_list(values: Any, field: str) -> list[str]:
    if not isinstance(values, list):
        raise ValueError(f"{field} must be a list")
    result = []
    seen = set()
    for value in values:
        item = _text(value, f"{field} entry")
        if item not in seen:
            result.append(item)
            seen.add(item)
    return result


def _path_value(root: Any, path: str) -> Any:
    current = root
    for part in path.split("."):
        if not part:
            return _MISSING
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return _MISSING
    return current


_MISSING = object()


class ProspectiveIntentRegistry:
    """SQLite registry for explicit, deterministic TIME and STATE triggers."""

    def __init__(self, path: str | Path):
        if str(path) == ":memory:":
            raise ValueError("use a file-backed database for durable registry tests")
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS registry_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS intents (
                    intent_id TEXT PRIMARY KEY,
                    owner TEXT NOT NULL,
                    trigger_type TEXT NOT NULL CHECK(trigger_type IN ('TIME','STATE')),
                    scope TEXT NOT NULL,
                    linked_goal TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL DEFAULT '',
                    review_after TEXT NOT NULL DEFAULT '',
                    scheduled_at TEXT NOT NULL DEFAULT '',
                    predicate_json TEXT NOT NULL DEFAULT '',
                    cooldown_seconds INTEGER NOT NULL CHECK(cooldown_seconds >= 0),
                    max_fires INTEGER NOT NULL CHECK(max_fires >= 1),
                    required_evidence_json TEXT NOT NULL,
                    permission_level TEXT NOT NULL,
                    dedupe_key TEXT NOT NULL UNIQUE
                );
                CREATE TABLE IF NOT EXISTS intent_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    intent_id TEXT NOT NULL REFERENCES intents(intent_id),
                    event_type TEXT NOT NULL CHECK(event_type IN ('CANCELLED','EXPIRED','FIRED','EXHAUSTED')),
                    actor TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    evaluation_id TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS intent_evaluations (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    intent_id TEXT NOT NULL REFERENCES intents(intent_id),
                    evaluation_id TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    evaluated_at TEXT NOT NULL,
                    UNIQUE(intent_id, evaluation_id)
                );
                CREATE TABLE IF NOT EXISTS intent_fires (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    fire_id TEXT NOT NULL UNIQUE,
                    intent_id TEXT NOT NULL REFERENCES intents(intent_id),
                    evaluation_id TEXT NOT NULL,
                    fired_at TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
                    UNIQUE(intent_id, evaluation_id)
                );
                CREATE INDEX IF NOT EXISTS idx_intents_type ON intents(trigger_type);
                CREATE INDEX IF NOT EXISTS idx_intent_events_intent ON intent_events(intent_id, seq);
                CREATE INDEX IF NOT EXISTS idx_intent_fires_intent ON intent_fires(intent_id, seq);
                CREATE TRIGGER IF NOT EXISTS intents_no_update
                BEFORE UPDATE ON intents BEGIN SELECT RAISE(ABORT,'intents are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS intents_no_delete
                BEFORE DELETE ON intents BEGIN SELECT RAISE(ABORT,'intents are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS intent_events_no_update
                BEFORE UPDATE ON intent_events BEGIN SELECT RAISE(ABORT,'intent events are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS intent_events_no_delete
                BEFORE DELETE ON intent_events BEGIN SELECT RAISE(ABORT,'intent events are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS intent_evaluations_no_update
                BEFORE UPDATE ON intent_evaluations BEGIN SELECT RAISE(ABORT,'intent evaluations are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS intent_evaluations_no_delete
                BEFORE DELETE ON intent_evaluations BEGIN SELECT RAISE(ABORT,'intent evaluations are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS intent_fires_no_update
                BEFORE UPDATE ON intent_fires BEGIN SELECT RAISE(ABORT,'intent fires are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS intent_fires_no_delete
                BEFORE DELETE ON intent_fires BEGIN SELECT RAISE(ABORT,'intent fires are append-only'); END;
            """)
            row = con.execute("SELECT value FROM registry_meta WHERE key='schema_version'").fetchone()
            if row is None:
                con.execute("INSERT INTO registry_meta(key,value) VALUES('schema_version',?)", (SCHEMA_VERSION,))
            elif row["value"] != SCHEMA_VERSION:
                raise RuntimeError(f"unsupported registry schema version: {row['value']}")

    @contextmanager
    def _connect(self):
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

    def create_intent(
        self, *, owner: str, trigger_type: str, scope: str, created_at: str,
        expires_at: str | None = None, review_after: str | None = None,
        scheduled_at: str | None = None, predicate: dict[str, Any] | None = None,
        linked_goal: str | None = None, cooldown_seconds: int = 0,
        max_fires: int = 1, required_evidence: list[str] | None = None,
        permission_level: str = "OBSERVE", intent_id: str | None = None,
        dedupe_key: str | None = None,
    ) -> dict[str, Any]:
        owner = _text(owner, "owner")
        scope = _text(scope, "scope")
        created = _timestamp(created_at, "created_at")
        if trigger_type not in TRIGGER_TYPES:
            raise ValueError("trigger_type must be TIME or STATE")
        if permission_level not in PERMISSION_LEVELS:
            raise ValueError("unsupported permission_level")
        cooldown = _seconds(cooldown_seconds, "cooldown_seconds")
        fire_limit = _positive_int(max_fires, "max_fires")
        expiry = _timestamp(expires_at, "expires_at") if expires_at is not None else ""
        review = _timestamp(review_after, "review_after") if review_after is not None else ""
        if expiry and expiry <= created:
            raise ValueError("expires_at must be later than created_at")
        if review and review < created:
            raise ValueError("review_after cannot precede created_at")
        scheduled = _timestamp(scheduled_at, "scheduled_at") if scheduled_at is not None else ""
        clean_predicate = None
        if trigger_type == "TIME":
            if not scheduled or predicate is not None:
                raise ValueError("TIME intents require scheduled_at and must not include predicate")
            if fire_limit != 1:
                raise ValueError("TIME intents are one-shot in schema v1")
        else:
            if scheduled or not isinstance(predicate, dict):
                raise ValueError("STATE intents require predicate and must not include scheduled_at")
            path = _text(predicate.get("path"), "predicate.path")
            if "equals" not in predicate or any(not part for part in path.split(".")):
                raise ValueError("STATE predicate requires a valid path and equals value")
            clean_predicate = {"path": path, "equals": predicate["equals"]}
            canonical_json(clean_predicate)
        evidence = _unique_text_list(required_evidence if required_evidence is not None else [], "required_evidence")
        identifier = _text(intent_id, "intent_id") if intent_id is not None else "int_" + uuid.uuid4().hex
        goal = _text(linked_goal, "linked_goal") if linked_goal is not None else ""
        key_payload = {
            "owner": owner, "trigger_type": trigger_type, "scope": scope,
            "scheduled_at": scheduled, "predicate": clean_predicate, "linked_goal": goal,
        }
        key = _text(dedupe_key, "dedupe_key") if dedupe_key is not None else digest(key_payload)
        with self._connect() as con:
            con.execute(
                """INSERT INTO intents(
                    intent_id,owner,trigger_type,scope,linked_goal,created_at,expires_at,
                    review_after,scheduled_at,predicate_json,cooldown_seconds,max_fires,
                    required_evidence_json,permission_level,dedupe_key
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (identifier, owner, trigger_type, scope, goal, created, expiry, review,
                 scheduled, canonical_json(clean_predicate) if clean_predicate is not None else "",
                 cooldown, fire_limit, canonical_json(evidence), permission_level, key),
            )
        return self.get_intent(identifier, now=created)

    def cancel_intent(self, intent_id: str, *, actor: str, reason: str, at: str) -> dict[str, Any]:
        identifier = _text(intent_id, "intent_id")
        who = _text(actor, "actor")
        why = _text(reason, "reason")
        when = _timestamp(at, "at")
        with self._connect() as con:
            row = con.execute("SELECT * FROM intents WHERE intent_id=?", (identifier,)).fetchone()
            if row is None:
                raise KeyError("intent not found")
            if self._status(con, row, when) != "ARMED":
                raise ValueError("only an armed intent can be cancelled")
            con.execute(
                """INSERT INTO intent_events(event_id,intent_id,event_type,actor,reason,occurred_at)
                   VALUES(?,?,?,?,?,?)""",
                ("evt_" + uuid.uuid4().hex, identifier, "CANCELLED", who, why, when),
            )
        return self.get_intent(identifier, now=when)

    def _status(self, con: sqlite3.Connection, row: sqlite3.Row, now: str) -> str:
        events = con.execute(
            "SELECT event_type FROM intent_events WHERE intent_id=? ORDER BY seq",
            (row["intent_id"],),
        ).fetchall()
        kinds = [event["event_type"] for event in events]
        if "CANCELLED" in kinds:
            return "CANCELLED"
        if row["expires_at"] and now >= row["expires_at"]:
            return "EXPIRED"
        count = con.execute(
            "SELECT COUNT(*) AS n FROM intent_fires WHERE intent_id=?",
            (row["intent_id"],),
        ).fetchone()["n"]
        if count >= row["max_fires"]:
            return "FIRED" if row["max_fires"] == 1 else "EXHAUSTED"
        return "ARMED"

    def get_intent(self, intent_id: str, *, now: str | None = None) -> dict[str, Any]:
        identifier = _text(intent_id, "intent_id")
        current = _timestamp(now, "now") if now is not None else datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        with self._connect() as con:
            row = con.execute("SELECT * FROM intents WHERE intent_id=?", (identifier,)).fetchone()
            if row is None:
                raise KeyError("intent not found")
            return self._serialize_intent(con, row, current)

    def _serialize_intent(self, con: sqlite3.Connection, row: sqlite3.Row, now: str) -> dict[str, Any]:
        return {
            "intent_id": row["intent_id"], "owner": row["owner"],
            "trigger_type": row["trigger_type"], "scope": row["scope"],
            "linked_goal": row["linked_goal"] or None, "created_at": row["created_at"],
            "expires_at": row["expires_at"] or None, "review_after": row["review_after"] or None,
            "scheduled_at": row["scheduled_at"] or None,
            "predicate": json.loads(row["predicate_json"]) if row["predicate_json"] else None,
            "cooldown_seconds": row["cooldown_seconds"], "max_fires": row["max_fires"],
            "required_evidence": json.loads(row["required_evidence_json"]),
            "permission_level": row["permission_level"], "dedupe_key": row["dedupe_key"],
            "fire_count": con.execute(
                "SELECT COUNT(*) AS n FROM intent_fires WHERE intent_id=?", (row["intent_id"],)
            ).fetchone()["n"],
            "status": self._status(con, row, now),
        }

    def list_intents(self, *, now: str, include_terminal: bool = True) -> list[dict[str, Any]]:
        current = _timestamp(now, "now")
        with self._connect() as con:
            rows = con.execute("SELECT * FROM intents ORDER BY created_at,intent_id").fetchall()
            result = [self._serialize_intent(con, row, current) for row in rows]
        if include_terminal:
            return result
        return [item for item in result if item["status"] == "ARMED"]

    def evaluate(
        self, *, evaluation_id: str, now: str, state: dict[str, Any] | None = None,
        evidence_refs: list[str] | None = None,
    ) -> dict[str, Any]:
        evaluation = _text(evaluation_id, "evaluation_id")
        current = _timestamp(now, "now")
        evidence = set(_unique_text_list(evidence_refs if evidence_refs is not None else [], "evidence_refs"))
        if state is not None and not isinstance(state, dict):
            raise ValueError("state must be an object or None")
        fired: list[dict[str, Any]] = []
        suppressed: list[dict[str, str]] = []
        with self._connect() as con:
            con.execute("BEGIN IMMEDIATE")
            rows = con.execute("SELECT * FROM intents ORDER BY created_at,intent_id").fetchall()
            for row in rows:
                identifier = row["intent_id"]
                previous_eval = con.execute(
                    "SELECT 1 FROM intent_evaluations WHERE intent_id=? AND evaluation_id=?",
                    (identifier, evaluation),
                ).fetchone()
                if previous_eval:
                    suppressed.append({"intent_id": identifier, "reason": "DUPLICATE_EVALUATION"})
                    continue
                status = self._status(con, row, current)
                decision, reason = "SUPPRESSED", "NOT_MATCHED"
                if status == "CANCELLED":
                    reason = "CANCELLED"
                elif status == "EXPIRED":
                    reason = "EXPIRED"
                    if not con.execute(
                        "SELECT 1 FROM intent_events WHERE intent_id=? AND event_type='EXPIRED'",
                        (identifier,),
                    ).fetchone():
                        con.execute(
                            """INSERT INTO intent_events(event_id,intent_id,event_type,actor,reason,occurred_at)
                               VALUES(?,?,?,?,?,?)""",
                            ("evt_" + uuid.uuid4().hex, identifier, "EXPIRED", "SYSTEM",
                             "EXPIRY_REACHED", current),
                        )
                elif status in {"FIRED", "EXHAUSTED"}:
                    reason = status
                    if status == "EXHAUSTED" and not con.execute(
                        "SELECT 1 FROM intent_events WHERE intent_id=? AND event_type='EXHAUSTED'",
                        (identifier,),
                    ).fetchone():
                        con.execute(
                            """INSERT INTO intent_events(event_id,intent_id,event_type,actor,reason,occurred_at)
                               VALUES(?,?,?,?,?,?)""",
                            ("evt_" + uuid.uuid4().hex, identifier, "EXHAUSTED", "SYSTEM",
                             "MAX_FIRES_REACHED", current),
                        )
                else:
                    matched = False
                    if row["trigger_type"] == "TIME":
                        matched = current >= row["scheduled_at"]
                    else:
                        predicate = json.loads(row["predicate_json"])
                        observed = _path_value(state, predicate["path"]) if state is not None else _MISSING
                        matched = observed is not _MISSING and canonical_json(observed) == canonical_json(predicate["equals"])
                    if not matched:
                        reason = "TRIGGER_NOT_MATCHED"
                    else:
                        required = set(json.loads(row["required_evidence_json"]))
                        if not required.issubset(evidence):
                            reason = "REQUIRED_EVIDENCE_MISSING"
                        else:
                            last = con.execute(
                                "SELECT fired_at FROM intent_fires WHERE intent_id=? ORDER BY seq DESC LIMIT 1",
                                (identifier,),
                            ).fetchone()
                            if last and current < _timestamp(last["fired_at"], "last_fired_at"):
                                reason = "CLOCK_MOVED_BACKWARD"
                            elif last and row["cooldown_seconds"]:
                                previous = datetime.fromisoformat(last["fired_at"].replace("Z", "+00:00"))
                                elapsed = (datetime.fromisoformat(current.replace("Z", "+00:00")) - previous).total_seconds()
                                if elapsed < row["cooldown_seconds"]:
                                    reason = "COOLDOWN"
                                else:
                                    decision, reason = "FIRE_CANDIDATE", "MATCHED"
                            else:
                                decision, reason = "FIRE_CANDIDATE", "MATCHED"
                con.execute(
                    """INSERT INTO intent_evaluations(intent_id,evaluation_id,decision,reason,evaluated_at)
                       VALUES(?,?,?,?,?)""",
                    (identifier, evaluation, decision, reason, current),
                )
                if decision == "FIRE_CANDIDATE":
                    fire_id = "fire_" + uuid.uuid4().hex
                    con.execute(
                        """INSERT INTO intent_fires(fire_id,intent_id,evaluation_id,fired_at,evidence_json)
                           VALUES(?,?,?,?,?)""",
                        (fire_id, identifier, evaluation, current, canonical_json(sorted(evidence))),
                    )
                    con.execute(
                        """INSERT INTO intent_events(event_id,intent_id,event_type,actor,reason,occurred_at,evaluation_id)
                           VALUES(?,?,?,?,?,?,?)""",
                        ("evt_" + uuid.uuid4().hex, identifier, "FIRED", "SYSTEM", "TRIGGER_MATCHED", current, evaluation),
                    )
                    fire_count = con.execute(
                        "SELECT COUNT(*) AS n FROM intent_fires WHERE intent_id=?", (identifier,)
                    ).fetchone()["n"]
                    if row["max_fires"] > 1 and fire_count >= row["max_fires"]:
                        con.execute(
                            """INSERT INTO intent_events(event_id,intent_id,event_type,actor,reason,occurred_at,evaluation_id)
                               VALUES(?,?,?,?,?,?,?)""",
                            ("evt_" + uuid.uuid4().hex, identifier, "EXHAUSTED", "SYSTEM",
                             "MAX_FIRES_REACHED", current, evaluation),
                        )
                    fired.append({
                        "fire_id": fire_id, "intent_id": identifier,
                        "evaluation_id": evaluation, "fired_at": current,
                        "permission_level": row["permission_level"],
                        "response": "READ_ONLY_CANDIDATE_ONLY",
                    })
                else:
                    suppressed.append({"intent_id": identifier, "reason": reason})
        return {
            "evaluation_id": evaluation, "evaluated_at": current,
            "fired_candidates": fired, "suppressed": suppressed,
            "external_actions_executed": 0, "notifications_sent": 0,
        }
