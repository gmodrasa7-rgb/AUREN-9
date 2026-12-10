#!/usr/bin/env python3
"""Authenticated HTTPS transport for AUREN transactional sync.

Delivery is at-least-once. HMAC authenticates the sender and response; a
persistent nonce ledger blocks request replay. Receiver effects and APPLIED
receipts remain atomic through auren_sync.receive_event().
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from .auren_sync import (
    acknowledge_target, canonical_json, claim_target_batch, defer_target_event,
    get_receipt, receive_event,
)

_HEADER_PREFIX = "X-AUREN-"
_MAX_BODY = 2 * 1024 * 1024


class AuthenticationError(ValueError):
    pass


class RemoteSyncError(RuntimeError):
    pass


def _header(headers: Any, name: str) -> str:
    value = headers.get(name) if hasattr(headers, "get") else None
    if not isinstance(value, str) or not value.strip():
        raise AuthenticationError(f"missing {name}")
    return value.strip()


def _signature(secret: bytes, method: str, path: str, timestamp: str,
               nonce: str, body: bytes) -> str:
    digest = hashlib.sha256(body).hexdigest()
    canonical = "\n".join((method.upper(), path, timestamp, nonce, digest)).encode("utf-8")
    return hmac.new(secret, canonical, hashlib.sha256).hexdigest()


def _url_parts(url: str, *, allow_loopback_http: bool = False) -> tuple[str, str]:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https":
        loopback = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        if not (allow_loopback_http and parsed.scheme == "http" and loopback):
            raise ValueError("sync endpoint must use HTTPS")
    if not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("invalid sync endpoint URL")
    path = urllib.parse.urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
    return parsed.netloc, path


def sign_request(*, method: str, path: str, body: bytes, key_id: str,
                 secret: bytes, timestamp: int | None = None,
                 nonce: str | None = None) -> dict[str, str]:
    if not key_id or not isinstance(secret, bytes) or len(secret) < 32:
        raise ValueError("key_id and at least 32 secret bytes are required")
    ts = str(int(time.time()) if timestamp is None else timestamp)
    request_nonce = nonce or secrets.token_urlsafe(24)
    if not 16 <= len(request_nonce) <= 128:
        raise ValueError("nonce must contain 16..128 characters")
    return {
        "Content-Type": "application/json",
        "X-AUREN-Key-Id": key_id,
        "X-AUREN-Timestamp": ts,
        "X-AUREN-Nonce": request_nonce,
        "X-AUREN-Signature": _signature(secret, method, path, ts, request_nonce, body),
    }


def ensure_transport_schema(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sync_transport_nonces (
            key_id TEXT NOT NULL,
            nonce TEXT NOT NULL,
            timestamp INTEGER NOT NULL,
            accepted_at INTEGER NOT NULL,
            PRIMARY KEY(key_id, nonce)
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_sync_transport_nonce_time
        ON sync_transport_nonces(accepted_at)
    """)
    conn.commit()


def verify_request(conn: sqlite3.Connection, *, method: str, path: str,
                   headers: Any, body: bytes, keyring: dict[str, bytes],
                   now: int | None = None, max_skew_seconds: int = 300) -> str:
    if len(body) > _MAX_BODY:
        raise AuthenticationError("request body exceeds size limit")
    key_id = _header(headers, "X-AUREN-Key-Id")
    timestamp = _header(headers, "X-AUREN-Timestamp")
    nonce = _header(headers, "X-AUREN-Nonce")
    supplied = _header(headers, "X-AUREN-Signature").lower()
    if not timestamp.isdigit() or not 16 <= len(nonce) <= 128:
        raise AuthenticationError("invalid timestamp or nonce")
    secret = keyring.get(key_id)
    if not isinstance(secret, bytes) or len(secret) < 32:
        raise AuthenticationError("unknown key or invalid key configuration")
    current = int(time.time()) if now is None else int(now)
    issued = int(timestamp)
    if abs(current - issued) > max_skew_seconds:
        raise AuthenticationError("request timestamp outside allowed clock skew")
    expected = _signature(secret, method, path, timestamp, nonce, body)
    if not hmac.compare_digest(supplied, expected):
        raise AuthenticationError("request signature mismatch")

    if conn.in_transaction:
        raise RuntimeError("request authentication requires a connection with no active transaction")
    ensure_transport_schema(conn)
    try:
        with conn:
            conn.execute(
                "INSERT INTO sync_transport_nonces(key_id,nonce,timestamp,accepted_at) VALUES(?,?,?,?)",
                (key_id, nonce, issued, current),
            )
            # Old timestamps outside the accepted skew window cannot replay.
            conn.execute(
                "DELETE FROM sync_transport_nonces WHERE accepted_at < ?",
                (current - (2 * max_skew_seconds),),
            )
    except sqlite3.IntegrityError as exc:
        raise AuthenticationError("replayed request nonce") from exc
    return key_id


