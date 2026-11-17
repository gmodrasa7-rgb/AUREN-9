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


-- Schema v6: durable lineage from discovered session records through review
-- candidates to explicitly accepted canonical sources.
CREATE TABLE IF NOT EXISTS research_result_candidate_links (
 result_id TEXT NOT NULL REFERENCES research_results(result_id),
 candidate_id TEXT NOT NULL REFERENCES source_candidates(candidate_id),
 link_method TEXT NOT NULL DEFAULT 'PROVIDER_RECORD_ID' CHECK(link_method IN ('PROVIDER_RECORD_ID')),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(result_id,candidate_id)
);
CREATE INDEX IF NOT EXISTS idx_result_candidate_links_candidate ON research_result_candidate_links(candidate_id);
CREATE TABLE IF NOT EXISTS source_candidate_source_links (
 candidate_id TEXT PRIMARY KEY REFERENCES source_candidates(candidate_id),
 source_id TEXT NOT NULL REFERENCES sources(source_id),
 resolution_type TEXT NOT NULL CHECK(resolution_type IN ('CREATED','EXISTING_DOI')),
 linked_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_candidate_source_links_source ON source_candidate_source_links(source_id);
CREATE TRIGGER IF NOT EXISTS result_candidate_links_no_update BEFORE UPDATE ON research_result_candidate_links BEGIN SELECT RAISE(ABORT,'research_result_candidate_links is append-only'); END;
CREATE TRIGGER IF NOT EXISTS result_candidate_links_no_delete BEFORE DELETE ON research_result_candidate_links BEGIN SELECT RAISE(ABORT,'research_result_candidate_links is append-only'); END;
CREATE TRIGGER IF NOT EXISTS candidate_source_links_no_update BEFORE UPDATE ON source_candidate_source_links BEGIN SELECT RAISE(ABORT,'source_candidate_source_links is append-only'); END;
CREATE TRIGGER IF NOT EXISTS candidate_source_links_no_delete BEFORE DELETE ON source_candidate_source_links BEGIN SELECT RAISE(ABORT,'source_candidate_source_links is append-only'); END;
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(6,'Add append-only lineage from session results to discovery candidates and canonical sources');

-- Schema v7: freeze the exact evidence set and source state used by each adjudication.
CREATE TABLE IF NOT EXISTS adjudication_evidence_links (
 adjudication_id TEXT NOT NULL REFERENCES adjudications(adjudication_id),
 evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
 direction_at_adjudication TEXT NOT NULL CHECK(direction_at_adjudication IN ('SUPPORTS','CONTRADICTS','QUALIFIES')),
 source_status_at_adjudication TEXT NOT NULL CHECK(source_status_at_adjudication IN ('ACTIVE','CORRECTED','RETRACTED','UNAVAILABLE','SUPERSEDED')),
 included_in_tally INTEGER NOT NULL CHECK(included_in_tally IN (0,1)),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(adjudication_id,evidence_id)
);
CREATE INDEX IF NOT EXISTS idx_adjudication_evidence_evidence ON adjudication_evidence_links(evidence_id);
CREATE TRIGGER IF NOT EXISTS evidence_no_update BEFORE UPDATE ON evidence BEGIN SELECT RAISE(ABORT,'evidence is append-only; add a corrected evidence record'); END;
CREATE TRIGGER IF NOT EXISTS evidence_no_delete BEFORE DELETE ON evidence BEGIN SELECT RAISE(ABORT,'evidence is append-only'); END;
CREATE TRIGGER IF NOT EXISTS adjudication_evidence_links_no_update BEFORE UPDATE ON adjudication_evidence_links BEGIN SELECT RAISE(ABORT,'adjudication_evidence_links is append-only'); END;
CREATE TRIGGER IF NOT EXISTS adjudication_evidence_links_no_delete BEFORE DELETE ON adjudication_evidence_links BEGIN SELECT RAISE(ABORT,'adjudication_evidence_links is append-only'); END;
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(7,'Freeze exact evidence membership, direction and source status for each adjudication');


-- Schema v8: preserve the exact claim definition consumed by each adjudication.
-- Legacy adjudications are intentionally not backfilled: historical claim state
-- cannot be reconstructed reliably from the mutable current claim row.
CREATE TABLE IF NOT EXISTS adjudication_claim_snapshots (
 adjudication_id TEXT PRIMARY KEY REFERENCES adjudications(adjudication_id),
 claim_id TEXT NOT NULL REFERENCES claims(claim_id),
 claim_text_at_adjudication TEXT NOT NULL,
 scope_at_adjudication TEXT NOT NULL,
 epistemic_status_at_adjudication TEXT NOT NULL CHECK(epistemic_status_at_adjudication IN ('OBSERVED','CONFIRMED','INFERRED','HYPOTHESIS','UNVERIFIED','REFUTED','SUPERSEDED')),
 confidence_at_adjudication REAL CHECK(confidence_at_adjudication IS NULL OR (confidence_at_adjudication >= 0 AND confidence_at_adjudication <= 1)),
 valid_from_at_adjudication TEXT,
 valid_until_at_adjudication TEXT,
 claim_fingerprint TEXT NOT NULL,
 captured_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_adjudication_claim_snapshots_claim ON adjudication_claim_snapshots(claim_id,captured_at);
CREATE TRIGGER IF NOT EXISTS adjudication_claim_snapshots_no_update BEFORE UPDATE ON adjudication_claim_snapshots BEGIN SELECT RAISE(ABORT,'adjudication_claim_snapshots is append-only'); END;
CREATE TRIGGER IF NOT EXISTS adjudication_claim_snapshots_no_delete BEFORE DELETE ON adjudication_claim_snapshots BEGIN SELECT RAISE(ABORT,'adjudication_claim_snapshots is append-only'); END;
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(8,'Freeze claim text, scope, epistemic status, confidence and validity interval for each new adjudication');

-- Schema v9: seal the complete adjudication input/output manifest.
-- A seal is inserted only after all claim/evidence/source snapshots are present.
CREATE TABLE IF NOT EXISTS adjudication_source_snapshots (
 adjudication_id TEXT NOT NULL REFERENCES adjudications(adjudication_id),
 evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
 source_id TEXT NOT NULL REFERENCES sources(source_id),
 canonical_url TEXT NOT NULL,
 doi TEXT,
 title TEXT NOT NULL,
 publisher TEXT,
 published_at TEXT,
 accessed_at TEXT NOT NULL,
 source_type TEXT NOT NULL,
 version_label TEXT,
 license TEXT,
 content_hash TEXT,
 source_status_at_adjudication TEXT NOT NULL CHECK(source_status_at_adjudication IN ('ACTIVE','CORRECTED','RETRACTED','UNAVAILABLE','SUPERSEDED')),
 PRIMARY KEY(adjudication_id,evidence_id)
);
CREATE INDEX IF NOT EXISTS idx_adjudication_source_snapshots_source ON adjudication_source_snapshots(source_id);
CREATE TABLE IF NOT EXISTS adjudication_seals (
 adjudication_id TEXT PRIMARY KEY REFERENCES adjudications(adjudication_id),
 manifest_version INTEGER NOT NULL CHECK(manifest_version=1),
 manifest_json TEXT NOT NULL,
 manifest_sha256 TEXT NOT NULL,
 sealed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TRIGGER IF NOT EXISTS adjudication_source_snapshots_require_link
 BEFORE INSERT ON adjudication_source_snapshots
 WHEN NOT EXISTS (
  SELECT 1 FROM adjudication_evidence_links l
  JOIN evidence e ON e.evidence_id=l.evidence_id
  WHERE l.adjudication_id=NEW.adjudication_id AND l.evidence_id=NEW.evidence_id AND e.source_id=NEW.source_id
 )
 BEGIN SELECT RAISE(ABORT,'source snapshot must match an adjudication evidence link'); END;
CREATE TRIGGER IF NOT EXISTS adjudication_source_snapshots_no_update BEFORE UPDATE ON adjudication_source_snapshots BEGIN SELECT RAISE(ABORT,'adjudication_source_snapshots is append-only'); END;
CREATE TRIGGER IF NOT EXISTS adjudication_source_snapshots_no_delete BEFORE DELETE ON adjudication_source_snapshots BEGIN SELECT RAISE(ABORT,'adjudication_source_snapshots is append-only'); END;
CREATE TRIGGER IF NOT EXISTS adjudication_claim_snapshots_no_late_insert
 BEFORE INSERT ON adjudication_claim_snapshots
 WHEN EXISTS (SELECT 1 FROM adjudication_seals WHERE adjudication_id=NEW.adjudication_id)
 BEGIN SELECT RAISE(ABORT,'adjudication is sealed; claim snapshot cannot be replaced'); END;
CREATE TRIGGER IF NOT EXISTS adjudication_seals_require_complete_inputs
 BEFORE INSERT ON adjudication_seals
 WHEN NOT EXISTS (SELECT 1 FROM adjudication_claim_snapshots WHERE adjudication_id=NEW.adjudication_id)
   OR (SELECT COUNT(*) FROM adjudication_evidence_links WHERE adjudication_id=NEW.adjudication_id)
      <> (SELECT COUNT(*) FROM adjudication_source_snapshots WHERE adjudication_id=NEW.adjudication_id)
 BEGIN SELECT RAISE(ABORT,'cannot seal adjudication with incomplete claim/evidence/source snapshots'); END;
CREATE TRIGGER IF NOT EXISTS adjudication_evidence_links_no_late_insert
 BEFORE INSERT ON adjudication_evidence_links
 WHEN EXISTS (SELECT 1 FROM adjudication_seals WHERE adjudication_id=NEW.adjudication_id)
 BEGIN SELECT RAISE(ABORT,'adjudication input set is sealed; create a new adjudication'); END;
CREATE TRIGGER IF NOT EXISTS adjudication_source_snapshots_no_late_insert
 BEFORE INSERT ON adjudication_source_snapshots
 WHEN EXISTS (SELECT 1 FROM adjudication_seals WHERE adjudication_id=NEW.adjudication_id)
 BEGIN SELECT RAISE(ABORT,'adjudication input set is sealed; create a new adjudication'); END;
CREATE TRIGGER IF NOT EXISTS adjudication_seals_no_update BEFORE UPDATE ON adjudication_seals BEGIN SELECT RAISE(ABORT,'adjudication_seals is append-only'); END;
CREATE TRIGGER IF NOT EXISTS adjudication_seals_no_delete BEFORE DELETE ON adjudication_seals BEGIN SELECT RAISE(ABORT,'adjudication_seals is append-only'); END;
CREATE TRIGGER IF NOT EXISTS adjudications_core_immutable
 BEFORE UPDATE ON adjudications
 WHEN NEW.adjudication_id IS NOT OLD.adjudication_id
   OR NEW.claim_id IS NOT OLD.claim_id
   OR NEW.verdict IS NOT OLD.verdict
   OR NEW.support_count IS NOT OLD.support_count
   OR NEW.contradict_count IS NOT OLD.contradict_count
   OR NEW.qualifies_count IS NOT OLD.qualifies_count
   OR NEW.evidence_count IS NOT OLD.evidence_count
   OR NEW.rationale IS NOT OLD.rationale
   OR NEW.limitations IS NOT OLD.limitations
   OR NEW.created_at IS NOT OLD.created_at
   OR OLD.review_state <> 'PROPOSED'
   OR NEW.review_state NOT IN ('ACCEPTED','REJECTED')
   OR NEW.reviewed_at IS NULL
   OR NEW.reviewed_at IS OLD.reviewed_at
 BEGIN SELECT RAISE(ABORT,'adjudication core is immutable; only one human review transition is allowed'); END;
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(9,'Seal complete adjudication input/output manifest; snapshot source metadata and guard post-seal mutation');


-- Schema v10: local transactional outbox, receiver inbox, durable receipts and quarantine.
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
 outcome TEXT NOT NULL CHECK(outcome='COMMITTED'),
 committed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(consumer_id,event_id)
);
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
INSERT OR IGNORE INTO schema_migrations(version,description)
VALUES(10,'Add local transactional outbox, idempotent receiver inbox, durable receipts, leases and conflict quarantine');
