-- AUREN LIFE OS schema v4
-- Additive migration only. Existing v3 tables, rows, triggers and FTS5 objects are untouched.
-- Apply with sqlite3 executescript(); on any exception the caller MUST rollback.
BEGIN IMMEDIATE;

-- Fail before DDL if the database history is incomplete, unknown, or belongs to another v4 feature.
-- This branch is based on the v3 main schema; v4 remains provisional until integrated lineage is approved.
CREATE TEMP TABLE _life_os_v4_preflight (ok INTEGER NOT NULL CHECK(ok=1));
INSERT INTO _life_os_v4_preflight(ok)
SELECT CASE WHEN
  EXISTS (
    SELECT 1 FROM schema_migrations
    WHERE version=1
      AND description='Initial AUREN schema: provenance, claims, evidence, memory, task state, evaluation and FTS5'
  )
  AND EXISTS (
    SELECT 1 FROM schema_migrations
    WHERE version=2
      AND description='Add bounded source discovery candidates and ingestion run audit records'
  )
  AND EXISTS (
    SELECT 1 FROM schema_migrations
    WHERE version=3
      AND description='Add auditable claim-evidence adjudication proposals; no automatic truth promotion'
  )
  AND NOT EXISTS (
    SELECT 1 FROM schema_migrations
    WHERE version NOT IN (1,2,3,4)
  )
  AND NOT EXISTS (
    SELECT 1 FROM schema_migrations
    WHERE version=4
      AND description <> 'Additive AUREN LIFE OS events, quarantine, normalized ledgers, human approvals and outbound privacy guard'
  )
THEN 1 ELSE 0 END;
DROP TABLE _life_os_v4_preflight;

