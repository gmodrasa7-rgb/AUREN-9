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


-- Schema migration v4: metadata-only mutation events for the evidence graph.
-- These AFTER triggers record committed row operations in the same SQLite transaction.
-- Payload values and actor identity are intentionally omitted; this is not tamper-proof.

CREATE TRIGGER IF NOT EXISTS audit_source_candidate_insert
AFTER INSERT ON source_candidates
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'source_candidate', NEW.candidate_id, 'INSERT',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

CREATE TRIGGER IF NOT EXISTS audit_source_candidate_update
AFTER UPDATE ON source_candidates
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'source_candidate', NEW.candidate_id, 'UPDATE',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

CREATE TRIGGER IF NOT EXISTS audit_source_candidate_delete
AFTER DELETE ON source_candidates
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'source_candidate', OLD.candidate_id, 'DELETE',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

CREATE TRIGGER IF NOT EXISTS audit_source_insert
AFTER INSERT ON sources
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'source', NEW.source_id, 'INSERT',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

CREATE TRIGGER IF NOT EXISTS audit_source_update
AFTER UPDATE ON sources
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'source', NEW.source_id, 'UPDATE',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

CREATE TRIGGER IF NOT EXISTS audit_source_delete
AFTER DELETE ON sources
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'source', OLD.source_id, 'DELETE',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

CREATE TRIGGER IF NOT EXISTS audit_claim_insert
AFTER INSERT ON claims
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'claim', NEW.claim_id, 'INSERT',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

CREATE TRIGGER IF NOT EXISTS audit_claim_update
AFTER UPDATE ON claims
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'claim', NEW.claim_id, 'UPDATE',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

CREATE TRIGGER IF NOT EXISTS audit_claim_delete
AFTER DELETE ON claims
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'claim', OLD.claim_id, 'DELETE',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

CREATE TRIGGER IF NOT EXISTS audit_evidence_insert
AFTER INSERT ON evidence
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'evidence', NEW.evidence_id, 'INSERT',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

CREATE TRIGGER IF NOT EXISTS audit_evidence_update
AFTER UPDATE ON evidence
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'evidence', NEW.evidence_id, 'UPDATE',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

CREATE TRIGGER IF NOT EXISTS audit_evidence_delete
AFTER DELETE ON evidence
BEGIN
  INSERT INTO change_events (event_id, entity_type, entity_id, action, reason)
  VALUES ('evt_' || lower(hex(randomblob(16))), 'evidence', OLD.evidence_id, 'DELETE',
          'SQLITE_TRIGGER_METADATA_ONLY; ACTOR_UNKNOWN; PAYLOAD_OMITTED');
END;

INSERT OR IGNORE INTO schema_migrations(version, description)
VALUES (4, 'Append metadata-only mutation events for source candidates, sources, claims and evidence');