def _signed_response(*, secret: bytes, path: str, key_id: str,
                     timestamp: str, nonce: str, payload: dict[str, Any]) -> tuple[bytes, dict[str, str]]:
    body = canonical_json(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "X-AUREN-Key-Id": key_id,
        "X-AUREN-Timestamp": timestamp,
        "X-AUREN-Nonce": nonce,
        "X-AUREN-Signature": _signature(secret, "RESPONSE", path, timestamp, nonce, body),
    }
    return body, headers


def receive_signed_event(conn: sqlite3.Connection, *, method: str, path: str,
                         headers: Any, body: bytes, keyring: dict[str, bytes],
                         authorized_targets: dict[str, set[str]],
                         consumer_id: str,
                         apply: Callable[[sqlite3.Connection, dict[str, Any]], None],
                         now: int | None = None) -> tuple[int, bytes, dict[str, str]]:
    """Authenticate, reject replay, apply event, and return a signed receipt/result."""
    key_id = verify_request(
        conn, method=method, path=path, headers=headers, body=body,
        keyring=keyring, now=now,
    )
    timestamp = _header(headers, "X-AUREN-Timestamp")
    nonce = _header(headers, "X-AUREN-Nonce")
    secret = keyring[key_id]
    allowed_targets = authorized_targets.get(key_id)
    if not isinstance(allowed_targets, (set, frozenset)) or consumer_id not in allowed_targets:
        raise AuthenticationError("sender key is not authorized for this receiver")
    try:
        event = json.loads(body.decode("utf-8"))
        if not isinstance(event, dict):
            raise ValueError("event must be a JSON object")
        if event.get("target_id") != consumer_id:
            raise ValueError("event target_id does not match authenticated receiver")
        if method.upper() != "POST" or urllib.parse.urlsplit(path).path != "/sync/events":
            raise ValueError("unsupported sync method or endpoint")
        result = receive_event(conn, event, consumer_id=consumer_id, apply=apply)
        response: dict[str, Any] = {"result": result}
        if result.get("status") in {"ACCEPTED", "DUPLICATE"}:
            token = event.get("lease_token")
            if not isinstance(token, str) or not token:
                raise ValueError("delivery lease_token is required")
            response["receipt"] = get_receipt(
                conn, consumer_id=consumer_id,
                event_id=result["event_id"], lease_token=token,
            )
        status = 200 if result.get("status") in {"ACCEPTED", "DUPLICATE"} else 409
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        response = {"error": type(exc).__name__, "message": str(exc)[:500]}
        status = 400
    response_body, response_headers = _signed_response(
        secret=secret, path=path, key_id=key_id,
        timestamp=timestamp, nonce=nonce, payload=response,
    )
    return status, response_body, response_headers


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def send_event(url: str, event: dict[str, Any], *, key_id: str,
               secret: bytes, timeout: float = 15.0,
               allow_loopback_http: bool = False) -> dict[str, Any]:
    """POST one claimed event and verify the signed receiver response.

    The caller must pass the current lease-bearing event from claim_target_batch
    and must still call acknowledge_target() with the returned receipt.
    """
    if not isinstance(event, dict) or not event.get("lease_token") or not event.get("target_id"):
        raise ValueError("claimed event with lease_token and target_id is required")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    _, path = _url_parts(url, allow_loopback_http=allow_loopback_http)
    body = canonical_json(event).encode("utf-8")
    headers = sign_request(method="POST", path=path, body=body,
                           key_id=key_id, secret=secret)
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        response = opener.open(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        response = exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RemoteSyncError(f"transport failed: {type(exc).__name__}") from exc
    with response:
        raw = response.read(_MAX_BODY + 1)
        status = response.status
        response_headers = response.headers
    if len(raw) > _MAX_BODY:
        raise RemoteSyncError("receiver response exceeds size limit")
    response_key = _header(response_headers, "X-AUREN-Key-Id")
    response_ts = _header(response_headers, "X-AUREN-Timestamp")
    response_nonce = _header(response_headers, "X-AUREN-Nonce")
    response_sig = _header(response_headers, "X-AUREN-Signature").lower()
    request_nonce = headers["X-AUREN-Nonce"]
    request_ts = headers["X-AUREN-Timestamp"]
    if (response_key != key_id or response_nonce != request_nonce
            or response_ts != request_ts):
        raise AuthenticationError("receiver response correlation mismatch")
    expected = _signature(secret, "RESPONSE", path, response_ts, response_nonce, raw)
    if not hmac.compare_digest(response_sig, expected):
        raise AuthenticationError("receiver response signature mismatch")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RemoteSyncError("receiver returned invalid JSON") from exc
    if not isinstance(payload, dict):
        raise RemoteSyncError("receiver response must be a JSON object")
    receipt = payload.get("receipt")
    if status == 200:
        if not isinstance(receipt, dict):
            raise RemoteSyncError("successful response omitted durable receipt")
        if (receipt.get("event_id") != event.get("event_id")
                or receipt.get("payload_sha256") != event.get("payload_sha256")
                or receipt.get("consumer_id") != event.get("target_id")
                or receipt.get("lease_token") != event.get("lease_token")
                or receipt.get("outcome") != "APPLIED"):
            raise AuthenticationError("receiver receipt does not match claimed event")
    return {"http_status": status, **payload}


def dispatch_remote_once(
    source_conn: sqlite3.Connection, *, target_id: str, url: str,
    key_id: str, secret: bytes, limit: int = 20, lease_seconds: int = 60,
    max_attempts: int = 8, timeout: float = 15.0,
    allow_loopback_http: bool = False, now: str | None = None,
) -> list[dict[str, str]]:
    """Deliver one bounded remote batch; ACK only authenticated matching receipts."""
    if not target_id or not url or not key_id:
        raise ValueError("target_id, URL and key_id are required")
    if type(limit) is not int or limit < 1 or type(lease_seconds) is not int or lease_seconds < 1:
        raise ValueError("limit and lease_seconds must be positive integers")
    if type(max_attempts) is not int or max_attempts < 1:
        raise ValueError("max_attempts must be a positive integer")
    if not isinstance(secret, bytes) or len(secret) < 32:
        raise ValueError("sync secret must contain at least 32 bytes")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    _url_parts(url, allow_loopback_http=allow_loopback_http)
    claimed = claim_target_batch(
        source_conn, target_id=target_id, limit=limit,
        lease_seconds=lease_seconds, now=now,
    )
    outcomes: list[dict[str, str]] = []
    for item in claimed:
        event_id = item["event_id"]
        try:
            result = send_event(url, item, key_id=key_id, secret=secret, timeout=timeout,
                                allow_loopback_http=allow_loopback_http)
            receiver_result = result.get("result", {})
            if (result.get("http_status") == 200
                    and receiver_result.get("status") in {"ACCEPTED", "DUPLICATE"}
                    and isinstance(result.get("receipt"), dict)):
                acknowledge_target(source_conn, receipt=result["receipt"], now=now)
                outcomes.append({"event_id": event_id, "target_id": target_id,
                                 "status": "ACKNOWLEDGED",
                                 "receiver_status": str(receiver_result["status"])})
                continue
            code = int(result.get("http_status", 0))
            budget = 1 if 400 <= code < 500 and code not in {408, 425, 429} else max_attempts
            state = defer_target_event(
                source_conn, event_id=event_id, target_id=target_id,
                lease_token=item["lease_token"],
                error=f"receiver HTTP {code}: {receiver_result.get('status', 'REJECTED')}",
                max_attempts=budget, now=now,
            )
            outcomes.append({"event_id": event_id, "target_id": target_id,
                             "status": state, "receiver_status": f"HTTP_{code}"})
        except AuthenticationError as exc:
            state = defer_target_event(
                source_conn, event_id=event_id, target_id=target_id,
                lease_token=item["lease_token"], error=f"authentication failure: {exc}",
                max_attempts=1, now=now,
            )
            outcomes.append({"event_id": event_id, "target_id": target_id,
                             "status": state, "receiver_status": "AUTHENTICATION_ERROR"})
        except Exception as exc:
            try:
                state = defer_target_event(
                    source_conn, event_id=event_id, target_id=target_id,
                    lease_token=item["lease_token"],
                    error=f"{type(exc).__name__}: {exc}"[:2000],
                    max_attempts=max_attempts, now=now,
                )
                outcomes.append({"event_id": event_id, "target_id": target_id,
                                 "status": state, "receiver_status": "TRANSPORT_ERROR"})
            except Exception as defer_exc:
                outcomes.append({"event_id": event_id, "target_id": target_id,
                                 "status": "LEASE_LOST_OR_DEFER_FAILED",
                                 "receiver_status": type(exc).__name__,
                                 "error_type": type(defer_exc).__name__})
    return outcomes
