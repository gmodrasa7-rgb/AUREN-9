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
import os
import secrets
import sqlite3
import ssl
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from .auren_sync import canonical_json, get_receipt, receive_event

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
    if not request_nonce or len(request_nonce) > 128:
        raise ValueError("nonce must contain 1..128 characters")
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


def _signed_response(*, secret: bytes, status: int, path: str, key_id: str,
                     timestamp: str, nonce: str, payload: dict[str, Any]) -> tuple[bytes, dict[str, str]]:
    body = canonical_json(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "X-AUREN-Key-Id": key_id,
        "X-AUREN-Timestamp": timestamp,
        "X-AUREN-Nonce": nonce,
        "X-AUREN-Signature": _signature(secret, f"RESPONSE:{status}", path, timestamp, nonce, body),
    }
    return body, headers


def receive_signed_event(conn: sqlite3.Connection, *, method: str, path: str,
                         headers: Any, body: bytes, keyring: dict[str, bytes],
                         consumer_id: str,
                         apply: Callable[[sqlite3.Connection, dict[str, Any]], None],
                         now: int | None = None) -> tuple[int, bytes, dict[str, str]]:
    """Authenticate, reject replay, apply event, and return a signed receipt/result."""
    if method.upper() != "POST":
        raise AuthenticationError("only POST is accepted")
    key_id = verify_request(
        conn, method=method, path=path, headers=headers, body=body,
        keyring=keyring, now=now,
    )
    timestamp = _header(headers, "X-AUREN-Timestamp")
    nonce = _header(headers, "X-AUREN-Nonce")
    secret = keyring[key_id]
    try:
        event = json.loads(body.decode("utf-8"))
        if not isinstance(event, dict):
            raise ValueError("event must be a JSON object")
        if event.get("target_id") != consumer_id:
            raise ValueError("event target_id does not match this receiver")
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
        secret=secret, status=status, path=path, key_id=key_id,
        timestamp=timestamp, nonce=nonce, payload=response,
    )
    return status, response_body, response_headers


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def send_event(url: str, event: dict[str, Any], *, key_id: str,
               secret: bytes, timeout: float = 15.0) -> dict[str, Any]:
    """POST one claimed event and verify the signed receiver response.

    The caller must pass the current lease-bearing event from claim_target_batch
    and must still call acknowledge_target() with the returned receipt.
    """
    if not isinstance(event, dict) or not event.get("lease_token") or not event.get("target_id"):
        raise ValueError("claimed event with lease_token and target_id is required")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    _, path = _url_parts(url, allow_loopback_http=True)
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
    expected = _signature(secret, f"RESPONSE:{status}", path, response_ts, response_nonce, raw)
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


def build_receiver_handler(*, database_path: str, consumer_id: str,
                           keyring: dict[str, bytes],
                           apply: Callable[[sqlite3.Connection, dict[str, Any]], None],
                           route: str = "/sync/events"):
    """Build a bounded authenticated POST handler with one SQLite connection per request."""
    if not database_path or database_path == ":memory:":
        raise ValueError("receiver requires a persistent SQLite database path")
    if not consumer_id or not route.startswith("/") or "?" in route or "#" in route:
        raise ValueError("consumer_id and a plain absolute route are required")
    if not keyring or any(not isinstance(k, str) or not k for k in keyring):
        raise ValueError("an explicit non-empty keyring is required")
    if any(not isinstance(v, bytes) or len(v) < 32 for v in keyring.values()):
        raise ValueError("every device secret must contain at least 32 bytes")

    class ReceiverHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _reply(self, status: int, body: bytes, headers: dict[str, str] | None = None):
            self.send_response(status)
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            if body:
                self.wfile.write(body)
            self.close_connection = True

        def do_GET(self):
            self._reply(405, b"", {"Allow": "POST"})

        def do_POST(self):
            if self.path != route:
                self._reply(404, b"")
                return
            if self.headers.get("Transfer-Encoding"):
                self._reply(400, b"")
                return
            if self.headers.get("Content-Encoding", "identity").lower() != "identity":
                self._reply(415, b"")
                return
            try:
                length = int(self.headers.get("Content-Length", ""))
            except (TypeError, ValueError):
                self._reply(411, b"")
                return
            if length < 0 or length > _MAX_BODY:
                self._reply(413, b"")
                return
            raw = self.rfile.read(length)
            if len(raw) != length:
                self._reply(400, b"")
                return
            if not os.path.isfile(database_path):
                self._reply(503, b"")
                return
            conn = sqlite3.connect(database_path, timeout=30.0)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute("PRAGMA busy_timeout=30000")
                status, payload, response_headers = receive_signed_event(
                    conn, method="POST", path=self.path, headers=self.headers,
                    body=raw, keyring=keyring, consumer_id=consumer_id, apply=apply,
                )
                self._reply(status, payload, response_headers)
            except AuthenticationError:
                self._reply(401, b"")
            except sqlite3.OperationalError:
                self._reply(503, b"")
            except Exception:
                self._reply(500, b"")
            finally:
                conn.close()

        def log_message(self, format, *args):
            return

    return ReceiverHandler


def create_https_server(*, host: str, port: int, database_path: str,
                        consumer_id: str, keyring: dict[str, bytes],
                        apply: Callable[[sqlite3.Connection, dict[str, Any]], None],
                        certfile: str, keyfile: str,
                        route: str = "/sync/events") -> ThreadingHTTPServer:
    """Create (but do not start) a TLS 1.2+ receiver server."""
    if not os.path.isfile(certfile) or not os.path.isfile(keyfile):
        raise ValueError("TLS certificate and private key files must exist")
    handler = build_receiver_handler(
        database_path=database_path, consumer_id=consumer_id,
        keyring=keyring, apply=apply, route=route,
    )
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile=certfile, keyfile=keyfile)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    return server
