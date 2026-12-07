PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')), description TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sources (
 source_id TEXT PRIMARY KEY, canonical_url TEXT NOT NULL UNIQUE, doi TEXT, title TEXT NOT NULL, authors TEXT, publisher TEXT, published_at TEXT,
 accessed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')), source_type TEXT NOT NULL DEFAULT 'web', version_label TEXT, license TEXT, content_hash TEXT,
 status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','CORRECTED','RETRACTED','UNAVAILABLE','SUPERSEDED')),
 abstract_or_summary TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')), updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_sources_doi ON sources(doi) WHERE doi IS NOT NULL AND doi <> '';
CREATE INDEX IF NOT EXISTS idx_sources_published ON sources(published_at);
CREATE TABLE IF NOT EXISTS claims (
 claim_id TEXT PRIMARY KEY, claim_text TEXT NOT NULL, scope TEXT NOT NULL DEFAULT '',
 epistemic_status TEXT NOT NULL CHECK(epistemic_status IN ('OBSERVED','CONFIRMED','INFERRED','HYPOTHESIS','UNVERIFIED','REFUTED','SUPERSEDED')),
 confidence REAL CHECK(confidence IS NULL OR (confidence >= 0 AND confidence <= 1)), valid_from TEXT, valid_until TEXT,
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')), updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_claims_status ON claims(epistemic_status);
CREATE TABLE IF NOT EXISTS evidence (
 evidence_id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES claims(claim_id), source_id TEXT NOT NULL REFERENCES sources(source_id),
 direction TEXT NOT NULL CHECK(direction IN ('SUPPORTS','CONTRADICTS','QUALIFIES')), locator TEXT NOT NULL DEFAULT '', excerpt_or_summary TEXT NOT NULL,
 method TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 UNIQUE(claim_id,source_id,direction,locator)
);
CREATE INDEX IF NOT EXISTS idx_evidence_claim ON evidence(claim_id);
CREATE INDEX IF NOT EXISTS idx_evidence_source ON evidence(source_id);
CREATE TABLE IF NOT EXISTS memory_items (
 memory_id TEXT PRIMARY KEY, memory_type TEXT NOT NULL CHECK(memory_type IN ('SEMANTIC','EPISODIC','PROCEDURAL','NEGATIVE','TEMPORAL')),
 title TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','SUPERSEDED','REJECTED','EXPIRED')),
 scope TEXT NOT NULL DEFAULT '', confidence REAL CHECK(confidence IS NULL OR (confidence >= 0 AND confidence <= 1)), valid_from TEXT, valid_until TEXT,
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')), updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS decisions (
 decision_id TEXT PRIMARY KEY, subject TEXT NOT NULL, decision TEXT NOT NULL CHECK(decision IN ('KEEP','MODIFY','HOLD','KILL','UNSUPPORTED')),
 rationale TEXT NOT NULL, evidence_refs TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS tasks (
 task_id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('PLANNED','RUNNING','BLOCKED','COMPLETED','FAILED','CANCELLED')),
 checkpoint TEXT NOT NULL DEFAULT '', next_action TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS evaluations (
 evaluation_id TEXT PRIMARY KEY, test_name TEXT NOT NULL, system_version TEXT NOT NULL, metric TEXT NOT NULL, value REAL NOT NULL,
 sample_size INTEGER NOT NULL DEFAULT 0 CHECK(sample_size >= 0), conditions TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS change_events (
 event_id TEXT PRIMARY KEY, entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, action TEXT NOT NULL, before_json TEXT, after_json TEXT,
 reason TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TRIGGER IF NOT EXISTS change_events_no_update BEFORE UPDATE ON change_events BEGIN SELECT RAISE(ABORT,'change_events is append-only'); END;
CREATE TRIGGER IF NOT EXISTS change_events_no_delete BEFORE DELETE ON change_events BEGIN SELECT RAISE(ABORT,'change_events is append-only'); END;
CREATE TABLE IF NOT EXISTS ingestion_runs (
 run_id TEXT PRIMARY KEY, provider TEXT NOT NULL, query TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('RUNNING','SUCCEEDED','PARTIAL','FAILED')),
 requested_limit INTEGER NOT NULL, fetched_count INTEGER NOT NULL DEFAULT 0, inserted_count INTEGER NOT NULL DEFAULT 0, error TEXT NOT NULL DEFAULT '',
 started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')), finished_at TEXT
);
CREATE TABLE IF NOT EXISTS source_candidates (
 candidate_id TEXT PRIMARY KEY, provider TEXT NOT NULL, provider_id TEXT NOT NULL, doi TEXT, title TEXT NOT NULL, landing_url TEXT NOT NULL,
 published_at TEXT, authors TEXT NOT NULL DEFAULT '', abstract TEXT NOT NULL DEFAULT '', raw_json TEXT NOT NULL,
 review_status TEXT NOT NULL DEFAULT 'PENDING' CHECK(review_status IN ('PENDING','ACCEPTED','REJECTED','DUPLICATE')),
 discovered_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 UNIQUE(provider,provider_id)
);
CREATE INDEX IF NOT EXISTS idx_candidates_status ON source_candidates(review_status);
CREATE INDEX IF NOT EXISTS idx_candidates_doi ON source_candidates(doi);
CREATE VIRTUAL TABLE IF NOT EXISTS research_fts USING fts5(entity_type UNINDEXED,entity_id UNINDEXED,title,body,tokenize='unicode61');
CREATE TRIGGER IF NOT EXISTS claims_ai AFTER INSERT ON claims BEGIN INSERT INTO research_fts(entity_type,entity_id,title,body) VALUES('claim',new.claim_id,'',new.claim_text || ' ' || new.scope); END;
CREATE TRIGGER IF NOT EXISTS claims_ad AFTER DELETE ON claims BEGIN DELETE FROM research_fts WHERE entity_type='claim' AND entity_id=old.claim_id; END;
CREATE TRIGGER IF NOT EXISTS claims_au AFTER UPDATE ON claims BEGIN DELETE FROM research_fts WHERE entity_type='claim' AND entity_id=old.claim_id; INSERT INTO research_fts(entity_type,entity_id,title,body) VALUES('claim',new.claim_id,'',new.claim_text || ' ' || new.scope); END;
CREATE TRIGGER IF NOT EXISTS sources_ai AFTER INSERT ON sources BEGIN INSERT INTO research_fts(entity_type,entity_id,title,body) VALUES('source',new.source_id,new.title,coalesce(new.abstract_or_summary,'')); END;
CREATE TRIGGER IF NOT EXISTS sources_ad AFTER DELETE ON sources BEGIN DELETE FROM research_fts WHERE entity_type='source' AND entity_id=old.source_id; END;
CREATE TRIGGER IF NOT EXISTS sources_au AFTER UPDATE ON sources BEGIN DELETE FROM research_fts WHERE entity_type='source' AND entity_id=old.source_id; INSERT INTO research_fts(entity_type,entity_id,title,body) VALUES('source',new.source_id,new.title,coalesce(new.abstract_or_summary,'')); END;
CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memory_items BEGIN INSERT INTO research_fts(entity_type,entity_id,title,body) VALUES('memory',new.memory_id,new.title,new.body); END;
CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memory_items BEGIN DELETE FROM research_fts WHERE entity_type='memory' AND entity_id=old.memory_id; END;
CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE ON memory_items BEGIN DELETE FROM research_fts WHERE entity_type='memory' AND entity_id=old.memory_id; INSERT INTO research_fts(entity_type,entity_id,title,body) VALUES('memory',new.memory_id,new.title,new.body); END;
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(1,'Initial AUREN schema: provenance, claims, evidence, memory, task state, evaluation and FTS5');
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(2,'Add bounded source discovery candidates and ingestion run audit records');

CREATE TABLE IF NOT EXISTS adjudications (
 adjudication_id TEXT PRIMARY KEY,
 claim_id TEXT NOT NULL REFERENCES claims(claim_id),
 verdict TEXT NOT NULL CHECK(verdict IN ('SUPPORTS','CONTRADICTS','MIXED','INSUFFICIENT')),
 review_state TEXT NOT NULL DEFAULT 'PROPOSED' CHECK(review_state IN ('PROPOSED','ACCEPTED','REJECTED','SUPERSEDED')),
 support_count INTEGER NOT NULL DEFAULT 0 CHECK(support_count>=0),
 contradict_count INTEGER NOT NULL DEFAULT 0 CHECK(contradict_count>=0),
 qualifies_count INTEGER NOT NULL DEFAULT 0 CHECK(qualifies_count>=0),
 evidence_count INTEGER NOT NULL DEFAULT 0 CHECK(evidence_count>=0),
 rationale TEXT NOT NULL,
 limitations TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_adjudications_claim ON adjudications(claim_id,created_at);
CREATE INDEX IF NOT EXISTS idx_adjudications_state ON adjudications(review_state);
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(3,'Add auditable claim-evidence adjudication proposals; no automatic truth promotion');


-- Schema v4: auditable adaptive research sessions and query/result history.
CREATE TABLE IF NOT EXISTS research_sessions (
 session_id TEXT PRIMARY KEY,
 research_question TEXT NOT NULL,
 scope TEXT NOT NULL DEFAULT '',
 research_type TEXT NOT NULL DEFAULT 'GENERAL',
 status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','STOP_CANDIDATE','COMPLETED','ABANDONED')),
 stop_reason TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS research_queries (
 query_id TEXT PRIMARY KEY,
 session_id TEXT NOT NULL REFERENCES research_sessions(session_id),
 query_text TEXT NOT NULL,
 query_role TEXT NOT NULL DEFAULT 'DISCOVERY' CHECK(query_role IN ('DISCOVERY','SYNONYM','BACKWARD_CITATION','FORWARD_CITATION','COUNTER_EVIDENCE','ALTERNATIVE_HYPOTHESIS','VALIDATION')),
 provider TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'PLANNED' CHECK(status IN ('PLANNED','EXECUTED','PARTIAL','FAILED','SKIPPED')),
 result_count INTEGER NOT NULL DEFAULT 0,
 new_result_count INTEGER NOT NULL DEFAULT 0,
 error TEXT NOT NULL DEFAULT '',
 executed_at TEXT,
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_research_queries_session ON research_queries(session_id,created_at);
CREATE TABLE IF NOT EXISTS research_results (
 result_id TEXT PRIMARY KEY,
 session_id TEXT NOT NULL REFERENCES research_sessions(session_id),
 query_id TEXT REFERENCES research_queries(query_id),
 provider TEXT NOT NULL,
 provider_record_id TEXT NOT NULL DEFAULT '',
 canonical_url TEXT NOT NULL DEFAULT '',
 doi TEXT NOT NULL DEFAULT '',
 title TEXT NOT NULL,
 published_at TEXT NOT NULL DEFAULT '',
 record_fingerprint TEXT NOT NULL,
 study_key TEXT NOT NULL DEFAULT '',
 duplicate_of TEXT REFERENCES research_results(result_id),
 relevance_status TEXT NOT NULL DEFAULT 'UNREVIEWED' CHECK(relevance_status IN ('UNREVIEWED','RELEVANT','IRRELEVANT','UNCERTAIN')),
 evidence_role TEXT NOT NULL DEFAULT 'UNASSESSED' CHECK(evidence_role IN ('UNASSESSED','SUPPORTS','CONTRADICTS','QUALIFIES','BACKGROUND')),
 notes TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 UNIQUE(session_id,record_fingerprint)
);
CREATE INDEX IF NOT EXISTS idx_research_results_session ON research_results(session_id);
CREATE INDEX IF NOT EXISTS idx_research_results_study ON research_results(study_key);
CREATE TABLE IF NOT EXISTS research_citation_links (
 link_id TEXT PRIMARY KEY,
 session_id TEXT NOT NULL REFERENCES research_sessions(session_id),
 from_result_id TEXT NOT NULL REFERENCES research_results(result_id),
 to_result_id TEXT NOT NULL REFERENCES research_results(result_id),
 relation TEXT NOT NULL CHECK(relation IN ('CITES','CITED_BY','CO_CITED','BIBLIOGRAPHIC_COUPLING','SAME_STUDY_REPORT')),
 notes TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 UNIQUE(session_id,from_result_id,to_result_id,relation)
);
CREATE INDEX IF NOT EXISTS idx_citation_links_session ON research_citation_links(session_id);
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(4,'Add adaptive research sessions, auditable query history, deduplicated result records and citation graph links');

-- Schema v5: append-only resolutions for failed, partial, or skipped research queries.
CREATE TABLE IF NOT EXISTS research_query_resolutions (
 resolution_id TEXT PRIMARY KEY,
 query_id TEXT NOT NULL UNIQUE REFERENCES research_queries(query_id),
 resolution_type TEXT NOT NULL CHECK(resolution_type IN ('RETRIED','SUPERSEDED','NOT_APPLICABLE')),
 replacement_query_id TEXT REFERENCES research_queries(query_id),
 reason TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 CHECK(replacement_query_id IS NULL OR replacement_query_id <> query_id)
);
CREATE INDEX IF NOT EXISTS idx_query_resolutions_query ON research_query_resolutions(query_id,created_at);
CREATE TRIGGER IF NOT EXISTS query_resolutions_no_update BEFORE UPDATE ON research_query_resolutions BEGIN SELECT RAISE(ABORT,'research_query_resolutions is append-only'); END;
CREATE TRIGGER IF NOT EXISTS query_resolutions_no_delete BEFORE DELETE ON research_query_resolutions BEGIN SELECT RAISE(ABORT,'research_query_resolutions is append-only'); END;
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(5,'Add append-only query failure resolution ledger');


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


-- AUREN-9 schema v7: persistent provider response cache and cross-process request pacing.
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
