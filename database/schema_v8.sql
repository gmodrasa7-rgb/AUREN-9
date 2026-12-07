-- AUREN-9 schema v8 migration.
-- Additive: preserves the v7 provider_request_state table for compatibility.
CREATE TABLE IF NOT EXISTS provider_request_leases (
 provider TEXT PRIMARY KEY,
 next_allowed_at REAL NOT NULL DEFAULT 0,
 lease_until REAL NOT NULL DEFAULT 0,
 lease_token TEXT NOT NULL DEFAULT '',
 updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
INSERT OR IGNORE INTO schema_migrations(version,description)
VALUES(8,'Add fenced provider request leases and shared cross-process retry backoff');
