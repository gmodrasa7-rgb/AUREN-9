-- AUREN-9 schema v6: append-only source lineage, snapshots and status observations.
-- Apply after schema v5. This migration never auto-promotes or changes source truth status.
CREATE TABLE IF NOT EXISTS source_relations (
 relation_id TEXT PRIMARY KEY,
 from_source_id TEXT NOT NULL REFERENCES sources(source_id),
 to_source_id TEXT NOT NULL REFERENCES sources(source_id),
 relation_type TEXT NOT NULL CHECK(relation_type IN ('DUPLICATE_OF','SAME_STUDY_REPORT','CITES','CITED_BY','CORRECTS','RETRACTS','RETRACTED_BY','VERSION_OF')),
 basis TEXT NOT NULL DEFAULT 'HUMAN_REVIEW',
 notes TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 CHECK(from_source_id <> to_source_id),
 UNIQUE(from_source_id,to_source_id,relation_type)
);
CREATE INDEX IF NOT EXISTS idx_source_relations_from ON source_relations(from_source_id);
CREATE INDEX IF NOT EXISTS idx_source_relations_to ON source_relations(to_source_id);

CREATE TABLE IF NOT EXISTS source_snapshots (
 snapshot_id TEXT PRIMARY KEY,
 source_id TEXT NOT NULL REFERENCES sources(source_id),
 snapshot_kind TEXT NOT NULL CHECK(snapshot_kind IN ('METADATA','ABSTRACT','LANDING_PAGE','FULL_TEXT_REFERENCE')),
 content_hash TEXT NOT NULL CHECK(length(content_hash)=64),
 content_length INTEGER NOT NULL DEFAULT 0 CHECK(content_length>=0),
 media_type TEXT NOT NULL DEFAULT '',
 etag TEXT NOT NULL DEFAULT '',
 last_modified TEXT NOT NULL DEFAULT '',
 captured_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 notes TEXT NOT NULL DEFAULT '',
 UNIQUE(source_id,snapshot_kind,content_hash)
);
CREATE INDEX IF NOT EXISTS idx_source_snapshots_source ON source_snapshots(source_id,captured_at);

CREATE TABLE IF NOT EXISTS source_status_checks (
 check_id TEXT PRIMARY KEY,
 source_id TEXT NOT NULL REFERENCES sources(source_id),
 provider TEXT NOT NULL,
 observed_status TEXT NOT NULL CHECK(observed_status IN ('ACTIVE','CORRECTED','RETRACTED','UNAVAILABLE','UNKNOWN')),
 provider_record_id TEXT NOT NULL DEFAULT '',
 checked_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 raw_metadata_hash TEXT NOT NULL DEFAULT '',
 details TEXT NOT NULL DEFAULT '',
 reviewer_decision TEXT NOT NULL DEFAULT 'PENDING' CHECK(reviewer_decision IN ('PENDING','ACCEPTED','REJECTED')),
 reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_source_status_checks_source ON source_status_checks(source_id,checked_at);

CREATE TRIGGER IF NOT EXISTS source_relations_no_update BEFORE UPDATE ON source_relations BEGIN SELECT RAISE(ABORT,'source_relations is append-only'); END;
CREATE TRIGGER IF NOT EXISTS source_relations_no_delete BEFORE DELETE ON source_relations BEGIN SELECT RAISE(ABORT,'source_relations is append-only'); END;
CREATE TRIGGER IF NOT EXISTS source_snapshots_no_update BEFORE UPDATE ON source_snapshots BEGIN SELECT RAISE(ABORT,'source_snapshots is append-only'); END;
CREATE TRIGGER IF NOT EXISTS source_snapshots_no_delete BEFORE DELETE ON source_snapshots BEGIN SELECT RAISE(ABORT,'source_snapshots is append-only'); END;
CREATE TRIGGER IF NOT EXISTS source_status_checks_observation_immutable
BEFORE UPDATE ON source_status_checks
WHEN OLD.check_id <> NEW.check_id
 OR OLD.source_id <> NEW.source_id
 OR OLD.provider <> NEW.provider
 OR OLD.observed_status <> NEW.observed_status
 OR OLD.provider_record_id <> NEW.provider_record_id
 OR OLD.checked_at <> NEW.checked_at
 OR OLD.raw_metadata_hash <> NEW.raw_metadata_hash
 OR OLD.details <> NEW.details
BEGIN SELECT RAISE(ABORT,'source status observations are immutable'); END;
CREATE TRIGGER IF NOT EXISTS source_status_checks_no_delete BEFORE DELETE ON source_status_checks BEGIN SELECT RAISE(ABORT,'source_status_checks cannot be deleted'); END;

INSERT OR IGNORE INTO schema_migrations(version,description)
VALUES(6,'Add append-only source lineage, content-hash snapshots and human-reviewed correction/retraction observations');
