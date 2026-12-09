#!/usr/bin/env python3
"""Fail-closed, parameter-bound approval primitive for AUREN privileged actions."""
from __future__ import annotations
import hashlib, json, secrets, sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

ALLOWED_ACTIONS = {"research.read","evidence.append","kb.source.write","kb.claim.write","kb.evidence.write","kb.adjudication.propose","kb.adjudication.review","discovery.ingest","discovery.review","snapshot.import","sync.enqueue","sync.receive","repo.branch.write","repo.merge","db.migrate","connector.write","external.publish","data.export","filesystem.delete","process.execute"}
PRIVILEGED_ACTIONS = {"repo.merge","db.migrate","connector.write","external.publish","data.export","filesystem.delete","process.execute"}
MAX_APPROVAL_TTL_SECONDS = 600

def _canonical(value: Any) -> str:
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def _hash(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()
def _time(value: str) -> datetime:
    parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None: raise ValueError("timestamp must include timezone")
    return parsed.astimezone(timezone.utc)

def init_authorization_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS auren_action_approvals (
      token_sha256 TEXT PRIMARY KEY CHECK(length(token_sha256)=64),
      approved_by TEXT NOT NULL, actor_id TEXT NOT NULL, action TEXT NOT NULL,
      resource TEXT NOT NULL, parameters_sha256 TEXT NOT NULL CHECK(length(parameters_sha256)=64),
      issued_at TEXT NOT NULL, expires_at TEXT NOT NULL,
      status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','CONSUMED','REVOKED')),
      consumed_at TEXT
    );
    CREATE TABLE IF NOT EXISTS auren_approval_audit (
      audit_id INTEGER PRIMARY KEY, token_sha256 TEXT NOT NULL,
      event_type TEXT NOT NULL CHECK(event_type IN ('ISSUED','CONSUMED','REVOKED')),
      actor_id TEXT NOT NULL, action TEXT NOT NULL, resource TEXT NOT NULL, occurred_at TEXT NOT NULL
    );
    CREATE TRIGGER IF NOT EXISTS auren_approval_audit_no_update BEFORE UPDATE ON auren_approval_audit
      BEGIN SELECT RAISE(ABORT,'approval audit is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS auren_approval_audit_no_delete BEFORE DELETE ON auren_approval_audit
      BEGIN SELECT RAISE(ABORT,'approval audit is append-only'); END;
    """)

def issue_approval(conn: sqlite3.Connection, *, approved_by: str, actor_id: str,
                   action: str, resource: str, parameters: Any,
                   issued_at: str, expires_at: str) -> str:
    """Call only behind a trusted human-approval boundary."""
    if not all(isinstance(v,str) and v.strip() for v in (approved_by,actor_id,action,resource)):
        raise ValueError("approver, actor, action and resource are required")
    if action not in PRIVILEGED_ACTIONS: raise ValueError("approvals are only issued for privileged actions")
    start,end=_time(issued_at),_time(expires_at)
    if end<=start or end-start>timedelta(seconds=MAX_APPROVAL_TTL_SECONDS):
        raise ValueError("approval expiry must be future and no more than 10 minutes")
    if conn.in_transaction:
        raise RuntimeError("issue_approval requires a connection with no active transaction")
    token=secrets.token_urlsafe(32)
    digest=hashlib.sha256(token.encode("utf-8")).hexdigest()
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("""INSERT INTO auren_action_approvals
          (token_sha256,approved_by,actor_id,action,resource,parameters_sha256,issued_at,expires_at)
          VALUES(?,?,?,?,?,?,?,?)""",
          (digest,approved_by,actor_id,action,resource,_hash(parameters),
           start.isoformat().replace("+00:00","Z"),end.isoformat().replace("+00:00","Z")))
        conn.execute("""INSERT INTO auren_approval_audit
          (token_sha256,event_type,actor_id,action,resource,occurred_at)
          VALUES(?,'ISSUED',?,?,?,?)""",
          (digest,actor_id,action,resource,start.isoformat().replace("+00:00","Z")))
        conn.commit()
        return token
    except Exception:
        conn.rollback()
        raise

def authorize_action(conn: sqlite3.Connection, *, actor_id: str, action: str,
                     resource: str, parameters: Any, now: str,
                     approval_token: str|None=None) -> str:
    """Authorize at the final boundary; privileged approvals are atomically consumed once."""
    if action not in ALLOWED_ACTIONS: raise PermissionError("DENY: action is not in the capability allowlist")
    if not all(isinstance(v,str) and v.strip() for v in (actor_id,resource)):
        raise PermissionError("DENY: actor and resource are required")
    current=_time(now)
    if action not in PRIVILEGED_ACTIONS:
        if approval_token is not None: raise PermissionError("DENY: unexpected approval token")
        return "ALLOW"
    if not isinstance(approval_token,str) or not approval_token:
        raise PermissionError("DENY: explicit approval is required")
    digest=hashlib.sha256(approval_token.encode("utf-8")).hexdigest()
    conn.execute("BEGIN IMMEDIATE")
    try:
        row=conn.execute("""SELECT actor_id,action,resource,parameters_sha256,issued_at,expires_at,status
          FROM auren_action_approvals WHERE token_sha256=?""",(digest,)).fetchone()
        if row is None: raise PermissionError("DENY: approval token is unknown")
        a,act,res,param_hash,issued,expiry,status=row
        if (a!=actor_id or act!=action or res!=resource or param_hash!=_hash(parameters)):
            raise PermissionError("DENY: approval scope does not match actor/action/resource/parameters")
        if status!="ACTIVE": raise PermissionError("DENY: approval is already consumed or revoked")
        if current<_time(issued): raise PermissionError("DENY: approval is not yet valid")
        if current>=_time(expiry): raise PermissionError("DENY: approval has expired")
        changed=conn.execute("""UPDATE auren_action_approvals SET status='CONSUMED',consumed_at=?
          WHERE token_sha256=? AND status='ACTIVE'""",
          (current.isoformat().replace("+00:00","Z"),digest)).rowcount
        if changed!=1: raise PermissionError("DENY: approval was concurrently consumed")
        conn.execute("""INSERT INTO auren_approval_audit
          (token_sha256,event_type,actor_id,action,resource,occurred_at)
          VALUES(?,'CONSUMED',?,?,?,?)""",
          (digest,actor_id,action,resource,current.isoformat().replace("+00:00","Z")))
        conn.commit()
        return "ALLOW"
    except Exception:
        conn.rollback()
        raise


def execute_authorized_action(conn: sqlite3.Connection, *, actor_id: str,
                              action: str, resource: str, parameters: Any,
                              now: str, approval_token: str,
                              effect: Any) -> Any:
    """Consume approval and apply a local SQLite effect in one transaction.

    The callback must use this connection and must not commit or perform
    network/filesystem/process side effects. External effects require a
    transactional outbox and provider-side idempotency/reconciliation.
    """
    if action not in PRIVILEGED_ACTIONS:
        raise PermissionError("DENY: transactional execution is restricted to privileged actions")
    if not callable(effect):
        raise TypeError("effect must be callable")
    if not all(isinstance(v, str) and v.strip() for v in (actor_id, resource, approval_token)):
        raise PermissionError("DENY: actor, resource and approval are required")
    current = _time(now)
    digest = hashlib.sha256(approval_token.encode("utf-8")).hexdigest()
    if conn.in_transaction:
        raise RuntimeError("execute_authorized_action requires a connection with no active transaction")
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = conn.execute(
            """SELECT actor_id,action,resource,parameters_sha256,issued_at,expires_at,status
               FROM auren_action_approvals WHERE token_sha256=?""", (digest,)
        ).fetchone()
        if row is None:
            raise PermissionError("DENY: approval token is unknown")
        a, act, res, param_hash, issued, expiry, status = row
        if (a != actor_id or act != action or res != resource or
                param_hash != _hash(parameters)):
            raise PermissionError("DENY: approval scope does not match actor/action/resource/parameters")
        if status != "ACTIVE":
            raise PermissionError("DENY: approval is already consumed or revoked")
        if current < _time(issued):
            raise PermissionError("DENY: approval is not yet valid")
        if current >= _time(expiry):
            raise PermissionError("DENY: approval has expired")
        changed = conn.execute(
            """UPDATE auren_action_approvals SET status='CONSUMED',consumed_at=?
               WHERE token_sha256=? AND status='ACTIVE'""",
            (current.isoformat().replace("+00:00", "Z"), digest)
        ).rowcount
        if changed != 1:
            raise PermissionError("DENY: approval was concurrently consumed")
        conn.execute(
            """INSERT INTO auren_approval_audit
               (token_sha256,event_type,actor_id,action,resource,occurred_at)
               VALUES(?,'CONSUMED',?,?,?,?)""",
            (digest, actor_id, action, resource, current.isoformat().replace("+00:00", "Z"))
        )
        result = effect(conn)
        if conn.in_transaction is False:
            raise RuntimeError("effect callback ended the authorization transaction")
        conn.commit()
        return result
    except BaseException:
        if conn.in_transaction:
            conn.rollback()
        raise
