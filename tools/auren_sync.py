#!/usr/bin/env python3
"""Transactional outbox/inbox primitives for AUREN-9.

This module deliberately provides durable local primitives only. It does not
perform network delivery, cross-repository writes, or automatic promotion.
"""
from __future__ import annotations

import hashlib
import json
import random
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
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


def enqueue_domain_event(conn: sqlite3.Connection, *, event_type: str,
                         aggregate_type: str, aggregate_id: str,
                         payload: dict[str, Any], sensitivity: str = "INTERNAL",
                         access_scope: str = "RESTRICTED",
                         source_ref: str = "", source_commit: str = "",
                         target_ids: list[str] | None = None) -> str:
    """Atomically version and enqueue a full-state domain event.

    Call only after the domain mutation, inside the same active SQLite
    transaction. The version counter and outbox row therefore roll back with
    the domain write. Existing outbox versions are considered during recovery.
    """
    if not conn.in_transaction:
        raise RuntimeError("enqueue_domain_event requires the caller's active domain transaction")
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    current = conn.execute(
        """SELECT MAX(v) FROM (
             SELECT last_version AS v FROM sync_aggregate_versions
             WHERE aggregate_type=? AND aggregate_id=?
             UNION ALL
             SELECT aggregate_version AS v FROM sync_outbox
             WHERE aggregate_type=? AND aggregate_id=?
           )""",
        (aggregate_type, aggregate_id, aggregate_type, aggregate_id),
    ).fetchone()[0]
    version = int(current or 0) + 1
    conn.execute(
        """INSERT INTO sync_aggregate_versions(aggregate_type,aggregate_id,last_version)
           VALUES(?,?,?)
           ON CONFLICT(aggregate_type,aggregate_id)
           DO UPDATE SET last_version=excluded.last_version""",
        (aggregate_type, aggregate_id, version),
    )
    event = make_event(
        event_id="evt_" + uuid.uuid4().hex,
        event_type=event_type, schema_version=1,
        aggregate_type=aggregate_type, aggregate_id=aggregate_id,
        aggregate_version=version, payload=payload,
        source_ref=source_ref, source_commit=source_commit,
        sensitivity=sensitivity, access_scope=access_scope,
    )
    event_id = enqueue_event(conn, event)
    if target_ids is not None:
        # Domain write, outbox event and immutable target fan-out share the
        # caller's transaction. An empty list is rejected by registration.
        register_event_targets(conn, event_id=event_id, target_ids=target_ids)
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
                   SELECT 1 FROM sync_outbox_deliveries d
                   WHERE d.event_id=o.event_id
                 )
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



