#!/usr/bin/env python3
"""Idempotent bridge from the canonical execution task to a research session and sync outbox.

This module adds no second task queue. execution_tasks remains the lifecycle owner.
The outbox is local durable intent only; it does not claim remote delivery.
"""
from __future__ import annotations
import hashlib
import json
import sqlite3
from pathlib import Path

def _id(prefix: str, value: str) -> str:
    return prefix + hashlib.sha256(value.encode("utf-8")).hexdigest()[:20]

def _connect(db: str):
    con = sqlite3.connect(db, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def ensure_schema(con: sqlite3.Connection) -> None:
    con.executescript("""
    CREATE TABLE IF NOT EXISTS research_sessions (
      session_id TEXT PRIMARY KEY,
      task_id TEXT NOT NULL UNIQUE REFERENCES execution_tasks(task_id),
      research_question TEXT NOT NULL,
      scope TEXT NOT NULL DEFAULT '',
      research_type TEXT NOT NULL DEFAULT 'GENERAL',
      status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','STOP_CANDIDATE','COMPLETED','ABANDONED')),
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
      updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
    );
    CREATE TABLE IF NOT EXISTS research_queries (
      query_id TEXT PRIMARY KEY,
      session_id TEXT NOT NULL REFERENCES research_sessions(session_id),
      query_text TEXT NOT NULL,
      query_fingerprint TEXT NOT NULL,
      query_role TEXT NOT NULL DEFAULT 'DISCOVERY',
      provider TEXT NOT NULL DEFAULT 'all',
      status TEXT NOT NULL DEFAULT 'PLANNED' CHECK(status IN ('PLANNED','EXECUTED','PARTIAL','FAILED','SKIPPED')),
      result_count INTEGER NOT NULL DEFAULT 0,
      new_result_count INTEGER NOT NULL DEFAULT 0,
      error TEXT NOT NULL DEFAULT '',
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
      UNIQUE(session_id,query_fingerprint)
    );
    CREATE TABLE IF NOT EXISTS sync_outbox (
      event_id TEXT PRIMARY KEY, event_type TEXT NOT NULL, schema_version INTEGER NOT NULL CHECK(schema_version>=1),
      aggregate_type TEXT NOT NULL, aggregate_id TEXT NOT NULL, aggregate_version INTEGER NOT NULL CHECK(aggregate_version>=1),
      event_json TEXT NOT NULL, payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64),
      status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','IN_FLIGHT','RETRY_WAIT','ACKNOWLEDGED','QUARANTINED')),
      attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts>=0),
      available_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
      target_id TEXT, lease_token TEXT, lease_until TEXT, acknowledged_at TEXT,
      receiver_receipt_json TEXT, receiver_receipt_sha256 TEXT, last_error TEXT NOT NULL DEFAULT '',
      UNIQUE(aggregate_type,aggregate_id,aggregate_version)
    );
    CREATE INDEX IF NOT EXISTS idx_sync_outbox_ready ON sync_outbox(status,available_at,created_at);
    CREATE TABLE IF NOT EXISTS sync_inbox (
      consumer_id TEXT NOT NULL, event_id TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
      event_json TEXT NOT NULL, received_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
      PRIMARY KEY(consumer_id,event_id)
    );
    CREATE TABLE IF NOT EXISTS sync_receipts (
      consumer_id TEXT NOT NULL, event_id TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
      outcome TEXT NOT NULL CHECK(outcome='COMMITTED'),
      committed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
      PRIMARY KEY(consumer_id,event_id)
    );
    CREATE TABLE IF NOT EXISTS sync_quarantine (
      quarantine_id INTEGER PRIMARY KEY, consumer_id TEXT NOT NULL, event_id TEXT NOT NULL,
      payload_sha256 TEXT NOT NULL, event_json TEXT NOT NULL, reason TEXT NOT NULL,
      quarantined_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
      UNIQUE(consumer_id,event_id,payload_sha256)
    );
    CREATE TRIGGER IF NOT EXISTS sync_outbox_event_immutable
      BEFORE UPDATE ON sync_outbox
      WHEN NEW.event_id IS NOT OLD.event_id OR NEW.event_type IS NOT OLD.event_type
        OR NEW.schema_version IS NOT OLD.schema_version OR NEW.aggregate_type IS NOT OLD.aggregate_type
        OR NEW.aggregate_id IS NOT OLD.aggregate_id OR NEW.aggregate_version IS NOT OLD.aggregate_version
        OR NEW.event_json IS NOT OLD.event_json OR NEW.payload_sha256 IS NOT OLD.payload_sha256
      BEGIN SELECT RAISE(ABORT,'outbox event content is immutable'); END;
    CREATE TRIGGER IF NOT EXISTS sync_outbox_no_delete BEFORE DELETE ON sync_outbox
      BEGIN SELECT RAISE(ABORT,'sync_outbox is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS sync_inbox_no_update BEFORE UPDATE ON sync_inbox
      BEGIN SELECT RAISE(ABORT,'sync_inbox is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS sync_inbox_no_delete BEFORE DELETE ON sync_inbox
      BEGIN SELECT RAISE(ABORT,'sync_inbox is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS sync_receipts_no_update BEFORE UPDATE ON sync_receipts
      BEGIN SELECT RAISE(ABORT,'sync_receipts is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS sync_receipts_no_delete BEFORE DELETE ON sync_receipts
      BEGIN SELECT RAISE(ABORT,'sync_receipts is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS sync_quarantine_no_update BEFORE UPDATE ON sync_quarantine
      BEGIN SELECT RAISE(ABORT,'sync_quarantine is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS sync_quarantine_no_delete BEFORE DELETE ON sync_quarantine
      BEGIN SELECT RAISE(ABORT,'sync_quarantine is append-only'); END;
    INSERT OR IGNORE INTO schema_migrations(version,description)
      VALUES(6,'Add task-linked research sessions, discovery queries and transactional sync receipts');
    """)
    con.commit()

def ensure_receiver_schema(con: sqlite3.Connection) -> None:
    """Create only receiver-owned tables; do not import sender task/session foreign keys."""
    con.executescript("""
    CREATE TABLE IF NOT EXISTS sync_inbox (
      consumer_id TEXT NOT NULL, event_id TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
      event_json TEXT NOT NULL, received_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
      PRIMARY KEY(consumer_id,event_id)
    );
    CREATE TABLE IF NOT EXISTS sync_receipts (
      consumer_id TEXT NOT NULL, event_id TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
      outcome TEXT NOT NULL CHECK(outcome='COMMITTED'),
      committed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
      PRIMARY KEY(consumer_id,event_id)
    );
    CREATE TABLE IF NOT EXISTS sync_quarantine (
      quarantine_id INTEGER PRIMARY KEY, consumer_id TEXT NOT NULL, event_id TEXT NOT NULL,
      payload_sha256 TEXT NOT NULL, event_json TEXT NOT NULL, reason TEXT NOT NULL,
      quarantined_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
      UNIQUE(consumer_id,event_id,payload_sha256)
    );
    CREATE TRIGGER IF NOT EXISTS sync_inbox_no_update BEFORE UPDATE ON sync_inbox
      BEGIN SELECT RAISE(ABORT,'sync_inbox is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS sync_inbox_no_delete BEFORE DELETE ON sync_inbox
      BEGIN SELECT RAISE(ABORT,'sync_inbox is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS sync_receipts_no_update BEFORE UPDATE ON sync_receipts
      BEGIN SELECT RAISE(ABORT,'sync_receipts is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS sync_receipts_no_delete BEFORE DELETE ON sync_receipts
      BEGIN SELECT RAISE(ABORT,'sync_receipts is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS sync_quarantine_no_update BEFORE UPDATE ON sync_quarantine
      BEGIN SELECT RAISE(ABORT,'sync_quarantine is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS sync_quarantine_no_delete BEFORE DELETE ON sync_quarantine
      BEGIN SELECT RAISE(ABORT,'sync_quarantine is append-only'); END;
    """)
    con.commit()

def link_task(db: str, task_id: str, question: str) -> dict:
    if not isinstance(task_id,str) or not task_id or not isinstance(question,str) or not question.strip():
        raise ValueError("task_id and non-empty question are required")
    from tools.auren_sync import make_event, enqueue_event
    session_id = _id("rsh_", task_id)
    query_fingerprint = hashlib.sha256(" ".join(question.casefold().split()).encode("utf-8")).hexdigest()
    query_id = _id("qry_", task_id + ":" + query_fingerprint)
    event_id = _id("evt_", "research-session-linked:" + task_id)
    with _connect(db) as con:
        ensure_schema(con)
        task = con.execute("SELECT task_id,objective,created_at FROM execution_tasks WHERE task_id=?", (task_id,)).fetchone()
        if task is None:
            raise ValueError("canonical execution task not found")
        existing = con.execute("SELECT session_id,research_question FROM research_sessions WHERE task_id=?", (task_id,)).fetchone()
        if existing and (existing["session_id"] != session_id or existing["research_question"] != question):
            raise ValueError("task already linked to a different research session/question")
        con.execute("""INSERT OR IGNORE INTO research_sessions
          (session_id,task_id,research_question) VALUES(?,?,?)""", (session_id,task_id,question))
        con.execute("""INSERT OR IGNORE INTO research_queries
          (query_id,session_id,query_text,query_fingerprint,query_role,provider)
          VALUES(?,?,?,?, 'DISCOVERY','all')""", (query_id,session_id,question,query_fingerprint))
        event = make_event(event_id=event_id,event_type="RESEARCH_SESSION_LINKED",schema_version=1,
          aggregate_type="execution_task",aggregate_id=task_id,aggregate_version=1,
          payload={"task_id":task_id,"session_id":session_id,"query_id":query_id,
                   "question_sha256":hashlib.sha256(question.encode("utf-8")).hexdigest()},
          sensitivity="INTERNAL",access_scope="RESTRICTED",event_time=task["created_at"],recorded_at=task["created_at"])
        enqueue_event(con,event)
    return {"task_id":task_id,"session_id":session_id,"query_id":query_id,"outbox_event_id":event_id,"status":"LINKED"}

def audit(db: str) -> dict:
    with _connect(db) as con:
        ensure_schema(con)
        tasks=con.execute("SELECT COUNT(*) FROM execution_tasks").fetchone()[0]
        sessions=con.execute("SELECT COUNT(*) FROM research_sessions").fetchone()[0]
        unlinked=con.execute("""SELECT COUNT(*) FROM execution_tasks t LEFT JOIN research_sessions s
          ON s.task_id=t.task_id WHERE s.task_id IS NULL""").fetchone()[0]
        queries=con.execute("SELECT COUNT(*) FROM research_queries").fetchone()[0]
        outbox=con.execute("SELECT COUNT(*) FROM sync_outbox").fetchone()[0]
        pending=con.execute("SELECT COUNT(*) FROM sync_outbox WHERE status!='ACKNOWLEDGED'").fetchone()[0]
    return {"execution_tasks":tasks,"research_sessions":sessions,"unlinked_tasks":unlinked,
            "research_queries":queries,"outbox_events":outbox,"pending_outbox_events":pending,
            "status":"PASS" if tasks==sessions and unlinked==0 else "INCOMPLETE"}
