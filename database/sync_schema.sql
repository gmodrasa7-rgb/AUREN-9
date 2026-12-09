-- Isolated sync extension. Not yet integrated into the core schema migration chain.
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS sync_schema_migrations (
 version INTEGER PRIMARY KEY,
 applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 description TEXT NOT NULL
);

-- Sync schema v4: local transactional outbox, receiver inbox, durable receipts and quarantine.
-- Delivery remains at-least-once; network transport and cross-repository rollout are separate.
CREATE TABLE IF NOT EXISTS sync_outbox (
 event_id TEXT PRIMARY KEY,
 event_type TEXT NOT NULL,
 schema_version INTEGER NOT NULL CHECK(schema_version>=1),
 aggregate_type TEXT NOT NULL,
 aggregate_id TEXT NOT NULL,
 aggregate_version INTEGER NOT NULL CHECK(aggregate_version>=1),
 event_json TEXT NOT NULL,
 payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64),
 status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','IN_FLIGHT','RETRY_WAIT','ACKNOWLEDGED','QUARANTINED')),
 attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts>=0),
 available_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 target_id TEXT,
 lease_token TEXT,
 lease_until TEXT,
 acknowledged_at TEXT,
 receiver_receipt_json TEXT,
 receiver_receipt_sha256 TEXT CHECK(receiver_receipt_sha256 IS NULL OR length(receiver_receipt_sha256)=64),
 last_error TEXT NOT NULL DEFAULT '',
 UNIQUE(aggregate_type,aggregate_id,aggregate_version)
);
CREATE INDEX IF NOT EXISTS idx_sync_outbox_ready ON sync_outbox(status,available_at,created_at);
CREATE INDEX IF NOT EXISTS idx_sync_outbox_lease ON sync_outbox(status,lease_until);
CREATE TRIGGER IF NOT EXISTS sync_outbox_event_immutable
 BEFORE UPDATE ON sync_outbox
 WHEN NEW.event_id IS NOT OLD.event_id
   OR NEW.event_type IS NOT OLD.event_type
   OR NEW.schema_version IS NOT OLD.schema_version
   OR NEW.aggregate_type IS NOT OLD.aggregate_type
   OR NEW.aggregate_id IS NOT OLD.aggregate_id
   OR NEW.aggregate_version IS NOT OLD.aggregate_version
   OR NEW.event_json IS NOT OLD.event_json
   OR NEW.payload_sha256 IS NOT OLD.payload_sha256
 BEGIN SELECT RAISE(ABORT,'outbox event content is immutable'); END;
CREATE TRIGGER IF NOT EXISTS sync_outbox_no_delete
 BEFORE DELETE ON sync_outbox BEGIN SELECT RAISE(ABORT,'sync_outbox is append-only'); END;

CREATE TABLE IF NOT EXISTS sync_inbox (
 consumer_id TEXT NOT NULL,
 event_id TEXT NOT NULL,
 payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64),
 event_json TEXT NOT NULL,
 received_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(consumer_id,event_id)
);
CREATE TABLE IF NOT EXISTS sync_receipts (
 consumer_id TEXT NOT NULL,
 event_id TEXT NOT NULL,
 payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64),
 outcome TEXT NOT NULL CHECK(outcome='APPLIED'),
 committed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(consumer_id,event_id)
);
CREATE TABLE IF NOT EXISTS sync_aggregate_versions (
 aggregate_type TEXT NOT NULL,
 aggregate_id TEXT NOT NULL,
 last_version INTEGER NOT NULL CHECK(last_version>=1),
 PRIMARY KEY(aggregate_type,aggregate_id)
);

CREATE TABLE IF NOT EXISTS sync_aggregate_cursors (
 consumer_id TEXT NOT NULL,
 aggregate_type TEXT NOT NULL,
 aggregate_id TEXT NOT NULL,
 last_version INTEGER NOT NULL CHECK(last_version>=1),
 last_event_id TEXT NOT NULL,
 updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(consumer_id,aggregate_type,aggregate_id)
);
CREATE INDEX IF NOT EXISTS idx_sync_aggregate_cursor_event
 ON sync_aggregate_cursors(consumer_id,last_event_id);