def replay_quarantined_gaps(
    conn: sqlite3.Connection, *, consumer_id: str,
    apply: Callable[[sqlite3.Connection, dict[str, Any]], None],
    fetch_event: Callable[[str, str, int], dict[str, Any] | None],
    max_events: int = 100,
) -> list[dict[str, Any]]:
    """Replay quarantined aggregate gaps after fetching missing predecessors.

    This is a bounded local orchestration primitive, not a background worker
    or network client. fetch_event(aggregate_type, aggregate_id, version) is
    supplied by the caller and must return a hash-valid event envelope or
    None. Each event is applied through receive_event's inbox/effect/receipt
    transaction. Quarantine rows remain immutable audit evidence.
    """
    if not isinstance(consumer_id, str) or not consumer_id.strip():
        raise ValueError("consumer_id is required")
    if not callable(apply) or not callable(fetch_event):
        raise ValueError("apply and fetch_event callbacks are required")
    if type(max_events) is not int or max_events < 1:
        raise ValueError("max_events must be a positive integer")

    rows = conn.execute(
        """SELECT event_id,payload_sha256,event_json
           FROM sync_quarantine
           WHERE consumer_id=? AND reason LIKE 'aggregate version gap:%'
           ORDER BY quarantine_id""",
        (consumer_id,),
    ).fetchall()
    outcomes: list[dict[str, Any]] = []
    replayed = 0

    for row in rows:
        body = json.loads(row["event_json"])
        if payload_hash(body) != row["payload_sha256"]:
            raise ValueError("quarantined gap event hash mismatch")
        gap_event = {**body, "payload_sha256": row["payload_sha256"]}
        aggregate_type, aggregate_id = body["aggregate_type"], body["aggregate_id"]
        target_version = body["aggregate_version"]

        cursor = conn.execute(
            """SELECT last_version FROM sync_aggregate_cursors
               WHERE consumer_id=? AND aggregate_type=? AND aggregate_id=?""",
            (consumer_id, aggregate_type, aggregate_id),
        ).fetchone()
        current = cursor["last_version"] if cursor else 0

        while current < target_version - 1:
            if replayed >= max_events:
                outcomes.append({
                    "event_id": row["event_id"], "status": "LIMIT_REACHED",
                    "replayed_events": replayed,
                })
                return outcomes
            expected = current + 1
            predecessor = fetch_event(aggregate_type, aggregate_id, expected)
            if predecessor is None:
                outcomes.append({
                    "event_id": row["event_id"], "status": "BLOCKED",
                    "expected_version": expected, "current_version": current,
                })
                break
            predecessor_body = _event_body(predecessor)
            if (predecessor_body["aggregate_type"] != aggregate_type
                or predecessor_body["aggregate_id"] != aggregate_id
                or predecessor_body["aggregate_version"] != expected):
                raise ValueError("fetched predecessor does not match requested aggregate version")
            result = receive_event(
                conn, predecessor, consumer_id=consumer_id, apply=apply
            )
            if result["status"] not in {"ACCEPTED", "DUPLICATE"}:
                outcomes.append({
                    "event_id": row["event_id"], "status": "BLOCKED",
                    "expected_version": expected, "predecessor_status": result["status"],
                })
                break
            replayed += 1
            updated = conn.execute(
                """SELECT last_version FROM sync_aggregate_cursors
                   WHERE consumer_id=? AND aggregate_type=? AND aggregate_id=?""",
                (consumer_id, aggregate_type, aggregate_id),
            ).fetchone()
            current = updated["last_version"] if updated else 0
            if current < expected:
                raise RuntimeError("predecessor receipt exists without advancing aggregate cursor")
        else:
            result = receive_event(
                conn, gap_event, consumer_id=consumer_id, apply=apply
            )
            outcomes.append({
                "event_id": row["event_id"], "status": result["status"],
                "replayed_events": replayed,
            })
            continue
        # A missing predecessor or non-applicable predecessor blocks this gap;
        # later quarantined gaps for other aggregates may still be processed.
    return outcomes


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
            (now, receipt_json, receipt_digest,
             event_id, receipt["payload_sha256"], receipt["consumer_id"],
             receipt["lease_token"], now),
        )
        if cur.rowcount != 1:
            raise ValueError("outbox event changed, expired, or lease was replaced before acknowledgement")


