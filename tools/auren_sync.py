#!/usr/bin/env python3
"""Transactional outbox/inbox primitives for AUREN-9.

This module deliberately provides durable local primitives only. It does not
perform network delivery, cross-repository writes, or automatic promotion.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def payload_hash(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def make_event(*, event_id: str, event_type: str, schema_version: int,
               aggregate_type: str, aggregate_id: str, aggregate_version: int,
               payload: dict[str, Any], source_ref: str = "",
               source_commit: str = "", sensitivity: str = "INTERNAL",
               access_scope: str = "RESTRICTED",
               event_time: str | None = None, recorded_at: str | None = None) -> dict[str, Any]:
    required = (event_id, event_type, aggregate_type, aggregate_id)
    if any(not isinstance(v, str) or not v.strip() for v in required):
        raise ValueError("event identity/type fields must be non-empty strings")
    if not isinstance(schema_version, int) or schema_version < 1:
        raise ValueError("schema_version must be a positive integer")
    if not isinstance(aggregate_version, int) or aggregate_version < 1:
        raise ValueError("aggregate_version must be a positive integer")
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    body = {
        "event_id": event_id, "event_type": event_type,
        "schema_version": schema_version, "aggregate_type": aggregate_type,
        "aggregate_id": aggregate_id, "aggregate_version": aggregate_version,
        "event_time": event_time, "recorded_at": recorded_at or utc_now(),
        "source_ref": source_ref, "source_commit": source_commit,
        "sensitivity": sensitivity, "access_scope": access_scope,
        "payload": payload,
    }
    return {**body, "payload_sha256": payload_hash(body)}


def _event_body(event: dict[str, Any]) -> dict[str, Any]:
    body = {k: v for k, v in event.items() if k not in {"payload_sha256", "lease_token", "target_id"}}
    digest = payload_hash(body)
    if event.get("payload_sha256") != digest:
        raise ValueError("event payload hash mismatch")
    return body


def enqueue_event(conn: sqlite3.Connection, event: dict[str, Any]) -> str:
    """Insert inside the caller's domain transaction; never commits itself."""
    body = _event_body(event)
    event_id = body["event_id"]
    raw = canonical_json(body)
    digest = event["payload_sha256"]
    old = conn.execute(
        "SELECT payload_sha256 FROM sync_outbox WHERE event_id=?", (event_id,)
    ).fetchone()
    if old:
        if old[0] != digest:
            raise ValueError("event_id reused with different payload")
        return event_id
    conn.execute(
        """INSERT INTO sync_outbox
        (event_id,event_type,schema_version,aggregate_type,aggregate_id,
         aggregate_version,event_json,payload_sha256,status)
        VALUES(?,?,?,?,?,?,?,?, 'PENDING')""",
        (event_id, body["event_type"], body["schema_version"],
         body["aggregate_type"], body["aggregate_id"], body["aggregate_version"],
         raw, digest),
    )
    return event_id