CREATE TABLE IF NOT EXISTS sync_quarantine (
 quarantine_id INTEGER PRIMARY KEY,
 consumer_id TEXT NOT NULL,
 event_id TEXT NOT NULL,
 payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64),
 event_json TEXT NOT NULL,
 reason TEXT NOT NULL,
 quarantined_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 UNIQUE(consumer_id,event_id,payload_sha256)
);
CREATE TRIGGER IF NOT EXISTS sync_inbox_no_update BEFORE UPDATE ON sync_inbox BEGIN SELECT RAISE(ABORT,'sync_inbox is append-only'); END;
CREATE TRIGGER IF NOT EXISTS sync_inbox_no_delete BEFORE DELETE ON sync_inbox BEGIN SELECT RAISE(ABORT,'sync_inbox is append-only'); END;
CREATE TRIGGER IF NOT EXISTS sync_receipts_no_update BEFORE UPDATE ON sync_receipts BEGIN SELECT RAISE(ABORT,'sync_receipts is append-only'); END;
CREATE TRIGGER IF NOT EXISTS sync_receipts_no_delete BEFORE DELETE ON sync_receipts BEGIN SELECT RAISE(ABORT,'sync_receipts is append-only'); END;
CREATE TRIGGER IF NOT EXISTS sync_quarantine_no_update BEFORE UPDATE ON sync_quarantine BEGIN SELECT RAISE(ABORT,'sync_quarantine is append-only'); END;
CREATE TRIGGER IF NOT EXISTS sync_quarantine_no_delete BEFORE DELETE ON sync_quarantine BEGIN SELECT RAISE(ABORT,'sync_quarantine is append-only'); END;
INSERT OR IGNORE INTO sync_schema_migrations(version,description) VALUES(1,'Isolated sync outbox, inbox, receipts, leases and quarantine');
INSERT OR IGNORE INTO sync_schema_migrations(version,description) VALUES(2,'Receiver aggregate cursors and contiguous version enforcement');
INSERT OR IGNORE INTO sync_schema_migrations(version,description) VALUES(3,'Transactional aggregate version counters for domain outbox integration');

-- SYNC-34: independent fan-out state per destination; legacy sync_outbox
-- delivery columns remain for backward compatibility during migration.
CREATE TABLE IF NOT EXISTS sync_outbox_deliveries (
 event_id TEXT NOT NULL,
 target_id TEXT NOT NULL CHECK(length(trim(target_id))>0),
 status TEXT NOT NULL DEFAULT 'PENDING'
   CHECK(status IN ('PENDING','IN_FLIGHT','RETRY_WAIT','ACKNOWLEDGED','QUARANTINED')),
 attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts>=0),
 available_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 lease_token TEXT,
 lease_until TEXT,
 acknowledged_at TEXT,
 receiver_receipt_json TEXT,
 receiver_receipt_sha256 TEXT CHECK(receiver_receipt_sha256 IS NULL OR length(receiver_receipt_sha256)=64),
 last_error TEXT NOT NULL DEFAULT '',
 PRIMARY KEY(event_id,target_id),
 FOREIGN KEY(event_id) REFERENCES sync_outbox(event_id)
);
CREATE INDEX IF NOT EXISTS idx_sync_delivery_ready
 ON sync_outbox_deliveries(target_id,status,available_at,event_id);
CREATE INDEX IF NOT EXISTS idx_sync_delivery_lease
 ON sync_outbox_deliveries(target_id,status,lease_until);
INSERT OR IGNORE INTO sync_schema_migrations(version,description)
 VALUES(4,'Per-target outbox delivery ledger with independent leases, retries and receipts');