def compute_retry_available_at(*, attempt: int, now: str | None = None,
                               base_delay_seconds: float = 1.0,
                               max_delay_seconds: float = 300.0,
                               retry_after: str | int | float | None = None,
                               random_value: float | None = None) -> str:
    """Return a capped exponential full-jitter retry time.

    Retry-After accepts RFC 9110 delay-seconds or HTTP-date. A valid server
    delay is a minimum and is not shortened by the local exponential cap.
    random_value is injectable for deterministic tests; production uses
    random.random().
    """
    if type(attempt) is not int or attempt < 1:
        raise ValueError("attempt must be a positive integer")
    if base_delay_seconds <= 0 or max_delay_seconds <= 0:
        raise ValueError("retry delay bounds must be positive")
    now = now or utc_now()
    try:
        now_dt = datetime.fromisoformat(now.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError as exc:
        raise ValueError("now must be an ISO-8601 timestamp") from exc

    ceiling = min(float(base_delay_seconds), float(max_delay_seconds))
    for _ in range(min(attempt - 1, 64)):
        ceiling = min(float(max_delay_seconds), ceiling * 2.0)
        if ceiling >= max_delay_seconds:
            break
    sample = random.random() if random_value is None else float(random_value)
    if not 0.0 <= sample <= 1.0:
        raise ValueError("random_value must be between 0 and 1")
    delay = sample * ceiling

    if retry_after is not None:
        if isinstance(retry_after, (int, float)) and not isinstance(retry_after, bool):
            server_delay = float(retry_after)
        elif isinstance(retry_after, str):
            value = retry_after.strip()
            if value.isdigit():
                server_delay = float(value)
            else:
                try:
                    retry_dt = parsedate_to_datetime(value)
                    if retry_dt.tzinfo is None:
                        retry_dt = retry_dt.replace(tzinfo=timezone.utc)
                    server_delay = (retry_dt.astimezone(timezone.utc) - now_dt).total_seconds()
                except (TypeError, ValueError, OverflowError) as exc:
                    raise ValueError("Retry-After must be delay-seconds or HTTP-date") from exc
        else:
            raise ValueError("Retry-After must be delay-seconds or HTTP-date")
        if server_delay < 0:
            server_delay = 0.0
        delay = max(delay, server_delay)

    return (now_dt + timedelta(seconds=delay)).isoformat(
        timespec="microseconds").replace("+00:00", "Z")


def defer_event(conn: sqlite3.Connection, *, event_id: str, lease_token: str,
                error: str, max_attempts: int = 8, available_at: str | None = None,
                retry_after: str | int | float | None = None,
                base_delay_seconds: float = 1.0,
                max_delay_seconds: float = 300.0,
                random_value: float | None = None,
                now: str | None = None) -> str:
    if not isinstance(error, str) or not error:
        raise ValueError("error must be a non-empty string")
    if type(max_attempts) is not int or max_attempts < 1:
        raise ValueError("max_attempts must be a positive integer")
    now = now or utc_now()
    try:
        now_dt = datetime.fromisoformat(now.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError as exc:
        raise ValueError("now must be an ISO-8601 timestamp") from exc
    now = now_dt.isoformat(timespec="microseconds").replace("+00:00", "Z")
    row = conn.execute(
        """SELECT attempts FROM sync_outbox
           WHERE event_id=? AND status='IN_FLIGHT' AND lease_token=? AND lease_until>?""",
        (event_id, lease_token, now),
    ).fetchone()
    if not row:
        raise ValueError("active, unexpired lease not found")
    status = "QUARANTINED" if row["attempts"] >= max_attempts else "RETRY_WAIT"
    if available_at is None:
        available_at = compute_retry_available_at(
            attempt=row["attempts"], now=now,
            base_delay_seconds=base_delay_seconds,
            max_delay_seconds=max_delay_seconds,
            retry_after=retry_after, random_value=random_value)
    else:
        try:
            available_dt = datetime.fromisoformat(available_at.replace("Z", "+00:00")).astimezone(timezone.utc)
        except ValueError as exc:
            raise ValueError("available_at must be an ISO-8601 timestamp") from exc
        available_at = available_dt.isoformat(timespec="microseconds").replace("+00:00", "Z")
    with conn:
        cur = conn.execute(
            """UPDATE sync_outbox SET status=?,available_at=?,last_error=?,
               lease_token=NULL,lease_until=NULL
               WHERE event_id=? AND status='IN_FLIGHT' AND lease_token=? AND lease_until>?""",
            (status, available_at, error[:2000], event_id, lease_token, now),
        )
        if cur.rowcount != 1:
            raise ValueError("lease expired or changed before retry was scheduled")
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
                        or not receipt.get("committed_at")):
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


# Multi-target fan-out (SYNC-34). The immutable event remains in sync_outbox;
# each target owns an independent delivery state in sync_outbox_deliveries.
def register_event_targets(conn: sqlite3.Connection, *, event_id: str,
                           target_ids: list[str]) -> int:
    """Register immutable event fan-out inside the caller's transaction."""
    if not conn.in_transaction:
        raise RuntimeError("register_event_targets requires the caller's active transaction")
    if not isinstance(event_id, str) or not event_id.strip():
        raise ValueError("event_id is required")
    if not isinstance(target_ids, list) or not target_ids:
        raise ValueError("at least one target_id is required")
    targets = list(dict.fromkeys(target_ids))
    if any(not isinstance(t, str) or not t.strip() for t in targets):
        raise ValueError("target IDs must be non-empty strings")
    if not conn.execute("SELECT 1 FROM sync_outbox WHERE event_id=?", (event_id,)).fetchone():
        raise ValueError("outbox event not found")
    before = conn.total_changes
    for target in targets:
        conn.execute(
            """INSERT OR IGNORE INTO sync_outbox_deliveries
               (event_id,target_id,status) VALUES(?,?,'PENDING')""",
            (event_id, target),
        )
    return conn.total_changes - before


def claim_target_batch(conn: sqlite3.Connection, *, target_id: str,
                       limit: int = 20, lease_seconds: int = 60,
                       now: str | None = None) -> list[dict[str, Any]]:
    """Claim events for one target without changing any other target's state."""
    if not isinstance(target_id, str) or not target_id.strip() or limit < 1 or lease_seconds < 1:
        raise ValueError("target_id, positive limit and positive lease are required")
    if conn.in_transaction:
        raise RuntimeError("claim_target_batch requires a connection with no active transaction")
    now = now or utc_now()
    try:
        now_dt = datetime.fromisoformat(now.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError as exc:
        raise ValueError("now must be an ISO-8601 timestamp") from exc
    now = now_dt.isoformat(timespec="microseconds").replace("+00:00", "Z")
    lease_until = (now_dt + timedelta(seconds=lease_seconds)).isoformat(
        timespec="microseconds").replace("+00:00", "Z")
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            """UPDATE sync_outbox_deliveries
               SET status='RETRY_WAIT',lease_token=NULL,lease_until=NULL,
                   last_error='lease expired before acknowledgement'
               WHERE target_id=? AND status='IN_FLIGHT' AND lease_until<=?""",
            (target_id, now),
        )
        rows = conn.execute(
            """SELECT d.event_id,o.event_json,o.payload_sha256
               FROM sync_outbox_deliveries d
               JOIN sync_outbox o ON o.event_id=d.event_id
               WHERE d.target_id=? AND d.status IN ('PENDING','RETRY_WAIT')
                 AND d.available_at<=?
                 AND NOT EXISTS (
                   SELECT 1 FROM sync_outbox_deliveries prior_d
                   JOIN sync_outbox prior_o ON prior_o.event_id=prior_d.event_id
                   WHERE prior_d.target_id=d.target_id
                     AND prior_o.aggregate_type=o.aggregate_type
                     AND prior_o.aggregate_id=o.aggregate_id
                     AND prior_o.aggregate_version<o.aggregate_version
                     AND prior_d.status<>'ACKNOWLEDGED'
                 )
               ORDER BY o.created_at,o.event_id LIMIT ?""",
            (target_id, now, limit),
        ).fetchall()
        claimed = []
        for row in rows:
            token = uuid.uuid4().hex
            cur = conn.execute(
                """UPDATE sync_outbox_deliveries
                   SET status='IN_FLIGHT',lease_token=?,lease_until=?,attempts=attempts+1
                   WHERE event_id=? AND target_id=? AND status IN ('PENDING','RETRY_WAIT')
                     AND available_at<=?""",
                (token, lease_until, row["event_id"], target_id, now),
            )
            if cur.rowcount != 1:
                continue
            event = json.loads(row["event_json"])
            event["payload_sha256"] = row["payload_sha256"]
            event["lease_token"] = token
            event["target_id"] = target_id
            claimed.append(event)
        conn.commit()
        return claimed
    except Exception:
        conn.rollback()
        raise


def acknowledge_target(conn: sqlite3.Connection, *, receipt: dict[str, str],
                       now: str | None = None) -> None:
    """Acknowledge one target's exact active lease; never mutate sibling targets."""
    required = ("consumer_id", "event_id", "payload_sha256", "outcome",
                "committed_at", "lease_token")
    if not isinstance(receipt, dict) or any(not receipt.get(k) for k in required):
        raise ValueError("complete durable receipt and delivery lease token are required")
    if receipt["outcome"] != "APPLIED":
        raise ValueError("receiver receipt outcome is not APPLIED")
    target_id, event_id = receipt["consumer_id"], receipt["event_id"]
    now = now or utc_now()
    try:
        now_dt = datetime.fromisoformat(now.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError as exc:
        raise ValueError("now must be an ISO-8601 timestamp") from exc
    now = now_dt.isoformat(timespec="microseconds").replace("+00:00", "Z")
    canonical_receipt = {k: receipt[k] for k in required}
    receipt_json = canonical_json(canonical_receipt)
    receipt_digest = payload_hash(canonical_receipt)
    row = conn.execute(
        """SELECT d.status,d.lease_token,d.lease_until,d.receiver_receipt_json,
                  o.payload_sha256
           FROM sync_outbox_deliveries d JOIN sync_outbox o ON o.event_id=d.event_id
           WHERE d.event_id=? AND d.target_id=?""", (event_id, target_id)
    ).fetchone()
    if not row:
        raise ValueError("target delivery not found")
    if row["payload_sha256"] != receipt["payload_sha256"]:
        raise ValueError("receiver receipt payload does not match event")
    if row["status"] == "ACKNOWLEDGED":
        if row["receiver_receipt_json"] == receipt_json:
            return
        raise ValueError("acknowledged target delivery conflicts with supplied receipt")
    if row["status"] != "IN_FLIGHT" or row["lease_token"] != receipt["lease_token"]:
        raise ValueError("stale receipt: target lease is not active")
    if not row["lease_until"] or row["lease_until"] <= now:
        raise ValueError("expired target lease cannot be acknowledged")
    with conn:
        cur = conn.execute(
            """UPDATE sync_outbox_deliveries
               SET status='ACKNOWLEDGED',acknowledged_at=?,receiver_receipt_json=?,
                   receiver_receipt_sha256=?,lease_token=NULL,lease_until=NULL,last_error=''
               WHERE event_id=? AND target_id=? AND status='IN_FLIGHT'
                 AND lease_token=? AND lease_until>?""",
            (now, receipt_json, receipt_digest, event_id, target_id,
             receipt["lease_token"], now),
        )
        if cur.rowcount != 1:
            raise ValueError("target lease expired or changed before acknowledgement")


def defer_target_event(conn: sqlite3.Connection, *, event_id: str, target_id: str,
                       lease_token: str, error: str, max_attempts: int = 8,
                       available_at: str | None = None,
                       retry_after: str | int | float | None = None,
                       base_delay_seconds: float = 1.0,
                       max_delay_seconds: float = 300.0,
                       random_value: float | None = None,
                       now: str | None = None) -> str:
    """Schedule retry/quarantine for one target only."""
    if not isinstance(error, str) or not error:
        raise ValueError("error must be a non-empty string")
    if type(max_attempts) is not int or max_attempts < 1:
        raise ValueError("max_attempts must be a positive integer")
    now = now or utc_now()
    try:
        now_dt = datetime.fromisoformat(now.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError as exc:
        raise ValueError("now must be an ISO-8601 timestamp") from exc
    now = now_dt.isoformat(timespec="microseconds").replace("+00:00", "Z")
    row = conn.execute(
        """SELECT attempts FROM sync_outbox_deliveries
           WHERE event_id=? AND target_id=? AND status='IN_FLIGHT'
             AND lease_token=? AND lease_until>?""",
        (event_id, target_id, lease_token, now),
    ).fetchone()
    if not row:
        raise ValueError("active, unexpired target lease not found")
    status = "QUARANTINED" if row["attempts"] >= max_attempts else "RETRY_WAIT"
    if available_at is None:
        available_at = compute_retry_available_at(
            attempt=row["attempts"], now=now, base_delay_seconds=base_delay_seconds,
            max_delay_seconds=max_delay_seconds, retry_after=retry_after,
            random_value=random_value)
    else:
        try:
            dt = datetime.fromisoformat(available_at.replace("Z", "+00:00")).astimezone(timezone.utc)
        except ValueError as exc:
            raise ValueError("available_at must be an ISO-8601 timestamp") from exc
        available_at = dt.isoformat(timespec="microseconds").replace("+00:00", "Z")
    with conn:
        cur = conn.execute(
            """UPDATE sync_outbox_deliveries
               SET status=?,available_at=?,last_error=?,lease_token=NULL,lease_until=NULL
               WHERE event_id=? AND target_id=? AND status='IN_FLIGHT'
                 AND lease_token=? AND lease_until>?""",
            (status, available_at, error[:2000], event_id, target_id, lease_token, now),
        )
        if cur.rowcount != 1:
            raise ValueError("target lease expired or changed before retry was scheduled")
    return status


def verify_target_deliveries(conn: sqlite3.Connection) -> list[dict[str, str]]:
    """Audit target delivery rows independently from legacy single-target state."""
    errors: list[dict[str, str]] = []
    for row in conn.execute(
        """SELECT d.*,o.payload_sha256 AS event_hash
           FROM sync_outbox_deliveries d LEFT JOIN sync_outbox o ON o.event_id=d.event_id"""
    ):
        if row["event_hash"] is None:
            errors.append({"event_id": row["event_id"], "target_id": row["target_id"],
                           "reason": "delivery_event_missing"})
        if row["status"] == "IN_FLIGHT" and not all(
            row[k] for k in ("lease_token", "lease_until")
        ):
            errors.append({"event_id": row["event_id"], "target_id": row["target_id"],
                           "reason": "target_lease_incomplete"})
        if row["status"] != "IN_FLIGHT" and row["lease_token"]:
            errors.append({"event_id": row["event_id"], "target_id": row["target_id"],
                           "reason": "target_lease_present_outside_inflight"})
        if row["status"] == "ACKNOWLEDGED":
            if not row["receiver_receipt_json"] or not row["receiver_receipt_sha256"]:
                errors.append({"event_id": row["event_id"], "target_id": row["target_id"],
                               "reason": "target_ack_without_receipt"})
            else:
                try:
                    receipt = json.loads(row["receiver_receipt_json"])
                    if (payload_hash(receipt) != row["receiver_receipt_sha256"]
                        or receipt.get("event_id") != row["event_id"]
                        or receipt.get("consumer_id") != row["target_id"]
                        or receipt.get("payload_sha256") != row["event_hash"]
                        or receipt.get("outcome") != "APPLIED"):
                        errors.append({"event_id": row["event_id"], "target_id": row["target_id"],
                                       "reason": "target_receipt_mismatch"})
                except (TypeError, ValueError, json.JSONDecodeError):
                    errors.append({"event_id": row["event_id"], "target_id": row["target_id"],
                                   "reason": "target_receipt_invalid"})
    return errors


def dispatch_target_once(
    source_conn: sqlite3.Connection,
    receiver_conn: sqlite3.Connection,
    *,
    target_id: str,
    apply: Callable[[sqlite3.Connection, dict[str, Any]], None],
    limit: int = 20,
    lease_seconds: int = 60,
    max_attempts: int = 8,
    now: str | None = None,
    retry_random_value: float | None = None,
) -> list[dict[str, str]]:
    """Run one bounded local dispatch pass for one receiver.

    The injected receiver connection/callback are local testable transport
    boundaries, not a network transport. Sender claims, receiver effect+receipt,
    and sender ACK remain separate durable transactions. Lost ACKs are safe:
    the next delivery is deduplicated by receive_event and can return its
    existing APPLIED receipt using the current lease token.
    """
    if not callable(apply):
        raise ValueError("apply callback is required")
    if not isinstance(target_id, str) or not target_id.strip():
        raise ValueError("target_id is required")
    if type(limit) is not int or limit < 1 or type(max_attempts) is not int or max_attempts < 1:
        raise ValueError("limit and max_attempts must be positive integers")

    claimed = claim_target_batch(
        source_conn, target_id=target_id, limit=limit,
        lease_seconds=lease_seconds, now=now)
    outcomes: list[dict[str, str]] = []
    for item in claimed:
        event_id = item["event_id"]
        try:
            received = receive_event(
                receiver_conn, item, consumer_id=target_id, apply=apply)
            receiver_status = received["status"]
            if receiver_status in {"ACCEPTED", "DUPLICATE"}:
                receipt = get_receipt(
                    receiver_conn, consumer_id=target_id, event_id=event_id,
                    lease_token=item["lease_token"])
                acknowledge_target(source_conn, receipt=receipt, now=now)
                outcomes.append({
                    "event_id": event_id, "target_id": target_id,
                    "status": "ACKNOWLEDGED", "receiver_status": receiver_status,
                })
                continue

            retry_status = defer_target_event(
                source_conn, event_id=event_id, target_id=target_id,
                lease_token=item["lease_token"],
                error=f"receiver returned {receiver_status}",
                max_attempts=max_attempts, now=now,
                random_value=retry_random_value)
            outcomes.append({
                "event_id": event_id, "target_id": target_id,
                "status": retry_status, "receiver_status": receiver_status,
            })
        except Exception as exc:
            try:
                retry_status = defer_target_event(
                    source_conn, event_id=event_id, target_id=target_id,
                    lease_token=item["lease_token"],
                    error=f"{type(exc).__name__}: {exc}"[:2000],
                    max_attempts=max_attempts, now=now,
                    random_value=retry_random_value)
                outcomes.append({
                    "event_id": event_id, "target_id": target_id,
                    "status": retry_status, "receiver_status": "ERROR",
                })
            except Exception as defer_exc:
                outcomes.append({
                    "event_id": event_id, "target_id": target_id,
                    "status": "LEASE_LOST_OR_DEFER_FAILED",
                    "receiver_status": type(exc).__name__,
                    "error_type": type(defer_exc).__name__,
                })
    return outcomes
