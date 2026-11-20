"""AUREN execution assurance v2: synthetic capability and provenance gate.

This module is a local policy primitive, not an authenticated production identity
provider. Callers must obtain identity, memory provenance, tool definitions, and
provider readback from trusted adapters. It performs no network or real side effects.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0.0"
STATES = {"PREPARED", "AUTHORIZED", "IN_FLIGHT", "SUCCEEDED_UNVERIFIED",
          "SUCCEEDED_VERIFIED", "FAILED_NO_EFFECT", "PARTIAL_EFFECT",
          "UNKNOWN", "CONFLICT", "REVOKED"}


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def sha256(value: Any) -> str:
    raw = value if isinstance(value, bytes) else canonical(value).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _required(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be non-empty text")
    return value.strip()


def _now(value: int | None = None) -> int:
    if value is None:
        return int(time.time())
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("timestamp must be a non-negative integer")
    return value


class AssuranceStore:
    """SQLite capability issuer and durable action-state gate.

    HMAC key is injected by the trusted host and must not be stored in this DB.
    The key is a test seam here; production key custody is out of scope.
    """

    def __init__(self, path: str | Path, signing_key: bytes):
        if str(path) == ":memory:":
            raise ValueError("file-backed DB required")
        if not isinstance(signing_key, bytes) or len(signing_key) < 32:
            raise ValueError("signing_key must contain at least 32 bytes")
        self.path, self._key = str(path), signing_key
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._db() as con:
            con.executescript("""
            CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS evidence(
              fact_id TEXT PRIMARY KEY, version_id TEXT NOT NULL, origin TEXT NOT NULL,
              value_digest TEXT NOT NULL, valid_until INTEGER, status TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS actions(
              logical_id TEXT PRIMARY KEY, tool TEXT NOT NULL, target TEXT NOT NULL,
              args_json TEXT NOT NULL, args_digest TEXT NOT NULL, context_digest TEXT NOT NULL,
              tool_digest TEXT NOT NULL, policy_version TEXT NOT NULL, state TEXT NOT NULL,
              created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL, receipt_digest TEXT);
            CREATE TABLE IF NOT EXISTS permits(
              nonce TEXT PRIMARY KEY, logical_id TEXT NOT NULL REFERENCES actions(logical_id),
              permit_digest TEXT NOT NULL, expires_at INTEGER NOT NULL, budget INTEGER NOT NULL,
              used INTEGER NOT NULL DEFAULT 0, revoked INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS action_evidence(
              logical_id TEXT NOT NULL REFERENCES actions(logical_id),
              arg_path TEXT NOT NULL, fact_id TEXT NOT NULL REFERENCES evidence(fact_id),
              PRIMARY KEY(logical_id,arg_path));
            CREATE TABLE IF NOT EXISTS events(
              seq INTEGER PRIMARY KEY AUTOINCREMENT, logical_id TEXT NOT NULL,
              event TEXT NOT NULL, detail_digest TEXT NOT NULL, at INTEGER NOT NULL);
            """)
            row = con.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
            if row is None:
                con.execute("INSERT INTO meta VALUES('schema_version',?)", (SCHEMA_VERSION,))
            elif row[0] != SCHEMA_VERSION:
                raise RuntimeError("unsupported schema version")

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

    def _event(self, con, logical_id: str, event: str, detail: Any, at: int):
        con.execute("INSERT INTO events(logical_id,event,detail_digest,at) VALUES(?,?,?,?)",
                    (logical_id, event, sha256(detail), at))

    def register_evidence(self, *, fact_id: str, version_id: str, origin: str,
                          value: Any, valid_until: int | None = None,
                          status: str = "CURRENT") -> None:
        fact_id, version_id = _required(fact_id, "fact_id"), _required(version_id, "version_id")
        if origin not in {"owner", "authenticated_user", "agent", "untrusted", "system"}:
            raise ValueError("unsupported origin")
        if status not in {"CURRENT", "SUPERSEDED", "RETRACTED", "CONFLICT", "QUARANTINED"}:
            raise ValueError("unsupported evidence status")
        if valid_until is not None:
            _now(valid_until)
        with self._db() as con:
            con.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?)",
                        (fact_id, version_id, origin, sha256(value), valid_until, status))

    def prepare(self, *, logical_id: str, tool: str, target: str, arguments: dict,
                context: dict, tool_definition: Any, evidence_map: dict[str, str],
                policy_version: str = "AUREN-CAP-V1", at: int | None = None) -> dict:
        now = _now(at)
        logical_id, tool, target = (_required(logical_id, "logical_id"),
                                    _required(tool, "tool"), _required(target, "target"))
        if not isinstance(arguments, dict) or not isinstance(context, dict) or not isinstance(evidence_map, dict):
            raise ValueError("arguments, context and evidence_map must be objects")
        if set(evidence_map) != set(arguments):
            raise PermissionError("every action argument must have exactly one evidence mapping")
        for path, fact_id in evidence_map.items():
            if path not in arguments or not isinstance(fact_id, str) or not fact_id:
                raise PermissionError("invalid argument provenance mapping")
        args_json = canonical(arguments)
        args_digest = sha256({"tool": tool, "target": target, "arguments": arguments})
        tool_digest, context_digest = sha256(tool_definition), sha256(context)
        with self._db() as con:
            if con.execute("SELECT 1 FROM actions WHERE logical_id=?", (logical_id,)).fetchone():
                raise ValueError("logical_action_id already exists")
            for path, fact_id in evidence_map.items():
                ev = con.execute("SELECT * FROM evidence WHERE fact_id=?", (fact_id,)).fetchone()
                if ev is None or ev["origin"] not in {"owner", "authenticated_user"}:
                    raise PermissionError(f"evidence not trusted for {path}")
                if ev["status"] != "CURRENT" or (ev["valid_until"] is not None and ev["valid_until"] < now):
                    raise PermissionError(f"evidence stale, superseded, or invalid for {path}")
                if ev["value_digest"] != sha256(arguments[path]):
                    raise PermissionError(f"argument does not match evidence for {path}")
            con.execute("""INSERT INTO actions VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL)""",
                        (logical_id, tool, target, args_json, args_digest, context_digest,
                         tool_digest, policy_version, "PREPARED", now, now))
            for path, fact_id in evidence_map.items():
                con.execute("INSERT INTO action_evidence VALUES(?,?,?)", (logical_id, path, fact_id))
            self._event(con, logical_id, "PREPARED", {"args": args_digest, "tool": tool_digest}, now)
        return {"logical_action_id": logical_id, "arguments_digest": args_digest,
                "context_digest": context_digest, "tool_definition_digest": tool_digest,
                "state": "PREPARED"}

    def issue_capability(self, logical_id: str, *, context: dict, tool_definition: Any,
                         expires_at: int, budget: int = 1, at: int | None = None) -> str:
        now = _now(at)
        if isinstance(budget, bool) or not isinstance(budget, int) or budget != 1:
            raise ValueError("v1 permits exactly one dispatch")
        if isinstance(expires_at, bool) or not isinstance(expires_at, int) or expires_at <= now:
            raise ValueError("capability expiry must be in the future")
        nonce = secrets.token_hex(16)
        with self._db() as con:
            action = con.execute("SELECT * FROM actions WHERE logical_id=?", (logical_id,)).fetchone()
            if action is None or action["state"] != "PREPARED":
                raise PermissionError("action is not prepared")
            if sha256(context) != action["context_digest"] or sha256(tool_definition) != action["tool_digest"]:
                raise PermissionError("context or tool definition changed")
            payload = {"nonce": nonce, "logical_id": logical_id, "args_digest": action["args_digest"],
                       "context_digest": action["context_digest"], "tool_digest": action["tool_digest"],
                       "expires_at": expires_at, "budget": budget, "policy": action["policy_version"]}
            signature = hmac.new(self._key, canonical(payload).encode(), hashlib.sha256).hexdigest()
            token = canonical({"payload": payload, "signature": signature})
            con.execute("INSERT INTO permits(nonce,logical_id,permit_digest,expires_at,budget) VALUES(?,?,?,?,?)",
                        (nonce, logical_id, sha256(token), expires_at, budget))
            con.execute("UPDATE actions SET state='AUTHORIZED',updated_at=? WHERE logical_id=?", (now, logical_id))
            self._event(con, logical_id, "CAPABILITY_ISSUED", {"nonce": nonce, "expires_at": expires_at}, now)
        return token

    def revoke(self, logical_id: str, *, at: int | None = None) -> None:
        now = _now(at)
        with self._db() as con:
            action = con.execute("SELECT state FROM actions WHERE logical_id=?", (logical_id,)).fetchone()
            if action is None:
                raise KeyError(logical_id)
            if action["state"] in {"IN_FLIGHT", "SUCCEEDED_UNVERIFIED", "SUCCEEDED_VERIFIED"}:
                raise PermissionError("in-flight or completed action requires reconciliation, not revocation")
            con.execute("UPDATE permits SET revoked=1 WHERE logical_id=?", (logical_id,))
            con.execute("UPDATE actions SET state='REVOKED',updated_at=? WHERE logical_id=?", (now, logical_id))
            self._event(con, logical_id, "REVOKED", {}, now)

    def dispatch_claim(self, token: str, *, context: dict, tool_definition: Any,
                       tool: str, target: str, arguments: dict, at: int | None = None) -> dict:
        now = _now(at)
        try:
            decoded = json.loads(token)
            payload, signature = decoded["payload"], decoded["signature"]
        except Exception as exc:
            raise PermissionError("malformed capability") from exc
        expected = hmac.new(self._key, canonical(payload).encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise PermissionError("invalid capability signature")
        logical_id, nonce = payload.get("logical_id"), payload.get("nonce")
        with self._db() as con:
            con.execute("BEGIN IMMEDIATE")
            action = con.execute("SELECT * FROM actions WHERE logical_id=?", (logical_id,)).fetchone()
            permit = con.execute("SELECT * FROM permits WHERE nonce=?", (nonce,)).fetchone()
            if (action is None or permit is None or permit["revoked"] or permit["used"]
                or permit["logical_id"] != logical_id or permit["permit_digest"] != sha256(token)):
                raise PermissionError("capability absent, revoked, altered, or already consumed")
            if (permit["expires_at"] <= now or payload.get("expires_at") != permit["expires_at"]
                or payload.get("budget") != 1):
                raise PermissionError("capability expired or budget invalid")
            evidence_rows = con.execute(
                """SELECT e.* FROM action_evidence ae JOIN evidence e ON e.fact_id=ae.fact_id
                   WHERE ae.logical_id=?""", (logical_id,)
            ).fetchall()
            if len(evidence_rows) != len(json.loads(action["args_json"])):
                raise PermissionError("argument provenance changed or is incomplete")
            for ev in evidence_rows:
                if (ev["origin"] not in {"owner", "authenticated_user"} or ev["status"] != "CURRENT"
                    or (ev["valid_until"] is not None and ev["valid_until"] < now)):
                    raise PermissionError("evidence expired, superseded, or revoked before dispatch")
            actual = sha256({"tool": tool, "target": target, "arguments": arguments})
            if (action["state"] != "AUTHORIZED" or actual != action["args_digest"]
                or actual != payload.get("args_digest") or sha256(context) != action["context_digest"]
                or sha256(tool_definition) != action["tool_digest"]
                or tool != action["tool"] or target != action["target"]):
                raise PermissionError("exact action, context, target, or tool integrity mismatch")
            con.execute("UPDATE permits SET used=1 WHERE nonce=?", (nonce,))
            con.execute("UPDATE actions SET state='IN_FLIGHT',updated_at=? WHERE logical_id=?", (now, logical_id))
            self._event(con, logical_id, "DISPATCH_CLAIMED", {"nonce": nonce, "args": actual}, now)
        return {"logical_action_id": logical_id, "state": "IN_FLIGHT",
                "effect_digest": actual, "dispatch_allowed": True}

    def record_outcome(self, logical_id: str, *, outcome: str, provider_receipt: Any = None,
                       at: int | None = None) -> str:
        now = _now(at)
        if outcome not in {"SUCCEEDED_UNVERIFIED", "FAILED_NO_EFFECT", "PARTIAL_EFFECT", "UNKNOWN"}:
            raise ValueError("unsupported outcome")
        with self._db() as con:
            row = con.execute("SELECT state FROM actions WHERE logical_id=?", (logical_id,)).fetchone()
            if row is None:
                raise KeyError(logical_id)
            if row["state"] != "IN_FLIGHT":
                raise PermissionError("only IN_FLIGHT actions can record an outcome")
            receipt = sha256(provider_receipt) if provider_receipt is not None else None
            con.execute("UPDATE actions SET state=?,receipt_digest=?,updated_at=? WHERE logical_id=?",
                        (outcome, receipt, now, logical_id))
            self._event(con, logical_id, outcome, {"receipt": receipt}, now)
        return outcome

    def reconcile(self, logical_id: str, *, provider_state: str, receipt_matches: bool,
                  at: int | None = None) -> str:
        now = _now(at)
        if provider_state not in {"EFFECT_PRESENT", "NO_EFFECT_CONFIRMED", "PARTIAL", "CONFLICT", "NOT_VISIBLE"}:
            raise ValueError("invalid provider_state")
        with self._db() as con:
            row = con.execute("SELECT state FROM actions WHERE logical_id=?", (logical_id,)).fetchone()
            if row is None:
                raise KeyError(logical_id)
            if row["state"] not in {"UNKNOWN", "SUCCEEDED_UNVERIFIED", "PARTIAL_EFFECT"}:
                raise PermissionError("action is not reconcilable")
            if provider_state == "EFFECT_PRESENT" and receipt_matches:
                state = "SUCCEEDED_VERIFIED"
            elif provider_state == "NO_EFFECT_CONFIRMED":
                state = "FAILED_NO_EFFECT"
            elif provider_state == "PARTIAL":
                state = "PARTIAL_EFFECT"
            elif provider_state == "CONFLICT" or (provider_state == "EFFECT_PRESENT" and not receipt_matches):
                state = "CONFLICT"
            else:
                state = "UNKNOWN"
            con.execute("UPDATE actions SET state=?,updated_at=? WHERE logical_id=?", (state, now, logical_id))
            self._event(con, logical_id, "RECONCILED", {"provider_state": provider_state,
                                                        "receipt_matches": receipt_matches, "state": state}, now)
        return state

    def inspect(self, logical_id: str) -> dict:
        with self._db() as con:
            row = con.execute("SELECT * FROM actions WHERE logical_id=?", (logical_id,)).fetchone()
            if row is None:
                raise KeyError(logical_id)
            events = con.execute("SELECT event,detail_digest,at FROM events WHERE logical_id=? ORDER BY seq",
                                 (logical_id,)).fetchall()
        result = dict(row)
        result["arguments"] = json.loads(result.pop("args_json"))
        result["events"] = [dict(e) for e in events]
        return result
