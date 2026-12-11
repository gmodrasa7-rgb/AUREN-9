import json
import socket
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tools.auren_sync import make_event, register_event_targets, claim_target_batch, enqueue_event
from tools.auren_sync_transport import (
    AuthenticationError, receive_signed_event, send_event, sign_request, dispatch_remote_once,
)


SCHEMA = """
CREATE TABLE sync_outbox(event_id TEXT PRIMARY KEY,event_type TEXT,schema_version INTEGER,
 aggregate_type TEXT,aggregate_id TEXT,aggregate_version INTEGER,event_json TEXT,
 payload_sha256 TEXT,status TEXT,attempts INTEGER DEFAULT 0,
 available_at TEXT DEFAULT '2000-01-01T00:00:00.000000Z',
 created_at TEXT DEFAULT '2000-01-01T00:00:00.000000Z',target_id TEXT,
 lease_token TEXT,lease_until TEXT,acknowledged_at TEXT,receiver_receipt_json TEXT,
 receiver_receipt_sha256 TEXT,last_error TEXT DEFAULT '',
 UNIQUE(aggregate_type,aggregate_id,aggregate_version));
CREATE TABLE sync_inbox(consumer_id TEXT,event_id TEXT,payload_sha256 TEXT,event_json TEXT,
 received_at TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(consumer_id,event_id));
CREATE TABLE sync_receipts(consumer_id TEXT,event_id TEXT,payload_sha256 TEXT,
 outcome TEXT,committed_at TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(consumer_id,event_id));
CREATE TABLE sync_aggregate_cursors(consumer_id TEXT,aggregate_type TEXT,aggregate_id TEXT,
 last_version INTEGER,last_event_id TEXT,updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(consumer_id,aggregate_type,aggregate_id));
CREATE TABLE sync_quarantine(quarantine_id INTEGER PRIMARY KEY,consumer_id TEXT,event_id TEXT,
 payload_sha256 TEXT,event_json TEXT,reason TEXT,quarantined_at TEXT DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(consumer_id,event_id,payload_sha256));
CREATE TABLE sync_outbox_deliveries(event_id TEXT,target_id TEXT,status TEXT DEFAULT 'PENDING',
 attempts INTEGER DEFAULT 0,available_at TEXT DEFAULT '2000-01-01T00:00:00.000000Z',
 lease_token TEXT,lease_until TEXT,acknowledged_at TEXT,receiver_receipt_json TEXT,
 receiver_receipt_sha256 TEXT,last_error TEXT DEFAULT '',PRIMARY KEY(event_id,target_id));
"""


