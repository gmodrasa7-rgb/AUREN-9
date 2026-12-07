-- AUREN-9 schema v8 migration.
-- Use a new provider state table so existing v7 databases upgrade additively
-- without an ALTER TABLE operation that is not idempotent across SQLite versions.
CREATE TABLE IF NOT EXISTS provider_request_state_v2 (
 provider TEXT PRIMARY KEY,
 next_allowed_at REAL NOT NULL DEFAULT 0,
 lease_until REAL NOT NULL DEFAULT 0,
 lease_token TEXT NOT NULL DEFAULT '',
 updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
INSERT OR IGNORE INTO schema_migrations(version,description)
VALUES(8,'Add ownership-token provider leases and shared Retry-After backoff state');