def claim_batch(conn: sqlite3.Connection, *, target_id: str, limit: int = 20,
                lease_seconds: int = 60, now: str | None = None) -> list[dict[str, Any]]:
    if not target_id or limit < 1 or lease_seconds < 1:
        raise ValueError("target_id, positive limit and positive lease are required")
    now = now or utc_now()
    try:
        now_dt = datetime.fromisoformat(now.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("now must be an ISO-8601 timestamp") from exc
    lease_until = (now_dt + timedelta(seconds=lease_seconds)).isoformat().replace("+00:00", "Z")
    token = uuid.uuid4().hex
    with conn:
        # Expired leases are retried; they are not silently acknowledged.
        conn.execute(
            """UPDATE sync_outbox SET status='RETRY_WAIT', lease_token=NULL,
               lease_until=NULL, last_error='lease expired before acknowledgement'
               WHERE status='IN_FLIGHT' AND lease_until <= ?""", (now,)
        )
        rows = conn.execute(
            """SELECT event_id,event_json,payload_sha256 FROM sync_outbox
               WHERE status IN ('PENDING','RETRY_WAIT') AND available_at <= ?
               ORDER BY created_at,event_id LIMIT ?""", (now, limit)
        ).fetchall()
        claimed = []
        for row in rows:
            conn.execute(
                """UPDATE sync_outbox SET status='IN_FLIGHT',lease_token=?,
                   lease_until=?,target_id=?,attempts=attempts+1
                   WHERE event_id=? AND status IN ('PENDING','RETRY_WAIT')""",
                (token, lease_until, target_id, row["event_id"]),
            )
            event = json.loads(row["event_json"])
            event["payload_sha256"] = row["payload_sha256"]
            event["lease_token"] = token
            event["target_id"] = target_id
            claimed.append(event)
    return claimed


def receive_event(conn: sqlite3.Connection, event: dict[str, Any], *,
                  consumer_id: str,
                  apply: Callable[[sqlite3.Connection, dict[str, Any]], None] | None = None) -> dict[str, str]:
    """Persist inbox + receipt atomically with an optional local domain effect.

    The callback must use the supplied connection and must not commit. A
    duplicate with the same digest is acknowledged without reapplying it.
    A reused event ID with a different digest is quarantined.
    """
    if not consumer_id:
        raise ValueError("consumer_id is required")
    body = _event_body(event)
    event_id, digest = body["event_id"], event["payload_sha256"]
    with conn:
        old = conn.execute(
            "SELECT payload_sha256 FROM sync_inbox WHERE consumer_id=? AND event_id=?",
            (consumer_id, event_id),
        ).fetchone()
        if old:
            if old[0] == digest:
                receipt = conn.execute(
                    """SELECT payload_sha256,outcome FROM sync_receipts
                       WHERE consumer_id=? AND event_id=?""", (consumer_id, event_id)
                ).fetchone()
                if receipt and receipt["payload_sha256"] == digest and receipt["outcome"] == "COMMITTED":
                    return {"status": "DUPLICATE", "event_id": event_id, "payload_sha256": digest}
                conn.execute(
                    """INSERT OR IGNORE INTO sync_quarantine
                       (consumer_id,event_id,payload_sha256,event_json,reason)
                       VALUES(?,?,?,?,?)""",
                    (consumer_id, event_id, digest, canonical_json(body),
                     "inbox exists but matching durable receipt is missing or inconsistent"),
                )
                return {"status": "QUARANTINED", "event_id": event_id, "payload_sha256": digest}
            conn.execute(
                """INSERT OR IGNORE INTO sync_quarantine
                   (consumer_id,event_id,payload_sha256,event_json,reason)
                   VALUES(?,?,?,?,?)""",
                (consumer_id, event_id, digest, canonical_json(body),
                 "same event_id received with different payload hash"),
            )
            return {"status": "QUARANTINED", "event_id": event_id, "payload_sha256": digest}
        conn.execute(
            "INSERT INTO sync_inbox(consumer_id,event_id,payload_sha256,event_json) VALUES(?,?,?,?)",
            (consumer_id, event_id, digest, canonical_json(body)),
        )
        if apply is not None:
            apply(conn, body)
        conn.execute(
            """INSERT INTO sync_receipts(consumer_id,event_id,payload_sha256,outcome)
               VALUES(?,?,?,'COMMITTED')""", (consumer_id, event_id, digest)
        )
    return {"status": "ACCEPTED", "event_id": event_id, "payload_sha256": digest}


def acknowledge(conn: sqlite3.Connection, *, event_id: str, payload_sha256: str,
                consumer_id: str) -> None:
    receipt = conn.execute(
        """SELECT payload_sha256,outcome FROM sync_receipts
           WHERE consumer_id=? AND event_id=?""", (consumer_id, event_id)
    ).fetchone()
    if not receipt or receipt["outcome"] != "COMMITTED" or receipt["payload_sha256"] != payload_sha256:
        raise ValueError("durable matching receiver receipt not found")
    existing = conn.execute(
        "SELECT status,payload_sha256,target_id FROM sync_outbox WHERE event_id=?", (event_id,)
    ).fetchone()
    if existing and existing["status"] == "ACKNOWLEDGED":
        if existing["payload_sha256"] == payload_sha256 and existing["target_id"] == consumer_id:
            return
        raise ValueError("acknowledged event conflicts with supplied receipt")
    with conn:
        cur = conn.execute(
            """UPDATE sync_outbox SET status='ACKNOWLEDGED',acknowledged_at=?,
               lease_token=NULL,lease_until=NULL,last_error=''
               WHERE event_id=? AND payload_sha256=? AND status='IN_FLIGHT'
               AND target_id=?""",
            (utc_now(), event_id, payload_sha256, consumer_id),
        )
        if cur.rowcount != 1:
            raise ValueError("outbox event is not in-flight for this target or hash")


def defer_event(conn: sqlite3.Connection, *, event_id: str, lease_token: str,
                error: str, max_attempts: int = 8, available_at: str | None = None) -> str:
    row = conn.execute(
        "SELECT attempts FROM sync_outbox WHERE event_id=? AND status='IN_FLIGHT' AND lease_token=?",
        (event_id, lease_token),
    ).fetchone()
    if not row:
        raise ValueError("active lease not found")
    status = "QUARANTINED" if row["attempts"] >= max_attempts else "RETRY_WAIT"
    with conn:
        conn.execute(
            """UPDATE sync_outbox SET status=?,available_at=?,last_error=?,
               lease_token=NULL,lease_until=NULL WHERE event_id=? AND lease_token=?""",
            (status, available_at or utc_now(), error[:2000], event_id, lease_token),
        )
    return status


def verify_sync_state(conn: sqlite3.Connection) -> list[dict[str, str]]:
    """Read-only consistency audit for outbox/inbox/receipt state."""
    errors: list[dict[str, str]] = []
    for row in conn.execute("SELECT * FROM sync_outbox ORDER BY event_id"):
        try:
            body = json.loads(row["event_json"])
            if payload_hash(body) != row["payload_sha256"]:
                errors.append({"event_id": row["event_id"], "reason": "outbox_payload_hash_mismatch"})
            if body.get("event_id") != row["event_id"]:
                errors.append({"event_id": row["event_id"], "reason": "outbox_event_identity_mismatch"})
        except (TypeError, ValueError, json.JSONDecodeError):
            errors.append({"event_id": row["event_id"], "reason": "outbox_event_json_invalid"})
        if row["status"] == "IN_FLIGHT" and not all(
            row[k] for k in ("lease_token", "lease_until", "target_id")
        ):
            errors.append({"event_id": row["event_id"], "reason": "inflight_lease_incomplete"})
        if row["status"] != "IN_FLIGHT" and row["lease_token"]:
            errors.append({"event_id": row["event_id"], "reason": "lease_present_outside_inflight"})
        if row["status"] == "ACKNOWLEDGED":
            if not row["acknowledged_at"]:
                errors.append({"event_id": row["event_id"], "reason": "acknowledged_without_timestamp"})
            receipt = conn.execute(
                """SELECT payload_sha256,outcome FROM sync_receipts
                   WHERE consumer_id=? AND event_id=?""",
                (row["target_id"], row["event_id"]),
            ).fetchone()
            if not receipt or receipt["payload_sha256"] != row["payload_sha256"] or receipt["outcome"] != "COMMITTED":
                errors.append({"event_id": row["event_id"], "reason": "acknowledgement_without_matching_receipt"})
    for row in conn.execute("SELECT * FROM sync_inbox"):
        receipt = conn.execute(
            """SELECT payload_sha256 FROM sync_receipts
               WHERE consumer_id=? AND event_id=?""",
            (row["consumer_id"], row["event_id"]),
        ).fetchone()
        if not receipt or receipt["payload_sha256"] != row["payload_sha256"]:
            errors.append({"event_id": row["event_id"], "reason": "inbox_receipt_missing_or_mismatched"})
    for row in conn.execute("SELECT * FROM sync_receipts"):
        inbox = conn.execute(
            """SELECT payload_sha256 FROM sync_inbox
               WHERE consumer_id=? AND event_id=?""",
            (row["consumer_id"], row["event_id"]),
        ).fetchone()
        if not inbox or inbox["payload_sha256"] != row["payload_sha256"]:
            errors.append({"event_id": row["event_id"], "reason": "receipt_inbox_missing_or_mismatched"})
    return errors