class AuthenticatedTransportTests(unittest.TestCase):
    def setUp(self):
        self.secret = b"k" * 32
        self.keyring = {"device-a": self.secret}
        self.receiver = sqlite3.connect(":memory:", check_same_thread=False)
        self.receiver.row_factory = sqlite3.Row
        self.receiver.executescript(SCHEMA)
        self.applied = []

    def tearDown(self):
        self.receiver.close()

    def apply(self, conn, body):
        conn.execute("CREATE TABLE IF NOT EXISTS applied(event_id TEXT PRIMARY KEY)")
        conn.execute("INSERT INTO applied(event_id) VALUES(?)", (body["event_id"],))
        self.applied.append(body["event_id"])

    def test_request_signature_rejects_body_tampering(self):
        original = b'{"event":"safe"}'
        headers = sign_request(method="POST", path="/sync/events", body=original,
                               key_id="device-a", secret=self.secret, timestamp=1000,
                               nonce="abcdefghijklmnop")
        with self.assertRaisesRegex(AuthenticationError, "signature mismatch"):
            receive_signed_event(
                self.receiver, method="POST", path="/sync/events", headers=headers,
                body=b'{"event":"changed"}', keyring=self.keyring, authorized_targets={"device-a": {"device-b"}},
                consumer_id="device-b", apply=self.apply, now=1000,
            )

    def test_nonce_replay_is_rejected(self):
        event = make_event(event_id="evt-replay", event_type="UPSERT", schema_version=1,
                           aggregate_type="item", aggregate_id="1", aggregate_version=1,
                           payload={"value": 1})
        event.update({"target_id": "device-b", "lease_token": "lease-1"})
        body = json.dumps(event, sort_keys=True, separators=(",", ":")).encode()
        headers = sign_request(method="POST", path="/sync/events", body=body,
                               key_id="device-a", secret=self.secret, timestamp=1000,
                               nonce="abcdefghijklmnop")
        receive_signed_event(
            self.receiver, method="POST", path="/sync/events", headers=headers,
            body=body, keyring=self.keyring, authorized_targets={"device-a": {"device-b"}}, consumer_id="device-b",
            apply=self.apply, now=1000,
        )
        with self.assertRaisesRegex(AuthenticationError, "replayed"):
            receive_signed_event(
                self.receiver, method="POST", path="/sync/events", headers=headers,
                body=body, keyring=self.keyring, authorized_targets={"device-a": {"device-b"}}, consumer_id="device-b",
                apply=self.apply, now=1000,
            )

    def test_http_delivery_returns_signed_durable_receipt_and_deduplicates(self):
        source = sqlite3.connect(":memory:", check_same_thread=False)
        source.row_factory = sqlite3.Row
        source.executescript(SCHEMA)
        event = make_event(event_id="evt-http", event_type="UPSERT", schema_version=1,
                           aggregate_type="item", aggregate_id="42", aggregate_version=1,
                           payload={"value": "persist"})
        from tools.auren_sync import enqueue_event
        enqueue_event(source, event)
        register_event_targets(source, event_id="evt-http", target_ids=["device-b"])
        source.commit()
        claimed = claim_target_batch(source, target_id="device-b", now="2099-11-17T00:00:00Z")[0]

        keyring = self.keyring
        receiver_db = self.receiver
        apply = self.apply

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length)
                status, payload, response_headers = receive_signed_event(
                    receiver_db, method="POST", path=self.path, headers=self.headers,
                    body=body, keyring=keyring, authorized_targets={"device-a": {"device-b"}}, consumer_id="device-b", apply=apply,
                )
                self.send_response(status)
                for key, value in response_headers.items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/sync/events"
            first = send_event(url, claimed, key_id="device-a", secret=self.secret, allow_loopback_http=True)
            self.assertEqual(first["http_status"], 200)
            self.assertEqual(first["receipt"]["outcome"], "APPLIED")
            self.assertEqual(first["receipt"]["lease_token"], claimed["lease_token"])
            # New delivery lease, same event ID: the durable receiver receipt is reused.
            from tools.auren_sync import defer_target_event
            defer_target_event(source, event_id="evt-http", target_id="device-b",
                               lease_token=claimed["lease_token"], error="simulate lost ACK",
                               max_attempts=8, now="2099-11-17T00:00:01Z", random_value=0.5)
            second_claim = claim_target_batch(source, target_id="device-b", now="2099-11-17T00:02:00Z")[0]
            second = send_event(url, second_claim, key_id="device-a", secret=self.secret, allow_loopback_http=True)
            self.assertEqual(second["http_status"], 200)
            self.assertEqual(second["result"]["status"], "DUPLICATE")
            self.assertEqual(len(self.applied), 1)
        finally:
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()
            source.close()


    def test_receiver_rejects_event_routed_to_different_consumer(self):
        event = make_event(event_id="evt-wrong-target", event_type="UPSERT",
                           schema_version=1, aggregate_type="item",
                           aggregate_id="wrong-target", aggregate_version=1,
                           payload={"value": "must not apply"})
        event.update({"target_id": "device-c", "lease_token": "lease-wrong"})
        body = json.dumps(event, sort_keys=True, separators=(",", ":")).encode()
        headers = sign_request(method="POST", path="/sync/events", body=body,
                               key_id="device-a", secret=self.secret, timestamp=1000,
                               nonce="wrongtargetnonce1")
        status, payload, _ = receive_signed_event(
            self.receiver, method="POST", path="/sync/events", headers=headers,
            body=body, keyring=self.keyring, authorized_targets={"device-a": {"device-b"}}, consumer_id="device-b",
            apply=self.apply, now=1000,
        )
        self.assertEqual(status, 400)
        self.assertIn("target_id", json.loads(payload)["message"])
        self.assertEqual(self.applied, [])

    def test_bounded_remote_dispatch_acknowledges_only_signed_receipt(self):
        source = sqlite3.connect(":memory:", check_same_thread=False)
        source.row_factory = sqlite3.Row
        source.executescript(SCHEMA)
        event = make_event(event_id="evt-dispatch", event_type="UPSERT",
                           schema_version=1, aggregate_type="item",
                           aggregate_id="dispatch", aggregate_version=1,
                           payload={"value": "remote"})
        enqueue_event(source, event)
        register_event_targets(source, event_id="evt-dispatch", target_ids=["device-b"])
        source.commit()
        keyring, receiver_db, apply = self.keyring, self.receiver, self.apply

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                status, payload, response_headers = receive_signed_event(
                    receiver_db, method="POST", path=self.path, headers=self.headers,
                    body=body, keyring=keyring, authorized_targets={"device-a": {"device-b"}}, consumer_id="device-b", apply=apply,
                )
                self.send_response(status)
                for key, value in response_headers.items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            def log_message(self, *args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            outcomes = dispatch_remote_once(
                source, target_id="device-b",
                url=f"http://127.0.0.1:{server.server_port}/sync/events",
                key_id="device-a", secret=self.secret,
                now="2099-11-17T00:00:00Z", allow_loopback_http=True,
            )
            self.assertEqual(outcomes[0]["status"], "ACKNOWLEDGED")
            row = source.execute(
                "SELECT status,receiver_receipt_json FROM sync_outbox_deliveries WHERE event_id=? AND target_id=?",
                ("evt-dispatch", "device-b"),
            ).fetchone()
            self.assertEqual(row["status"], "ACKNOWLEDGED")
            self.assertTrue(row["receiver_receipt_json"])
            self.assertEqual(self.applied, ["evt-dispatch"])
        finally:
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()
            source.close()


    def test_sender_key_cannot_target_unauthorized_receiver(self):
        event = make_event(event_id="evt-unauthorized-target", event_type="UPSERT",
                           schema_version=1, aggregate_type="item",
                           aggregate_id="unauthorized", aggregate_version=1,
                           payload={"value": "must not apply"})
        event.update({"target_id": "device-b", "lease_token": "lease-unauthorized"})
        body = json.dumps(event, sort_keys=True, separators=(",", ":")).encode()
        headers = sign_request(method="POST", path="/sync/events", body=body,
                               key_id="device-a", secret=self.secret, timestamp=1000,
                               nonce="unauthorizedtarget1")
        with self.assertRaisesRegex(AuthenticationError, "not authorized"):
            receive_signed_event(
                self.receiver, method="POST", path="/sync/events", headers=headers,
                body=body, keyring=self.keyring,
                authorized_targets={"device-a": {"device-c"}},
                consumer_id="device-b", apply=self.apply, now=1000,
            )
        self.assertEqual(self.applied, [])


    def test_receiver_rejects_unrecognized_endpoint(self):
        event = make_event(event_id="evt-wrong-endpoint", event_type="UPSERT",
                           schema_version=1, aggregate_type="item",
                           aggregate_id="wrong-endpoint", aggregate_version=1,
                           payload={"value": "must not apply"})
        event.update({"target_id": "device-b", "lease_token": "lease-endpoint"})
        body = json.dumps(event, sort_keys=True, separators=(",", ":")).encode()
        headers = sign_request(method="POST", path="/sync/other", body=body,
                               key_id="device-a", secret=self.secret, timestamp=1000,
                               nonce="wrongendpointnonce1")
        status, payload, _ = receive_signed_event(
            self.receiver, method="POST", path="/sync/other", headers=headers,
            body=body, keyring=self.keyring,
            authorized_targets={"device-a": {"device-b"}},
            consumer_id="device-b", apply=self.apply, now=1000,
        )
        self.assertEqual(status, 400)
        self.assertIn("unsupported sync method or endpoint", json.loads(payload)["message"])
        self.assertEqual(self.applied, [])


    def test_receiver_rejects_non_post_method(self):
        event = make_event(event_id="evt-wrong-method", event_type="UPSERT",
                           schema_version=1, aggregate_type="item",
                           aggregate_id="wrong-method", aggregate_version=1,
                           payload={"value": "must not apply"})
        event.update({"target_id": "device-b", "lease_token": "lease-method"})
        body = json.dumps(event, sort_keys=True, separators=(",", ":")).encode()
        headers = sign_request(method="GET", path="/sync/events", body=body,
                               key_id="device-a", secret=self.secret, timestamp=1000,
                               nonce="wrongmethodnonce1")
        status, payload, _ = receive_signed_event(
            self.receiver, method="GET", path="/sync/events", headers=headers,
            body=body, keyring=self.keyring,
            authorized_targets={"device-a": {"device-b"}},
            consumer_id="device-b", apply=self.apply, now=1000,
        )
        self.assertEqual(status, 400)
        self.assertIn("unsupported sync method or endpoint", json.loads(payload)["message"])
        self.assertEqual(self.applied, [])


    def test_missing_sender_target_acl_fails_closed(self):
        event = make_event(event_id="evt-missing-acl", event_type="UPSERT",
                           schema_version=1, aggregate_type="item",
                           aggregate_id="missing-acl", aggregate_version=1,
                           payload={"value": "must not apply"})
        event.update({"target_id": "device-b", "lease_token": "lease-missing-acl"})
        body = json.dumps(event, sort_keys=True, separators=(",", ":")).encode()
        headers = sign_request(method="POST", path="/sync/events", body=body,
                               key_id="device-a", secret=self.secret, timestamp=1000,
                               nonce="missingtargetacl01")
        with self.assertRaisesRegex(AuthenticationError, "not authorized"):
            receive_signed_event(
                self.receiver, method="POST", path="/sync/events", headers=headers,
                body=body, keyring=self.keyring, authorized_targets={},
                consumer_id="device-b", apply=self.apply, now=1000,
            )
        self.assertEqual(self.applied, [])


    def test_two_persistent_databases_recover_after_receiver_commit_and_lost_ack(self):
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "sender.sqlite"
            receiver_path = Path(directory) / "receiver.sqlite"
            source = sqlite3.connect(source_path, check_same_thread=False)
            source.row_factory = sqlite3.Row
            source.executescript(SCHEMA)
            receiver = sqlite3.connect(receiver_path, check_same_thread=False)
            receiver.row_factory = sqlite3.Row
            receiver.executescript(SCHEMA)

            event = make_event(event_id="evt-persistent-recovery", event_type="UPSERT",
                               schema_version=1, aggregate_type="item",
                               aggregate_id="persistent-recovery", aggregate_version=1,
                               payload={"value": "persist across restart"})
            enqueue_event(source, event)
            register_event_targets(source, event_id=event["event_id"], target_ids=["device-b"])
            source.commit()

            drop_first = {"value": True}
            receiver_holder = {"conn": receiver}

            class Handler(BaseHTTPRequestHandler):
                def do_POST(self):
                    body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                    status, payload, response_headers = receive_signed_event(
                        receiver_holder["conn"], method="POST", path=self.path,
                        headers=self.headers, body=body, keyring=self_outer.keyring,
                        authorized_targets={"device-a": {"device-b"}},
                        consumer_id="device-b", apply=self_outer.apply,
                    )
                    if drop_first["value"]:
                        drop_first["value"] = False
                        self.close_connection = True
                        try:
                            self.connection.shutdown(socket.SHUT_RDWR)
                        except OSError:
                            pass
                        self.connection.close()
                        return
                    self.send_response(status)
                    for key, value in response_headers.items():
                        self.send_header(key, value)
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)

                def log_message(self, *args):
                    return

            self_outer = self

            def start_server():
                server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                return server, thread

            server, thread = start_server()
            url = f"http://127.0.0.1:{server.server_port}/sync/events"
            try:
                first = dispatch_remote_once(
                    source, target_id="device-b", url=url, key_id="device-a",
                    secret=self.secret, now="2099-11-17T00:00:00Z", allow_loopback_http=True,
                )
                self.assertEqual(first[0]["status"], "RETRY_WAIT")
                self.assertEqual(self.applied, [event["event_id"]])
            finally:
                server.shutdown()
                thread.join(timeout=3)
                server.server_close()
                source.close()
                receiver.close()

            source = sqlite3.connect(source_path, check_same_thread=False)
            source.row_factory = sqlite3.Row
            receiver = sqlite3.connect(receiver_path, check_same_thread=False)
            receiver.row_factory = sqlite3.Row
            receiver_holder["conn"] = receiver
            server, thread = start_server()
            url = f"http://127.0.0.1:{server.server_port}/sync/events"
            try:
                second = dispatch_remote_once(
                    source, target_id="device-b", url=url, key_id="device-a",
                    secret=self.secret, now="2099-11-17T00:10:00Z", allow_loopback_http=True,
                )
                self.assertEqual(second[0]["status"], "ACKNOWLEDGED")
                row = source.execute(
                    "SELECT status,receiver_receipt_json FROM sync_outbox_deliveries WHERE event_id=? AND target_id=?",
                    (event["event_id"], "device-b"),
                ).fetchone()
                self.assertEqual(row["status"], "ACKNOWLEDGED")
                self.assertTrue(row["receiver_receipt_json"])
                self.assertEqual(self.applied, [event["event_id"]])
                self.assertEqual(
                    receiver.execute("SELECT COUNT(*) FROM sync_receipts WHERE consumer_id=? AND event_id=?",
                                     ("device-b", event["event_id"])).fetchone()[0],
                    1,
                )
            finally:
                server.shutdown()
                thread.join(timeout=3)
                server.server_close()
                source.close()
                receiver.close()


    def test_sign_request_rejects_nonce_shorter_than_receiver_minimum(self):
        with self.assertRaisesRegex(ValueError, "16..128"):
            sign_request(method="POST", path="/sync/events", body=b"{}",
                         key_id="device-a", secret=self.secret,
                         timestamp=1000, nonce="short")

    def test_send_event_requires_https_by_default(self):
        event = {"event_id": "evt-insecure", "target_id": "device-b", "lease_token": "lease"}
        with self.assertRaisesRegex(ValueError, "sync endpoint must use HTTPS"):
            send_event("http://127.0.0.1:1/sync/events", event,
                       key_id="device-a", secret=self.secret)

    def test_dispatch_rejects_http_before_claiming_delivery(self):
        source = sqlite3.connect(":memory:", check_same_thread=False)
        source.row_factory = sqlite3.Row
        source.executescript(SCHEMA)
        event = make_event(event_id="evt-no-claim", event_type="UPSERT",
                           schema_version=1, aggregate_type="item",
                           aggregate_id="no-claim", aggregate_version=1,
                           payload={"value": "must remain pending"})
        enqueue_event(source, event)
        register_event_targets(source, event_id="evt-no-claim", target_ids=["device-b"])
        source.commit()
        try:
            with self.assertRaisesRegex(ValueError, "sync endpoint must use HTTPS"):
                dispatch_remote_once(
                    source, target_id="device-b",
                    url="http://127.0.0.1:1/sync/events",
                    key_id="device-a", secret=self.secret,
                )
            row = source.execute(
                "SELECT status, attempts, lease_token FROM sync_outbox_deliveries "
                "WHERE event_id=? AND target_id=?",
                ("evt-no-claim", "device-b"),
            ).fetchone()
            self.assertEqual(row["status"], "PENDING")
            self.assertEqual(row["attempts"], 0)
            self.assertIsNone(row["lease_token"])
        finally:
            source.close()



if __name__ == "__main__":
    unittest.main()
