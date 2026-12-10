import json
import sqlite3
import threading
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tools.auren_sync import make_event, register_event_targets, claim_target_batch
from tools.auren_sync_transport import (
    AuthenticationError, receive_signed_event, send_event, sign_request, _signed_response, build_receiver_handler,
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
                body=b'{"event":"changed"}', keyring=self.keyring,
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
            body=body, keyring=self.keyring, consumer_id="device-b",
            apply=self.apply, now=1000,
        )
        with self.assertRaisesRegex(AuthenticationError, "replayed"):
            receive_signed_event(
                self.receiver, method="POST", path="/sync/events", headers=headers,
                body=body, keyring=self.keyring, consumer_id="device-b",
                apply=self.apply, now=1000,
            )


    def test_wrong_receiver_target_is_rejected(self):
        event = make_event(event_id="evt-wrong-target", event_type="UPSERT", schema_version=1,
                           aggregate_type="item", aggregate_id="1", aggregate_version=1,
                           payload={"value": 1})
        event.update({"target_id": "another-device", "lease_token": "lease-1"})
        body = json.dumps(event, sort_keys=True, separators=(",", ":")).encode()
        headers = sign_request(method="POST", path="/sync/events", body=body,
                               key_id="device-a", secret=self.secret, timestamp=1000,
                               nonce="wrongtargetnonce1")
        status, payload, _ = receive_signed_event(
            self.receiver, method="POST", path="/sync/events", headers=headers,
            body=body, keyring=self.keyring, consumer_id="device-b",
            apply=self.apply, now=1000)
        self.assertEqual(status, 400)
        self.assertIn("target_id", json.loads(payload)["message"])
        self.assertEqual(len(self.applied), 0)

    def test_response_signature_covers_http_status(self):
        _, ok = _signed_response(secret=self.secret, status=200, path="/sync/events",
                                 key_id="device-a", timestamp="1000", nonce="nonce-123456789012",
                                 payload={"result": {"status": "ACCEPTED"}})
        _, conflict = _signed_response(secret=self.secret, status=409, path="/sync/events",
                                       key_id="device-a", timestamp="1000", nonce="nonce-123456789012",
                                       payload={"result": {"status": "ACCEPTED"}})
        self.assertNotEqual(ok["X-AUREN-Signature"], conflict["X-AUREN-Signature"])


    def test_built_receiver_handler_applies_event_from_persistent_database(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = temp_dir + "/receiver.sqlite"
            db = sqlite3.connect(db_path)
            db.row_factory = sqlite3.Row
            db.executescript(SCHEMA)
            db.close()

            source = sqlite3.connect(":memory:", check_same_thread=False)
            source.row_factory = sqlite3.Row
            source.executescript(SCHEMA)
            event = make_event(event_id="evt-handler", event_type="UPSERT", schema_version=1,
                               aggregate_type="item", aggregate_id="77", aggregate_version=1,
                               payload={"value": "persisted"})
            from tools.auren_sync import enqueue_event
            enqueue_event(source, event)
            register_event_targets(source, event_id="evt-handler", target_ids=["device-b"])
            source.commit()
            claimed = claim_target_batch(source, target_id="device-b",
                                         now="2099-11-17T00:00:00Z")[0]

            handler = build_receiver_handler(
                database_path=db_path, consumer_id="device-b",
                keyring=self.keyring, apply=self.apply)
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                response = send_event(
                    f"http://127.0.0.1:{server.server_port}/sync/events",
                    claimed, key_id="device-a", secret=self.secret)
                self.assertEqual(response["http_status"], 200)
                self.assertEqual(response["receipt"]["outcome"], "APPLIED")
                check = sqlite3.connect(db_path)
                try:
                    self.assertEqual(check.execute("SELECT COUNT(*) FROM sync_receipts").fetchone()[0], 1)
                    self.assertEqual(check.execute("SELECT COUNT(*) FROM applied").fetchone()[0], 1)
                finally:
                    check.close()
            finally:
                server.shutdown()
                thread.join(timeout=3)
                server.server_close()
                source.close()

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
                    body=body, keyring=keyring, consumer_id="device-b", apply=apply,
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
            first = send_event(url, claimed, key_id="device-a", secret=self.secret)
            self.assertEqual(first["http_status"], 200)
            self.assertEqual(first["receipt"]["outcome"], "APPLIED")
            self.assertEqual(first["receipt"]["lease_token"], claimed["lease_token"])
            # New delivery lease, same event ID: the durable receiver receipt is reused.
            from tools.auren_sync import defer_target_event
            defer_target_event(source, event_id="evt-http", target_id="device-b",
                               lease_token=claimed["lease_token"], error="simulate lost ACK",
                               max_attempts=8, now="2099-11-17T00:00:01Z", random_value=0.5)
            second_claim = claim_target_batch(source, target_id="device-b", now="2099-11-17T00:02:00Z")[0]
            second = send_event(url, second_claim, key_id="device-a", secret=self.secret)
            self.assertEqual(second["http_status"], 200)
            self.assertEqual(second["result"]["status"], "DUPLICATE")
            self.assertEqual(len(self.applied), 1)
        finally:
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()
            source.close()


if __name__ == "__main__":
    unittest.main()
