#!/usr/bin/env python3
"""Explicit, approval-gated, backup-first local SQLite schema migration."""
from __future__ import annotations
import argparse
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

try:
    from .auren_authorization import authorize_action
    from .auren_identity import local_principal_id
except ImportError:
    from auren_authorization import authorize_action
    from auren_identity import local_principal_id

ROOT = Path(__file__).resolve().parents[1]
CORE_SCHEMA = ROOT / "database" / "schema.sql"
SYNC_SCHEMA = ROOT / "database" / "sync_schema.sql"


def _integrity(conn: sqlite3.Connection) -> dict:
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    foreign = [tuple(row) for row in conn.execute("PRAGMA foreign_key_check")]
    if integrity != "ok" or foreign:
        raise RuntimeError(f"database validation failed: integrity={integrity}, foreign_keys={foreign[:10]}")
    return {"integrity_check": integrity, "foreign_key_violations": len(foreign)}


def _versions(conn: sqlite3.Connection) -> dict:
    out = {}
    for name, table in (("core", "schema_migrations"), ("sync", "sync_schema_migrations")):
        exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        out[name] = conn.execute(f"SELECT MAX(version) FROM {table}").fetchone()[0] if exists else None
    return out


def _consume_migration_approval(auth_db: str | Path, token: str, db: Path, backup: Path) -> None:
    if not token:
        raise PermissionError("DENY: one-use db.migrate approval token is required")
    if not Path(auth_db).is_file():
        raise FileNotFoundError("trusted approval ledger does not exist; refusing to create one implicitly")
    with sqlite3.connect(str(auth_db)) as auth:
        authorize_action(
            auth, actor_id=local_principal_id(), action="db.migrate", resource=str(db),
            parameters={"db": str(db), "backup": str(backup)},
            now=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            approval_token=token,
        )


def migrate_database(database: str | Path, backup: str | Path, *,
                     approval_db: str | Path | None = None,
                     approval_token: str | None = None,
                     before_validate: Callable[[sqlite3.Connection], None] | None = None) -> dict:
    db = Path(database).resolve()
    bak = Path(backup).resolve()
    if not db.is_file():
        raise FileNotFoundError(db)
    if db == bak:
        raise ValueError("backup path must differ from database")
    if bak.exists():
        raise FileExistsError(bak)
    if not CORE_SCHEMA.is_file() or not SYNC_SCHEMA.is_file():
        raise FileNotFoundError("schema source file missing")
    if approval_db is None or not approval_token:
        raise PermissionError("DENY: db.migrate requires --auth-db and a one-use approval token")
    if Path(approval_db).resolve() in {db, bak}:
        raise ValueError("approval ledger must be separate from both database and backup paths")

    source = sqlite3.connect(f"file:{db.as_posix()}?mode=rw", uri=True)
    backup_conn = None
    backup_verified = False
    try:
        source.execute("PRAGMA foreign_keys=ON")
        source_integrity = _integrity(source)
        # Approval is consumed only after read-only preflight and before any backup or schema mutation.
        _consume_migration_approval(approval_db, approval_token, db, bak)
        bak.parent.mkdir(parents=True, exist_ok=True)
        backup_conn = sqlite3.connect(bak)
        source.backup(backup_conn)
        backup_conn.commit()
        backup_integrity = backup_conn.execute("PRAGMA integrity_check").fetchone()[0]
        backup_fk = backup_conn.execute("PRAGMA foreign_key_check").fetchall()
        if backup_integrity != "ok" or backup_fk:
            raise RuntimeError(f"backup validation failed: integrity={backup_integrity}, foreign_keys={len(backup_fk)}")
        backup_verified = True
        backup_conn.close()
        backup_conn = None
        before = _versions(source)
        source.executescript(CORE_SCHEMA.read_text(encoding="utf-8"))
        source.executescript(SYNC_SCHEMA.read_text(encoding="utf-8"))
        if before_validate:
            before_validate(source)
        validation = _integrity(source)
        after = _versions(source)
        if after["core"] is None or after["sync"] is None:
            raise RuntimeError("schema migration ledger missing")
        source.commit()
        return {
            "database": str(db), "backup": str(bak), "before_versions": before,
            "source_integrity_check": source_integrity["integrity_check"],
            "after_versions": after, "backup_integrity_check": backup_integrity,
            "backup_foreign_key_violations": len(backup_fk), **validation, "status": "MIGRATED",
        }
    except BaseException:
        if backup_conn is not None:
            backup_conn.close()
        source.close()
        if backup_verified:
            restore = sqlite3.connect(db)
            saved = sqlite3.connect(f"file:{bak.as_posix()}?mode=ro", uri=True)
            try:
                saved.backup(restore)
                restore.commit()
            finally:
                saved.close()
                restore.close()
        raise
    finally:
        try:
            source.close()
        except Exception:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--backup", required=True)
    parser.add_argument("--auth-db", required=True, help="approval ledger provisioned by a trusted approval service")
    parser.add_argument("--approval-token", required=True, help="one-use token bound to the exact DB and backup paths")
    args = parser.parse_args()
    db = str(Path(args.db).resolve())
    backup = str(Path(args.backup).resolve())

    print(json.dumps(
        migrate_database(db, backup, approval_db=args.auth_db, approval_token=args.approval_token),
        ensure_ascii=False, indent=2,
    ))


if __name__ == "__main__":
    main()
