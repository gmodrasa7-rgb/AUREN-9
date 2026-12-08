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
    if not isinstance(event, dict):
        raise ValueError("event envelope must be an object")
    body = {k: v for k, v in event.items() if k not in {"payload_sha256", "lease_token", "target_id"}}
    required_text = ("event_id", "event_type", "aggregate_type", "aggregate_id")
    if any(not isinstance(body.get(k), str) or not body[k].strip() for k in required_text):
        raise ValueError("event identity/type fields must be non-empty strings")
    if type(body.get("schema_version")) is not int or body["schema_version"] < 1:
        raise ValueError("schema_version must be a positive integer")
    if type(body.get("aggregate_version")) is not int or body["aggregate_version"] < 1:
        raise ValueError("aggregate_version must be a positive integer")
    if not isinstance(body.get("payload"), dict):
        raise ValueError("event payload must be an object")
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
    """Atomically lease eligible events; return only rows actually updated.

    BEGIN IMMEDIATE must precede the eligibility SELECT. Each event receives
    a unique lease token. Earlier aggregate versions block later versions
    until acknowledged.
    """
    if not isinstance(target_id, str) or not target_id.strip() or limit < 1 or lease_seconds < 1:
        raise ValueError("target_id, positive limit and positive lease are required")
    if conn.in_transaction:
        raise RuntimeError("claim_batch requires a connection with no active transaction")
    now = now or utc_now()
    try:
        now_dt = datetime.fromisoformat(now.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError as exc:
        raise ValueError("now must be an ISO-8601 timestamp") from exc
    # Fixed-width UTC timestamps make SQLite's lexical expiry comparisons safe.
    now = now_dt.isoformat(timespec="microseconds").replace("+00:00", "Z")
    lease_until = (now_dt + timedelta(seconds=lease_seconds)).isoformat(
        timespec="microseconds").replace("+00:00", "Z")

    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            """UPDATE sync_outbox SET status='RETRY_WAIT', lease_token=NULL,
               lease_until=NULL, last_error='lease expired before acknowledgement'
               WHERE status='IN_FLIGHT' AND lease_until <= ?""", (now,)
        )
        rows = conn.execute(
            """SELECT o.event_id,o.event_json,o.payload_sha256
               FROM sync_outbox AS o
               WHERE o.status IN ('PENDING','RETRY_WAIT') AND o.available_at <= ?
                 AND NOT EXISTS (
                   SELECT 1 FROM sync_outbox AS prior
                   WHERE prior.aggregate_type=o.aggregate_type
                     AND prior.aggregate_id=o.aggregate_id
                     AND prior.aggregate_version < o.aggregate_version
                     AND prior.status <> 'ACKNOWLEDGED'
                 )
               ORDER BY o.created_at,o.event_id LIMIT ?""", (now, limit)
        ).fetchall()
        claimed: list[dict[str, Any]] = []
        for row in rows:
            lease_token = uuid.uuid4().hex
            cur = conn.execute(
                """UPDATE sync_outbox SET status='IN_FLIGHT',lease_token=?,
                   lease_until=?,target_id=?,attempts=attempts+1
                   WHERE event_id=? AND status IN ('PENDING','RETRY_WAIT')
                     AND available_at <= ?""",
                (lease_token, lease_until, target_id, row["event_id"], now),
            )
            if cur.rowcount != 1:
                continue
            event = json.loads(row["event_json"])
            event["payload_sha256"] = row["payload_sha256"]
            event["lease_token"] = lease_token
            event["target_id"] = target_id
            claimed.append(event)
        conn.commit()
        return claimed
    except Exception:
        conn.rollback()
        raise

