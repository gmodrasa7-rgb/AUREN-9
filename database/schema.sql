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


-- AUREN execution ledger v4. Separate tables preserve legacy tasks and consumers.
CREATE TABLE IF NOT EXISTS execution_tasks (
 task_id TEXT PRIMARY KEY,
 idempotency_key TEXT NOT NULL UNIQUE,
 request_hash TEXT NOT NULL,
 objective TEXT NOT NULL,
 implementer_id TEXT NOT NULL,
 canonical_repo TEXT NOT NULL DEFAULT '',
 base_ref TEXT NOT NULL DEFAULT '',
 base_sha TEXT NOT NULL DEFAULT '',
 acceptance_json TEXT NOT NULL DEFAULT '[]',
 state TEXT NOT NULL CHECK(state IN ('PROPOSED','INVESTIGATED','DESIGNED','IMPLEMENTED','TESTED','VERIFIED','COMMITTED','PERSISTED','BLOCKED','FAILED','CANCELLED')),
 last_error TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_execution_tasks_state ON execution_tasks(state,updated_at);
CREATE TABLE IF NOT EXISTS execution_events (
 event_id TEXT PRIMARY KEY,
 task_id TEXT NOT NULL REFERENCES execution_tasks(task_id),
 sequence INTEGER NOT NULL CHECK(sequence > 0),
 from_state TEXT,
 to_state TEXT NOT NULL,
 action TEXT NOT NULL,
 payload_json TEXT NOT NULL,
 created_at TEXT NOT NULL,
 UNIQUE(task_id,sequence)
);
CREATE INDEX IF NOT EXISTS idx_execution_events_task ON execution_events(task_id,sequence);
CREATE TABLE IF NOT EXISTS execution_task_blocks (
 task_id TEXT PRIMARY KEY REFERENCES execution_tasks(task_id),
 resume_state TEXT NOT NULL CHECK(resume_state IN ('PROPOSED','INVESTIGATED','DESIGNED','IMPLEMENTED','TESTED','VERIFIED','COMMITTED')),
 blocker TEXT NOT NULL,
 created_at TEXT NOT NULL
);
DROP TRIGGER IF EXISTS execution_tasks_state_guard;
CREATE TRIGGER execution_tasks_state_guard
BEFORE UPDATE OF state ON execution_tasks
WHEN NEW.state <> OLD.state
BEGIN
 SELECT CASE WHEN NOT (
   (OLD.state='PROPOSED' AND NEW.state IN ('INVESTIGATED','BLOCKED','CANCELLED')) OR
   (OLD.state='INVESTIGATED' AND NEW.state IN ('DESIGNED','BLOCKED','CANCELLED')) OR
   (OLD.state='DESIGNED' AND NEW.state IN ('IMPLEMENTED','BLOCKED','CANCELLED')) OR
   (OLD.state='IMPLEMENTED' AND NEW.state IN ('TESTED','BLOCKED','FAILED')) OR
   (OLD.state='TESTED' AND NEW.state IN ('VERIFIED','IMPLEMENTED','BLOCKED','FAILED')) OR
   (OLD.state='VERIFIED' AND NEW.state IN ('COMMITTED','BLOCKED','FAILED')) OR
   (OLD.state='COMMITTED' AND NEW.state IN ('PERSISTED','BLOCKED')) OR
   (OLD.state='BLOCKED' AND (NEW.state='CANCELLED' OR NEW.state=(SELECT resume_state FROM execution_task_blocks WHERE task_id=OLD.task_id)))
 ) THEN RAISE(ABORT,'invalid execution task state transition') END;
 SELECT CASE WHEN NOT EXISTS (
   SELECT 1 FROM execution_events
   WHERE task_id=OLD.task_id
     AND sequence=(SELECT MAX(sequence) FROM execution_events WHERE task_id=OLD.task_id)
     AND from_state=OLD.state AND to_state=NEW.state AND action='STATE_TRANSITION'
 ) THEN RAISE(ABORT,'state update requires matching append-only transition event') END;
END;
CREATE TRIGGER IF NOT EXISTS execution_events_no_update BEFORE UPDATE ON execution_events BEGIN SELECT RAISE(ABORT,'execution_events is append-only'); END;
CREATE TRIGGER IF NOT EXISTS execution_events_no_delete BEFORE DELETE ON execution_events BEGIN SELECT RAISE(ABORT,'execution_events is append-only'); END;
CREATE TABLE IF NOT EXISTS execution_receipts (
 receipt_id TEXT PRIMARY KEY,
 task_id TEXT NOT NULL REFERENCES execution_tasks(task_id),
 stage TEXT NOT NULL CHECK(stage IN ('INVESTIGATION','DESIGN','IMPLEMENTATION','TEST','VERIFICATION','COMMIT','PERSISTENCE','FAILURE')),
 payload_json TEXT NOT NULL,
 payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64),
 recorded_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_execution_receipts_task ON execution_receipts(task_id,stage,recorded_at);
CREATE TRIGGER IF NOT EXISTS execution_receipts_no_update BEFORE UPDATE ON execution_receipts BEGIN SELECT RAISE(ABORT,'execution_receipts is append-only'); END;
CREATE TRIGGER IF NOT EXISTS execution_receipts_no_delete BEFORE DELETE ON execution_receipts BEGIN SELECT RAISE(ABORT,'execution_receipts is append-only'); END;
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(4,'Add idempotent execution tasks, append-only state events and SHA-256 evidence receipts; preserve legacy tasks table');

INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(5,'Persist exact resume stage for blocked tasks and enforce it in the database transition trigger');


-- AUREN goal, failure, and contribution provenance ledger v6.
-- Additive extension: execution_tasks remains the single task engine.
CREATE TABLE IF NOT EXISTS goals (
 goal_id TEXT PRIMARY KEY,
 parent_goal_id TEXT REFERENCES goals(goal_id),
 supersedes_goal_id TEXT REFERENCES goals(goal_id),
 title TEXT NOT NULL,
 statement TEXT NOT NULL,
 scope TEXT NOT NULL DEFAULT '',
 owner_id TEXT NOT NULL,
 priority INTEGER NOT NULL DEFAULT 100 CHECK(priority BETWEEN 0 AND 1000),
 status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','SUSPENDED','ACHIEVED','RETIRED')),
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_goals_status_priority ON goals(status,priority);
CREATE TABLE IF NOT EXISTS goal_events (
 event_id TEXT PRIMARY KEY,
 goal_id TEXT NOT NULL REFERENCES goals(goal_id),
 event_type TEXT NOT NULL,
 payload_json TEXT NOT NULL,
 previous_event_hash TEXT NOT NULL DEFAULT '',
 event_hash TEXT NOT NULL CHECK(length(event_hash)=64),
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_goal_events_goal ON goal_events(goal_id,created_at);
CREATE TRIGGER IF NOT EXISTS goal_events_no_update BEFORE UPDATE ON goal_events BEGIN SELECT RAISE(ABORT,'goal_events is append-only'); END;
CREATE TRIGGER IF NOT EXISTS goal_events_no_delete BEFORE DELETE ON goal_events BEGIN SELECT RAISE(ABORT,'goal_events is append-only'); END;
CREATE TABLE IF NOT EXISTS execution_task_goals (
 link_id TEXT PRIMARY KEY,
 task_id TEXT NOT NULL REFERENCES execution_tasks(task_id),
 goal_id TEXT NOT NULL REFERENCES goals(goal_id),
 relation TEXT NOT NULL CHECK(relation IN ('SUPPORTS','MEASURES','CONSTRAINS','DEPENDS_ON')),
 rationale TEXT NOT NULL,
 actor_id TEXT NOT NULL,
 linked_at TEXT NOT NULL,
 UNIQUE(task_id,goal_id,relation)
);
CREATE INDEX IF NOT EXISTS idx_task_goals_goal ON execution_task_goals(goal_id,task_id);
CREATE TRIGGER IF NOT EXISTS execution_task_goals_no_update BEFORE UPDATE ON execution_task_goals BEGIN SELECT RAISE(ABORT,'task-goal links are append-only; add a superseding event instead'); END;
CREATE TRIGGER IF NOT EXISTS execution_task_goals_no_delete BEFORE DELETE ON execution_task_goals BEGIN SELECT RAISE(ABORT,'task-goal links are append-only'); END;
CREATE TABLE IF NOT EXISTS failure_episodes (
 failure_id TEXT PRIMARY KEY,
 task_id TEXT REFERENCES execution_tasks(task_id),
 goal_id TEXT REFERENCES goals(goal_id),
 stage TEXT NOT NULL,
 category TEXT NOT NULL,
 summary TEXT NOT NULL,
 impact TEXT NOT NULL,
 evidence_ref TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'OPEN' CHECK(status IN ('OPEN','INVESTIGATING','RESOLVED','ACCEPTED_RISK','UNRESOLVED')),
 detected_at TEXT NOT NULL,
 resolved_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_failure_status ON failure_episodes(status,detected_at);
CREATE TABLE IF NOT EXISTS failure_relations (
 relation_id TEXT PRIMARY KEY,
 cause_failure_id TEXT NOT NULL REFERENCES failure_episodes(failure_id),
 effect_failure_id TEXT NOT NULL REFERENCES failure_episodes(failure_id),
 relation TEXT NOT NULL CHECK(relation IN ('CAUSES','CONTRIBUTES_TO','CORRELATED_WITH','BLOCKS')),
 evidence_ref TEXT NOT NULL,
 created_at TEXT NOT NULL,
 CHECK(cause_failure_id <> effect_failure_id),
 UNIQUE(cause_failure_id,effect_failure_id,relation)
);
CREATE TABLE IF NOT EXISTS contributions (
 contribution_id TEXT PRIMARY KEY,
 task_id TEXT REFERENCES execution_tasks(task_id),
 goal_id TEXT REFERENCES goals(goal_id),
 contributor_id TEXT NOT NULL,
 contribution_type TEXT NOT NULL,
 description TEXT NOT NULL,
 evidence_ref TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_contributions_goal ON contributions(goal_id,created_at);
CREATE TABLE IF NOT EXISTS contribution_rights (
 rights_id TEXT PRIMARY KEY,
 contribution_id TEXT NOT NULL REFERENCES contributions(contribution_id),
 rights_holder TEXT NOT NULL,
 license_or_permission TEXT NOT NULL,
 consent_evidence_ref TEXT NOT NULL,
 restrictions TEXT NOT NULL DEFAULT '',
 recorded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contribution_returns (
 return_id TEXT PRIMARY KEY,
 contribution_id TEXT NOT NULL REFERENCES contributions(contribution_id),
 recipient_id TEXT NOT NULL,
 return_type TEXT NOT NULL,
 amount_or_measure TEXT NOT NULL,
 allocation_basis TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('PROPOSED','APPROVED','DELIVERED','DISPUTED','NOT_APPLICABLE')),
 evidence_ref TEXT NOT NULL,
 recorded_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS contributions_no_update BEFORE UPDATE ON contributions BEGIN SELECT RAISE(ABORT,'contributions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS contributions_no_delete BEFORE DELETE ON contributions BEGIN SELECT RAISE(ABORT,'contributions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS contribution_rights_no_update BEFORE UPDATE ON contribution_rights BEGIN SELECT RAISE(ABORT,'contribution_rights are append-only'); END;
CREATE TRIGGER IF NOT EXISTS contribution_rights_no_delete BEFORE DELETE ON contribution_rights BEGIN SELECT RAISE(ABORT,'contribution_rights are append-only'); END;
CREATE TRIGGER IF NOT EXISTS contribution_returns_no_update BEFORE UPDATE ON contribution_returns BEGIN SELECT RAISE(ABORT,'contribution_returns are append-only'); END;
CREATE TRIGGER IF NOT EXISTS contribution_returns_no_delete BEFORE DELETE ON contribution_returns BEGIN SELECT RAISE(ABORT,'contribution_returns are append-only'); END;
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(6,'Add stable goal registry, task-goal links, failure episodes, contribution provenance, rights and return ledgers; preserve execution task engine');
