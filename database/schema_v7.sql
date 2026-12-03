-- AUREN-9 schema v7 migration.
-- Additive provider response cache and local cross-process request pacing.
-- Safe to re-run; does not alter existing source, claim, memory, or research-session rows.

CREATE TABLE IF NOT EXISTS provider_http_cache (
 cache_key TEXT PRIMARY KEY,
 provider TEXT NOT NULL,
 request_url TEXT NOT NULL,
 response_json TEXT NOT NULL,
 response_sha256 TEXT NOT NULL CHECK(length(response_sha256)=64),
 fetched_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 expires_at REAL NOT NULL,
 etag TEXT NOT NULL DEFAULT '',
 last_modified TEXT NOT NULL DEFAULT '',
 status_code INTEGER NOT NULL DEFAULT 200
);
CREATE INDEX IF NOT EXISTS idx_provider_http_cache_expiry ON provider_http_cache(provider,expires_at);

CREATE TABLE IF NOT EXISTS provider_request_state (
 provider TEXT PRIMARY KEY,
 next_allowed_at REAL NOT NULL DEFAULT 0,
 lease_until REAL NOT NULL DEFAULT 0,
 updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

INSERT OR IGNORE INTO schema_migrations(version,description)
VALUES(7,'Add persistent provider response cache and SQLite-coordinated request pacing');

CREATE TRIGGER IF NOT EXISTS source_status_review_once
BEFORE UPDATE ON source_status_checks
WHEN OLD.reviewer_decision <> 'PENDING'
 OR NEW.reviewer_decision NOT IN ('ACCEPTED','REJECTED')
 OR NEW.reviewer_decision = OLD.reviewer_decision
 OR NEW.reviewed_at IS NULL
BEGIN SELECT RAISE(ABORT,'source status review is one-time and terminal'); END;
