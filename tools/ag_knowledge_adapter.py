#!/usr/bin/env python3
"""Read-only, schema-checked adapter for the local AUREN SQLite knowledge base."""
import argparse
import json
import sqlite3
from pathlib import Path
from urllib.parse import quote

EXPECTED_SCHEMA_VERSION = 3
REQUIRED_COLUMNS = {
    "schema_migrations": {"version", "description"},
    "memory_items": {"memory_id", "memory_type", "title", "body", "status", "scope", "confidence", "valid_from", "valid_until", "created_at", "updated_at"},
    "tasks": {"task_id", "title", "status", "checkpoint", "next_action", "updated_at"},
    "decisions": {"decision_id", "subject", "decision", "rationale", "evidence_refs", "created_at"},
    "evaluations": {"evaluation_id", "test_name", "system_version", "metric", "value", "sample_size", "conditions", "created_at"},
    "change_events": {"event_id", "entity_type", "entity_id", "action", "before_json", "after_json", "reason", "created_at"},
    "adjudications": {"adjudication_id", "claim_id", "verdict", "review_state", "rationale", "limitations", "created_at"},
}


class KnowledgeAdapterError(RuntimeError):
    """Raised when the local database cannot be read safely."""


class KnowledgeAdapter:
    """Fixed-query adapter. It never creates, migrates, or writes to the database."""

    def __init__(self, db_path):
        self.path = Path(db_path).expanduser().resolve()
        if not self.path.is_file():
            raise KnowledgeAdapterError(f"database file does not exist: {self.path}")
        uri = self.path.as_uri() + "?mode=ro"
        try:
            self.connection = sqlite3.connect(uri, uri=True, timeout=3)
            self.connection.row_factory = sqlite3.Row
            self.connection.execute("PRAGMA query_only=ON")
            self.connection.execute("PRAGMA foreign_keys=ON")
            self.connection.execute("PRAGMA busy_timeout=3000")
            self._validate_schema()
        except (sqlite3.Error, KnowledgeAdapterError) as exc:
            if hasattr(self, "connection"):
                self.connection.close()
            if isinstance(exc, KnowledgeAdapterError):
                raise
            raise KnowledgeAdapterError(f"unable to open/validate read-only database: {exc}") from exc

    def _validate_schema(self):
        tables = {row["name"] for row in self.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        missing_tables = sorted(set(REQUIRED_COLUMNS) - tables)
        if missing_tables:
            raise KnowledgeAdapterError("schema missing required tables: " + ", ".join(missing_tables))
        for table, expected in REQUIRED_COLUMNS.items():
            actual = {row["name"] for row in self.connection.execute(f'PRAGMA table_info("{table}")')}
            missing = sorted(expected - actual)
            if missing:
                raise KnowledgeAdapterError(f"schema drift in {table}; missing columns: " + ", ".join(missing))
        version = self.connection.execute(
            "SELECT MAX(version) FROM schema_migrations"
        ).fetchone()[0]
        if version != EXPECTED_SCHEMA_VERSION:
            raise KnowledgeAdapterError(
                f"unsupported schema version {version!r}; expected {EXPECTED_SCHEMA_VERSION}"
            )

    def _rows(self, sql, limit):
        return [dict(row) for row in self.connection.execute(sql, (limit,)).fetchall()]

    def read_experiences(self, limit_per_table=500):
        if not isinstance(limit_per_table, int) or not 1 <= limit_per_table <= 10000:
            raise ValueError("limit_per_table must be an integer from 1 to 10000")
        # Every query is fixed, read-only, bounded, and restricted to non-secret knowledge records.
        return {
            "memories": self._rows(
                "SELECT memory_id,memory_type,title,body,status,scope,confidence,valid_from,valid_until,created_at,updated_at "
                "FROM memory_items WHERE status='ACTIVE' ORDER BY updated_at DESC LIMIT ?", limit_per_table),
            "tasks": self._rows(
                "SELECT task_id,title,status,checkpoint,next_action,updated_at FROM tasks "
                "WHERE status IN ('COMPLETED','FAILED') ORDER BY updated_at DESC LIMIT ?", limit_per_table),
            "decisions": self._rows(
                "SELECT decision_id,subject,decision,rationale,evidence_refs,created_at FROM decisions "
                "ORDER BY created_at DESC LIMIT ?", limit_per_table),
            "evaluations": self._rows(
                "SELECT evaluation_id,test_name,system_version,metric,value,sample_size,conditions,created_at "
                "FROM evaluations ORDER BY created_at DESC LIMIT ?", limit_per_table),
            "change_events": self._rows(
                "SELECT event_id,entity_type,entity_id,action,before_json,after_json,reason,created_at "
                "FROM change_events ORDER BY created_at DESC LIMIT ?", limit_per_table),
            "adjudications": self._rows(
                "SELECT adjudication_id,claim_id,verdict,review_state,rationale,limitations,created_at "
                "FROM adjudications ORDER BY created_at DESC LIMIT ?", limit_per_table),
        }

    def close(self):
        self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/auren.sqlite")
    parser.add_argument("--limit-per-table", type=int, default=500)
    args = parser.parse_args()
    with KnowledgeAdapter(args.db) as adapter:
        data = adapter.read_experiences(args.limit_per_table)
    print(json.dumps({"schema_version": EXPECTED_SCHEMA_VERSION,
                      "read_only": True,
                      "counts": {key: len(value) for key, value in data.items()}},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