CREATE TABLE IF NOT EXISTS life_events (
  event_id TEXT PRIMARY KEY,
  domain TEXT NOT NULL CHECK(domain IN ('LIFE','FAMILY','RESEARCH','GOV')),
  category TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'RAW'
    CHECK(status IN ('RAW','VERIFIED','PENDING_APPROVAL','QUARANTINED','ARCHIVED')),
  title TEXT NOT NULL,
  payload_json TEXT NOT NULL DEFAULT '{}',
  source_ref TEXT,
  source_dedupe_key TEXT UNIQUE,
  canonical_hash TEXT NOT NULL,
  sensitivity_tier TEXT NOT NULL DEFAULT 'TIER_1_INTERNAL'
    CHECK(sensitivity_tier IN ('TIER_0_PUBLIC','TIER_1_INTERNAL','TIER_2_RESTRICTED','TIER_3_LOCAL_ONLY')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_life_events_domain_status ON life_events(domain,status,created_at);
CREATE INDEX IF NOT EXISTS idx_life_events_category ON life_events(category,created_at);
CREATE INDEX IF NOT EXISTS idx_life_events_hash ON life_events(canonical_hash);

CREATE TABLE IF NOT EXISTS life_ingest_quarantine (
  quarantine_id TEXT PRIMARY KEY,
  event_id TEXT,
  reason_code TEXT NOT NULL CHECK(reason_code IN
    ('PARSE_FAILED','DUPLICATE','BLOCKED_SENSITIVE','EXTERNAL_API_FAILED','VALIDATION_FAILED','MANUAL_HOLD')),
  raw_snapshot_uri TEXT,
  raw_content_hash TEXT NOT NULL,
  error_detail TEXT NOT NULL DEFAULT '',
  retry_status TEXT NOT NULL DEFAULT 'NOT_RETRIED'
    CHECK(retry_status IN ('NOT_RETRIED','RETRY_PENDING','REPROCESSED','DISCARDED')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  resolved_at TEXT,
  FOREIGN KEY(event_id) REFERENCES life_events(event_id)
);
CREATE INDEX IF NOT EXISTS idx_life_quarantine_status ON life_ingest_quarantine(retry_status,created_at);

CREATE TABLE IF NOT EXISTS life_finance_ledger (
  finance_id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL UNIQUE REFERENCES life_events(event_id),
  entry_type TEXT NOT NULL CHECK(entry_type IN ('INCOME','EXPENSE','DEBT','BENEFIT','TRANSFER','ADJUSTMENT')),
  amount_minor INTEGER NOT NULL CHECK(amount_minor >= 0),
  currency TEXT NOT NULL DEFAULT 'KRW',
  occurred_on TEXT,
  due_on TEXT,
  evidence_ref TEXT,
  verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED'
    CHECK(verification_status IN ('UNVERIFIED','VERIFIED','DISPUTED')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_life_finance_dates ON life_finance_ledger(occurred_on,due_on);

CREATE TABLE IF NOT EXISTS family_care_records (
  care_record_id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL UNIQUE REFERENCES life_events(event_id),
  subject_key TEXT NOT NULL,
  record_type TEXT NOT NULL CHECK(record_type IN ('CHILD_ROUTINE','CHILD_LEARNING','REWARD','MEAL','NUTRITION','CARE_NOTE')),
  metric_code TEXT NOT NULL DEFAULT '',
  value_num REAL,
  value_code TEXT,
  observed_at TEXT NOT NULL,
  sensitivity_tier TEXT NOT NULL DEFAULT 'TIER_2_RESTRICTED'
    CHECK(sensitivity_tier IN ('TIER_1_INTERNAL','TIER_2_RESTRICTED','TIER_3_LOCAL_ONLY')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_family_care_subject_time ON family_care_records(subject_key,observed_at);

CREATE TABLE IF NOT EXISTS life_schedule_obligations (
  obligation_id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL UNIQUE REFERENCES life_events(event_id),
  obligation_type TEXT NOT NULL CHECK(obligation_type IN ('APPOINTMENT','EMPLOYMENT_ACTIVITY','PAYMENT_DUE','SCHOOL_TASK','FAMILY_TASK','OTHER')),
  title TEXT NOT NULL,
  due_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'OPEN'
    CHECK(status IN ('OPEN','COMPLETED','CANCELLED','OVERDUE','VERIFICATION_REQUIRED')),
  source_ref TEXT,
  reminder_at TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_life_obligations_due ON life_schedule_obligations(status,due_at);

CREATE TABLE IF NOT EXISTS life_approval_requests (
  approval_id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL REFERENCES life_events(event_id),
  action_type TEXT NOT NULL CHECK(action_type IN ('FINANCIAL_COMMIT','EXTERNAL_SEND','CANONICAL_UPDATE','DELETE','CHILD_REWARD_RULE_CHANGE','OTHER')),
  request_summary TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'PENDING'
    CHECK(status IN ('PENDING','APPROVED','REJECTED','CANCELLED')),
  requested_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  resolved_at TEXT,
  UNIQUE(event_id,action_type)
);
CREATE TABLE IF NOT EXISTS life_approval_decisions (
  decision_id TEXT PRIMARY KEY,
  approval_id TEXT NOT NULL REFERENCES life_approval_requests(approval_id),
  decision TEXT NOT NULL CHECK(decision IN ('APPROVE','REJECT')),
  approver TEXT NOT NULL CHECK(approver='HUMAN'),
  rationale TEXT NOT NULL,
  decided_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_life_approvals_status ON life_approval_requests(status,requested_at);
CREATE TRIGGER IF NOT EXISTS life_approval_decisions_no_update
BEFORE UPDATE ON life_approval_decisions BEGIN SELECT RAISE(ABORT,'life_approval_decisions is append-only'); END;
CREATE TRIGGER IF NOT EXISTS life_approval_decisions_no_delete
BEFORE DELETE ON life_approval_decisions BEGIN SELECT RAISE(ABORT,'life_approval_decisions is append-only'); END;
CREATE TRIGGER IF NOT EXISTS life_approval_status_requires_decision
BEFORE UPDATE OF status ON life_approval_requests
WHEN NEW.status IN ('APPROVED','REJECTED')
 AND NOT EXISTS (
   SELECT 1 FROM life_approval_decisions d
   WHERE d.approval_id=NEW.approval_id
     AND d.decision=CASE NEW.status WHEN 'APPROVED' THEN 'APPROVE' ELSE 'REJECT' END
 )
BEGIN SELECT RAISE(ABORT,'approval status requires matching human decision'); END;

CREATE TABLE IF NOT EXISTS life_external_field_allowlist (
  allowlist_id TEXT PRIMARY KEY,
  domain TEXT NOT NULL,
  category TEXT NOT NULL,
  field_path TEXT NOT NULL,
  destination TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
  approved_by TEXT NOT NULL DEFAULT 'HUMAN' CHECK(approved_by='HUMAN'),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  UNIQUE(domain,category,field_path,destination)
);
CREATE TABLE IF NOT EXISTS life_outbound_queue (
  outbound_id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL REFERENCES life_events(event_id),
  destination TEXT NOT NULL,
  field_path TEXT NOT NULL,
  sanitized_payload_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'PENDING'
    CHECK(status IN ('PENDING','SENT','FAILED','CANCELLED')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  sent_at TEXT
);
CREATE TRIGGER IF NOT EXISTS life_outbound_guard
BEFORE INSERT ON life_outbound_queue
WHEN
  (SELECT sensitivity_tier FROM life_events WHERE event_id=NEW.event_id)='TIER_3_LOCAL_ONLY'
  OR (SELECT status FROM life_events WHERE event_id=NEW.event_id)<>'VERIFIED'
  OR NOT EXISTS (
    SELECT 1 FROM life_events e
    JOIN life_external_field_allowlist a
      ON a.domain=e.domain AND a.category=e.category
     AND a.destination=NEW.destination AND a.field_path=NEW.field_path AND a.enabled=1
    WHERE e.event_id=NEW.event_id
  )
  OR (
    (SELECT sensitivity_tier FROM life_events WHERE event_id=NEW.event_id)='TIER_2_RESTRICTED'
    AND NOT EXISTS (
      SELECT 1 FROM life_approval_requests r
      JOIN life_approval_decisions d ON d.approval_id=r.approval_id
      WHERE r.event_id=NEW.event_id AND r.action_type='EXTERNAL_SEND'
        AND r.status='APPROVED' AND d.decision='APPROVE'
    )
  )
BEGIN SELECT RAISE(ABORT,'outbound blocked by LIFE OS privacy/approval policy'); END;

CREATE TRIGGER IF NOT EXISTS life_events_ai AFTER INSERT ON life_events
BEGIN
  INSERT INTO research_fts(entity_type,entity_id,title,body)
  VALUES('life_event',NEW.event_id,NEW.title,NEW.category || ' ' || NEW.domain);
END;
CREATE TRIGGER IF NOT EXISTS life_events_au AFTER UPDATE ON life_events
BEGIN
  DELETE FROM research_fts WHERE entity_type='life_event' AND entity_id=OLD.event_id;
  INSERT INTO research_fts(entity_type,entity_id,title,body)
  VALUES('life_event',NEW.event_id,NEW.title,NEW.category || ' ' || NEW.domain);
END;
CREATE TRIGGER IF NOT EXISTS life_events_ad AFTER DELETE ON life_events
BEGIN
  DELETE FROM research_fts WHERE entity_type='life_event' AND entity_id=OLD.event_id;
END;

-- LIFE OS changes are mirrored into the existing append-only v3 audit ledger.
-- Payloads, titles, amounts, medical details and raw source URIs are deliberately excluded.
CREATE TRIGGER IF NOT EXISTS life_events_no_delete
BEFORE DELETE ON life_events
BEGIN SELECT RAISE(ABORT,'life_events are archived, not deleted'); END;
CREATE TRIGGER IF NOT EXISTS life_events_audit_insert
AFTER INSERT ON life_events
BEGIN
  INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason)
  VALUES('evt_life_' || lower(hex(randomblob(12))),'life_event',NEW.event_id,'INGEST',
    '{"domain":"' || NEW.domain || '","category":"' || NEW.category ||
    '","status":"' || NEW.status || '","sensitivity_tier":"' || NEW.sensitivity_tier || '"}',
    'LIFE OS event created; sensitive payload excluded');
END;
CREATE TRIGGER IF NOT EXISTS life_events_audit_update
AFTER UPDATE ON life_events
BEGIN
  INSERT INTO change_events(event_id,entity_type,entity_id,action,before_json,after_json,reason)
  VALUES('evt_life_' || lower(hex(randomblob(12))),'life_event',NEW.event_id,'UPDATE',
    '{"status":"' || OLD.status || '","sensitivity_tier":"' || OLD.sensitivity_tier || '"}',
    '{"status":"' || NEW.status || '","sensitivity_tier":"' || NEW.sensitivity_tier || '"}',
    'LIFE OS event updated; sensitive payload excluded');
END;
CREATE TRIGGER IF NOT EXISTS life_finance_audit_insert
AFTER INSERT ON life_finance_ledger
BEGIN
  INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason)
  VALUES('evt_life_' || lower(hex(randomblob(12))),'life_finance',NEW.finance_id,'INSERT',
    '{"event_id":"' || NEW.event_id || '","entry_type":"' || NEW.entry_type || '","currency":"' || NEW.currency || '"}',
    'Finance ledger row created; amount and evidence excluded');
END;
CREATE TRIGGER IF NOT EXISTS family_care_audit_insert
AFTER INSERT ON family_care_records
BEGIN
  INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason)
  VALUES('evt_life_' || lower(hex(randomblob(12))),'family_care',NEW.care_record_id,'INSERT',
    '{"event_id":"' || NEW.event_id || '","record_type":"' || NEW.record_type || '"}',
    'Family care row created; subject and values excluded');
END;
CREATE TRIGGER IF NOT EXISTS life_schedule_audit_insert
AFTER INSERT ON life_schedule_obligations
BEGIN
  INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason)
  VALUES('evt_life_' || lower(hex(randomblob(12))),'life_schedule',NEW.obligation_id,'INSERT',
    '{"event_id":"' || NEW.event_id || '","obligation_type":"' || NEW.obligation_type || '","status":"' || NEW.status || '"}',
    'Schedule obligation created');
END;
CREATE TRIGGER IF NOT EXISTS life_approval_audit_insert
AFTER INSERT ON life_approval_decisions
BEGIN
  INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason)
  VALUES('evt_life_' || lower(hex(randomblob(12))),'life_approval',NEW.approval_id,NEW.decision,
    '{"approver":"HUMAN","decision":"' || NEW.decision || '"}',
    'Human approval decision recorded');
END;

INSERT OR IGNORE INTO schema_migrations(version,description)
VALUES(4,'Additive AUREN LIFE OS events, quarantine, normalized ledgers, human approvals and outbound privacy guard');

COMMIT;
