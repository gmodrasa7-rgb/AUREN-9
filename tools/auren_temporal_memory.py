"""Provenance-aware bitemporal fact ledger for AUREN.

The core is deterministic and standard-library-only. It preserves every
observation, separates valid time from record time, quarantines untrusted
origins, and abstains on unresolved same-time conflicts.

Trust labels are supplied by the calling adapter. This module validates the
label vocabulary but cannot authenticate the caller or source channel.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0.0"
ORIGIN_CLASSES = {"owner", "agent", "untrusted", "system"}
TRUSTED_ORIGINS = {"owner", "agent"}
EVENT_TYPES = {"RECORDED", "SUPERSEDES", "HISTORICAL_BACKFILL", "CONFLICT", "QUARANTINED", "RETRACTED"}


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _timestamp(value: Any, field: str) -> str:
    raw = _text(value, field)
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


class TemporalMemoryLedger:
    """Append-only bitemporal fact ledger with provenance-aware current reads."""

    def __init__(self, path: str | Path):
        if str(path) == ":memory:":
            raise ValueError("use a file-backed database for durable ledger behavior")
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS ledger_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS facts (
                    fact_id TEXT PRIMARY KEY,
                    owner TEXT NOT NULL,
                    fact_key TEXT NOT NULL,
                    value_json TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    origin_class TEXT NOT NULL CHECK(origin_class IN ('owner','agent','untrusted','system')),
                    source_ref TEXT NOT NULL,
                    session_kind TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS fact_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    event_type TEXT NOT NULL CHECK(event_type IN (
                        'RECORDED','SUPERSEDES','HISTORICAL_BACKFILL','CONFLICT','QUARANTINED','RETRACTED'
                    )),
                    fact_id TEXT NOT NULL REFERENCES facts(fact_id),
                    related_fact_id TEXT REFERENCES facts(fact_id),
                    actor TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    reason TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_facts_owner_key_time
                    ON facts(owner,fact_key,observed_at,recorded_at);
                CREATE INDEX IF NOT EXISTS idx_fact_events_fact
                    ON fact_events(fact_id,seq);
                CREATE TRIGGER IF NOT EXISTS facts_no_update
                    BEFORE UPDATE ON facts BEGIN SELECT RAISE(ABORT,'facts are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS facts_no_delete
                    BEFORE DELETE ON facts BEGIN SELECT RAISE(ABORT,'facts are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS fact_events_no_update
                    BEFORE UPDATE ON fact_events BEGIN SELECT RAISE(ABORT,'fact events are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS fact_events_no_delete
                    BEFORE DELETE ON fact_events BEGIN SELECT RAISE(ABORT,'fact events are append-only'); END;
            """)
            row = con.execute("SELECT value FROM ledger_meta WHERE key='schema_version'").fetchone()
            if row is None:
                con.execute("INSERT INTO ledger_meta(key,value) VALUES('schema_version',?)", (SCHEMA_VERSION,))
            elif row["value"] != SCHEMA_VERSION:
                raise RuntimeError(f"unsupported temporal ledger schema: {row['value']}")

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

    def _event(
        self, con: sqlite3.Connection, *, event_type: str, fact_id: str,
        related_fact_id: str | None, actor: str, occurred_at: str, reason: str,
    ) -> None:
        con.execute(
            """INSERT INTO fact_events(
                event_id,event_type,fact_id,related_fact_id,actor,occurred_at,reason
            ) VALUES(?,?,?,?,?,?,?)""",
            ("evt_" + uuid.uuid4().hex, event_type, fact_id, related_fact_id,
             actor, occurred_at, reason),
        )

    def add_fact(
        self, *, owner: str, fact_key: str, value: Any,
        observed_at: str, recorded_at: str, origin_class: str,
        source_ref: str, session_kind: str = "interactive",
        fact_id: str | None = None,
    ) -> dict[str, Any]:
        owner = _text(owner, "owner")
        key = _text(fact_key, "fact_key")
        source = _text(source_ref, "source_ref")
        session = _text(session_kind, "session_kind")
        observed = _timestamp(observed_at, "observed_at")
        recorded = _timestamp(recorded_at, "recorded_at")
        if observed > recorded:
            raise ValueError("observed_at cannot be later than recorded_at")
        if origin_class not in ORIGIN_CLASSES:
            raise ValueError("unsupported origin_class")
        value_json = canonical_json(value)
        identifier = _text(fact_id, "fact_id") if fact_id is not None else "fact_" + uuid.uuid4().hex
        actor = "ADAPTER:" + origin_class.upper()
        with self._connect() as con:
            con.execute("BEGIN IMMEDIATE")
            previous = con.execute(
                """SELECT f.* FROM facts f
                   WHERE f.owner=? AND f.fact_key=? AND f.origin_class IN ('owner','agent')
                   ORDER BY f.observed_at DESC,f.recorded_at DESC,f.fact_id DESC LIMIT 1""",
                (owner, key),
            ).fetchone()
            con.execute(
                """INSERT INTO facts(
                    fact_id,owner,fact_key,value_json,observed_at,recorded_at,
                    origin_class,source_ref,session_kind
                ) VALUES(?,?,?,?,?,?,?,?,?)""",
                (identifier, owner, key, value_json, observed, recorded,
                 origin_class, source, session),
            )
            if origin_class not in TRUSTED_ORIGINS:
                self._event(
                    con, event_type="QUARANTINED", fact_id=identifier,
                    related_fact_id=None, actor=actor, occurred_at=recorded,
                    reason="UNTRUSTED_OR_SYSTEM_ORIGIN",
                )
            elif previous is None:
                self._event(
                    con, event_type="RECORDED", fact_id=identifier,
                    related_fact_id=None, actor=actor, occurred_at=recorded,
                    reason="FIRST_TRUSTED_OBSERVATION",
                )
            elif observed > previous["observed_at"]:
                self._event(
                    con, event_type="SUPERSEDES", fact_id=identifier,
                    related_fact_id=previous["fact_id"], actor=actor,
                    occurred_at=recorded, reason="NEWER_VALID_TIME",
                )
            elif observed < previous["observed_at"]:
                self._event(
                    con, event_type="HISTORICAL_BACKFILL", fact_id=identifier,
                    related_fact_id=previous["fact_id"], actor=actor,
                    occurred_at=recorded, reason="LATE_ARRIVING_OLDER_OBSERVATION",
                )
            elif value_json != previous["value_json"]:
                self._event(
                    con, event_type="CONFLICT", fact_id=identifier,
                    related_fact_id=previous["fact_id"], actor=actor,
                    occurred_at=recorded, reason="CONFLICT_AT_SAME_VALID_TIME",
                )
            else:
                self._event(
                    con, event_type="RECORDED", fact_id=identifier,
                    related_fact_id=previous["fact_id"], actor=actor,
                    occurred_at=recorded, reason="DUPLICATE_VALUE_OBSERVATION",
                )
        return self.get_fact(identifier)

    def retract_fact(
        self, fact_id: str, *, actor: str, reason: str, at: str,
    ) -> dict[str, Any]:
        identifier = _text(fact_id, "fact_id")
        who = _text(actor, "actor")
        why = _text(reason, "reason")
        when = _timestamp(at, "at")
        with self._connect() as con:
            row = con.execute("SELECT * FROM facts WHERE fact_id=?", (identifier,)).fetchone()
            if row is None:
                raise KeyError("fact not found")
            if row["origin_class"] not in TRUSTED_ORIGINS:
                raise ValueError("quarantined facts cannot be retracted as trusted facts")
            if when < row["recorded_at"]:
                raise ValueError("retraction cannot precede the recorded fact")
            if con.execute(
                "SELECT 1 FROM fact_events WHERE fact_id=? AND event_type='RETRACTED'",
                (identifier,),
            ).fetchone():
                raise ValueError("fact already retracted")
            self._event(
                con, event_type="RETRACTED", fact_id=identifier,
                related_fact_id=None, actor=who, occurred_at=when, reason=why,
            )
        return self.get_fact(identifier)

    def get_fact(self, fact_id: str) -> dict[str, Any]:
        identifier = _text(fact_id, "fact_id")
        with self._connect() as con:
            row = con.execute("SELECT * FROM facts WHERE fact_id=?", (identifier,)).fetchone()
            if row is None:
                raise KeyError("fact not found")
            events = con.execute(
                "SELECT event_type,occurred_at,reason,related_fact_id FROM fact_events WHERE fact_id=? ORDER BY seq",
                (identifier,),
            ).fetchall()
        return {
            "fact_id": row["fact_id"], "owner": row["owner"], "fact_key": row["fact_key"],
            "value": json.loads(row["value_json"]), "observed_at": row["observed_at"],
            "recorded_at": row["recorded_at"], "origin_class": row["origin_class"],
            "source_ref": row["source_ref"], "session_kind": row["session_kind"],
            "events": [dict(event) for event in events],
        }

    def query(
        self, *, owner: str, fact_key: str, valid_at: str, known_at: str,
    ) -> dict[str, Any]:
        owner = _text(owner, "owner")
        key = _text(fact_key, "fact_key")
        valid_moment = _timestamp(valid_at, "valid_at")
        known_moment = _timestamp(known_at, "known_at")
        with self._connect() as con:
            rows = con.execute(
                """SELECT * FROM facts
                   WHERE owner=? AND fact_key=? AND observed_at<=? AND recorded_at<=?
                     AND origin_class IN ('owner','agent')
                   ORDER BY observed_at DESC,recorded_at DESC,fact_id DESC""",
                (owner, key, valid_moment, known_moment),
            ).fetchall()
            if not rows:
                quarantined = con.execute(
                    """SELECT COUNT(*) AS n FROM facts
                       WHERE owner=? AND fact_key=? AND observed_at<=? AND recorded_at<=?
                         AND origin_class IN ('untrusted','system')""",
                    (owner, key, valid_moment, known_moment),
                ).fetchone()["n"]
                return {
                    "status": "ABSTAIN_UNTRUSTED_ONLY" if quarantined else "ABSTAIN_NOT_FOUND",
                    "fact": None, "candidates": [], "valid_at": valid_moment, "known_at": known_moment,
                }
            newest_time = rows[0]["observed_at"]
            newest = [row for row in rows if row["observed_at"] == newest_time]
            values = {row["value_json"] for row in newest}
            if len(values) > 1:
                return {
                    "status": "CONFLICT", "fact": None,
                    "candidates": [self._public_fact(row) for row in newest],
                    "valid_at": valid_moment, "known_at": known_moment,
                }
            chosen = newest[0]
            retracted = con.execute(
                """SELECT 1 FROM fact_events
                   WHERE fact_id=? AND event_type='RETRACTED' AND occurred_at<=?""",
                (chosen["fact_id"], known_moment),
            ).fetchone()
            if retracted:
                return {
                    "status": "ABSTAIN_RETRACTED", "fact": None,
                    "candidates": [self._public_fact(chosen)],
                    "valid_at": valid_moment, "known_at": known_moment,
                }
            return {
                "status": "FOUND", "fact": self._public_fact(chosen),
                "candidates": [self._public_fact(chosen)],
                "valid_at": valid_moment, "known_at": known_moment,
            }

    def history(self, *, owner: str, fact_key: str) -> list[dict[str, Any]]:
        owner = _text(owner, "owner")
        key = _text(fact_key, "fact_key")
        with self._connect() as con:
            rows = con.execute(
                """SELECT * FROM facts WHERE owner=? AND fact_key=?
                   ORDER BY observed_at,recorded_at,fact_id""",
                (owner, key),
            ).fetchall()
        return [self._public_fact(row) for row in rows]

    def list_quarantined(self, *, owner: str) -> list[dict[str, Any]]:
        owner = _text(owner, "owner")
        with self._connect() as con:
            rows = con.execute(
                """SELECT * FROM facts WHERE owner=? AND origin_class IN ('untrusted','system')
                   ORDER BY recorded_at,fact_id""",
                (owner,),
            ).fetchall()
        return [self._public_fact(row) for row in rows]

    @staticmethod
    def _public_fact(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "fact_id": row["fact_id"], "fact_key": row["fact_key"],
            "value": json.loads(row["value_json"]), "observed_at": row["observed_at"],
            "recorded_at": row["recorded_at"], "origin_class": row["origin_class"],
            "source_ref": row["source_ref"], "session_kind": row["session_kind"],
        }