def receive_event(conn: sqlite3.Connection, event: dict[str, Any], *,
                  consumer_id: str,
                  apply: Callable[[sqlite3.Connection, dict[str, Any]], None] | None = None) -> dict[str, str]:
    """Persist inbox + APPLIED receipt atomically with a required domain effect.

    For a new event, apply must use the supplied connection and must not
    commit. A duplicate with an existing APPLIED receipt is acknowledged
    without reapplying. A reused event ID with a different digest is quarantined.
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
                if receipt and receipt["payload_sha256"] == digest and receipt["outcome"] == "APPLIED":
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
        if apply is None:
            raise ValueError("apply callback is required before an APPLIED receipt can be issued")

        # A receiver advances each aggregate strictly one version at a time.
        # Missing predecessors are not receipted: the sender must retry after
        # the missing event has been applied. Initial state starts at version 1;
        # higher-version bootstrap requires an explicit snapshot protocol.
        cursor = conn.execute(
            """SELECT last_version FROM sync_aggregate_cursors
               WHERE consumer_id=? AND aggregate_type=? AND aggregate_id=?""",
            (consumer_id, body["aggregate_type"], body["aggregate_id"]),
        ).fetchone()
        current_version = cursor["last_version"] if cursor else 0
        incoming_version = body["aggregate_version"]
        if incoming_version <= current_version:
            reason = f"stale aggregate version: current={current_version}, incoming={incoming_version}"
            conn.execute(
                """INSERT OR IGNORE INTO sync_quarantine
                   (consumer_id,event_id,payload_sha256,event_json,reason)
                   VALUES(?,?,?,?,?)""",
                (consumer_id, event_id, digest, canonical_json(body), reason),
            )
            return {"status": "STALE", "event_id": event_id,
                    "expected_version": str(current_version + 1),
                    "current_version": str(current_version)}
        if incoming_version != current_version + 1:
            reason = f"aggregate version gap: expected={current_version + 1}, incoming={incoming_version}"
            conn.execute(
                """INSERT OR IGNORE INTO sync_quarantine
                   (consumer_id,event_id,payload_sha256,event_json,reason)
                   VALUES(?,?,?,?,?)""",
                (consumer_id, event_id, digest, canonical_json(body), reason),
            )
            return {"status": "GAP", "event_id": event_id,
                    "expected_version": str(current_version + 1),
                    "current_version": str(current_version)}

        conn.execute(
            "INSERT INTO sync_inbox(consumer_id,event_id,payload_sha256,event_json) VALUES(?,?,?,?)",
            (consumer_id, event_id, digest, canonical_json(body)),
        )
        apply(conn, body)
        conn.execute(
            """INSERT INTO sync_receipts(consumer_id,event_id,payload_sha256,outcome)
               VALUES(?,?,?,'APPLIED')""", (consumer_id, event_id, digest)
        )
        if cursor:
            changed = conn.execute(
                """UPDATE sync_aggregate_cursors
                   SET last_version=?,last_event_id=?,updated_at=?
                   WHERE consumer_id=? AND aggregate_type=? AND aggregate_id=?
                     AND last_version=?""",
                (incoming_version, event_id, utc_now(), consumer_id,
                 body["aggregate_type"], body["aggregate_id"], current_version),
            )
            if changed.rowcount != 1:
                raise RuntimeError("aggregate cursor changed during event application")
        else:
            conn.execute(
                """INSERT INTO sync_aggregate_cursors
                   (consumer_id,aggregate_type,aggregate_id,last_version,last_event_id)
                   VALUES(?,?,?,?,?)""",
                (consumer_id, body["aggregate_type"], body["aggregate_id"],
                 incoming_version, event_id),
            )
    return {"status": "ACCEPTED", "event_id": event_id, "payload_sha256": digest}


def get_receipt(conn: sqlite3.Connection, *, consumer_id: str, event_id: str,
                lease_token: str) -> dict[str, str]:
    """Read a durable receipt and echo the token from this delivery attempt.

    The lease token is transport correlation data, not part of the immutable
    receiver receipt. A redelivered event can therefore reuse its APPLIED
    receipt while echoing the new attempt's token.
    """
    if not isinstance(lease_token, str) or not lease_token:
        raise ValueError("current delivery lease_token is required")
    row = conn.execute(
        """SELECT consumer_id,event_id,payload_sha256,outcome,committed_at
           FROM sync_receipts WHERE consumer_id=? AND event_id=?""",
        (consumer_id, event_id),
    ).fetchone()
    if not row:
        raise ValueError("durable receiver receipt not found")
    receipt = dict(row)
    receipt["lease_token"] = lease_token
    return receipt


def acknowledge(conn: sqlite3.Connection, *, receipt: dict[str, str],
                now: str | None = None) -> None:
    """ACK only the exact, currently active delivery lease.

    The receiver's durable APPLIED receipt is immutable. The lease token is
    echoed in the receipt envelope for the current delivery attempt and must
    match the sender's active lease. It is not a substitute for transport
    authentication or a signed receipt.
    """
    required = ("consumer_id", "event_id", "payload_sha256", "outcome",
                "committed_at", "lease_token")
    if not isinstance(receipt, dict) or any(not receipt.get(k) for k in required):
        raise ValueError("complete durable receipt and delivery lease token are required")
    if receipt["outcome"] != "APPLIED":
        raise ValueError("receiver receipt outcome is not APPLIED")
    now = now or utc_now()
    try:
        now_dt = datetime.fromisoformat(now.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError as exc:
        raise ValueError("now must be an ISO-8601 timestamp") from exc
    now = now_dt.isoformat(timespec="microseconds").replace("+00:00", "Z")
    receipt_json = canonical_json({k: receipt[k] for k in required})
    receipt_digest = payload_hash({k: receipt[k] for k in required})
    event_id = receipt["event_id"]
    existing = conn.execute(
        """SELECT status,payload_sha256,target_id,lease_token,lease_until,
                  receiver_receipt_json
           FROM sync_outbox WHERE event_id=?""", (event_id,)
    ).fetchone()
    if not existing:
        raise ValueError("outbox event not found")
    if existing["payload_sha256"] != receipt["payload_sha256"] or existing["target_id"] != receipt["consumer_id"]:
        raise ValueError("receiver receipt does not match the outbox event and target")
    if existing["status"] == "ACKNOWLEDGED":
        if existing["receiver_receipt_json"] == receipt_json:
            return
        raise ValueError("acknowledged event conflicts with supplied receipt")
    if existing["status"] != "IN_FLIGHT":
        raise ValueError("outbox event is not in-flight for this target")
    if existing["lease_token"] != receipt["lease_token"]:
        raise ValueError("stale receipt: lease token does not match the active delivery")
    if not existing["lease_until"] or existing["lease_until"] <= now:
        raise ValueError("expired delivery lease cannot be acknowledged")
    with conn:
        cur = conn.execute(
            """UPDATE sync_outbox SET status='ACKNOWLEDGED',acknowledged_at=?,
               receiver_receipt_json=?,receiver_receipt_sha256=?,
               lease_token=NULL,lease_until=NULL,last_error=''
               WHERE event_id=? AND payload_sha256=? AND status='IN_FLIGHT'
               AND target_id=? AND lease_token=? AND lease_until>?""",
            (receipt["committed_at"], receipt_json, receipt_digest,
             event_id, receipt["payload_sha256"], receipt["consumer_id"],
             receipt["lease_token"], now),
        )
        if cur.rowcount != 1:
            raise ValueError("outbox event changed, expired, or lease was replaced before acknowledgement")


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
            if not row["acknowledged_at"] or not row["receiver_receipt_json"] or not row["receiver_receipt_sha256"]:
                errors.append({"event_id": row["event_id"], "reason": "acknowledged_without_receipt_evidence"})
            else:
                try:
                    receipt = json.loads(row["receiver_receipt_json"])
                    if payload_hash(receipt) != row["receiver_receipt_sha256"]:
                        errors.append({"event_id": row["event_id"], "reason": "acknowledgement_receipt_hash_mismatch"})
                    if (receipt.get("event_id") != row["event_id"]
                        or receipt.get("payload_sha256") != row["payload_sha256"]
                        or receipt.get("consumer_id") != row["target_id"]
                        or receipt.get("outcome") != "APPLIED"
                        or not receipt.get("lease_token")
                        or receipt.get("committed_at") != row["acknowledged_at"]):
                        errors.append({"event_id": row["event_id"], "reason": "acknowledgement_receipt_mismatch"})
                except (TypeError, ValueError, json.JSONDecodeError):
                    errors.append({"event_id": row["event_id"], "reason": "acknowledgement_receipt_invalid"})
        elif row["receiver_receipt_json"] or row["receiver_receipt_sha256"] or row["acknowledged_at"]:
            errors.append({"event_id": row["event_id"], "reason": "receipt_evidence_present_before_acknowledgement"})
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
    for row in conn.execute("SELECT * FROM sync_aggregate_cursors"):
        inbox = conn.execute(
            """SELECT payload_sha256,event_json FROM sync_inbox
               WHERE consumer_id=? AND event_id=?""",
            (row["consumer_id"], row["last_event_id"]),
        ).fetchone()
        receipt = conn.execute(
            """SELECT payload_sha256 FROM sync_receipts
               WHERE consumer_id=? AND event_id=?""",
            (row["consumer_id"], row["last_event_id"]),
        ).fetchone()
        if not inbox or not receipt or inbox["payload_sha256"] != receipt["payload_sha256"]:
            errors.append({"event_id": row["last_event_id"], "reason": "aggregate_cursor_receipt_missing"})
            continue
        try:
            body = json.loads(inbox["event_json"])
            if (body.get("aggregate_type") != row["aggregate_type"]
                or body.get("aggregate_id") != row["aggregate_id"]
                or body.get("aggregate_version") != row["last_version"]):
                errors.append({"event_id": row["last_event_id"], "reason": "aggregate_cursor_event_mismatch"})
        except (TypeError, ValueError, json.JSONDecodeError):
            errors.append({"event_id": row["last_event_id"], "reason": "aggregate_cursor_event_invalid"})
    return errors
