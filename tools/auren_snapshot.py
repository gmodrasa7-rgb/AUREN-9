#!/usr/bin/env python3
"""Hash-verified, local SQLite snapshot/bootstrap primitives for AUREN-9.

This module never opens a network connection and never overwrites an existing
receiver database. A caller must provide a stable source database identifier.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


FORMAT_VERSION = 1


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]


def _table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    result = {}
    for name in _tables(conn):
        quoted = '"' + name.replace('"', '""') + '"'
        result[name] = int(conn.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0])
    return result


def _max_version(conn: sqlite3.Connection, table: str) -> int | None:
    if table not in _tables(conn):
        return None
    row = conn.execute(f'SELECT MAX(version) FROM "{table}"').fetchone()
    return int(row[0]) if row and row[0] is not None else None


def _aggregate_versions(conn: sqlite3.Connection) -> dict[str, int]:
    if "sync_aggregate_versions" not in _tables(conn):
        return {}
    return {
        f"{row['aggregate_type']}:{row['aggregate_id']}": int(row["last_version"])
        for row in conn.execute(
            "SELECT aggregate_type,aggregate_id,last_version "
            "FROM sync_aggregate_versions ORDER BY aggregate_type,aggregate_id"
        )
    }


def _aggregate_cursors(conn: sqlite3.Connection) -> dict[str, int]:
    if "sync_aggregate_cursors" not in _tables(conn):
        return {}
    return {
        f"{row['consumer_id']}:{row['aggregate_type']}:{row['aggregate_id']}":
            int(row["last_version"])
        for row in conn.execute(
            "SELECT consumer_id,aggregate_type,aggregate_id,last_version "
            "FROM sync_aggregate_cursors "
            "ORDER BY consumer_id,aggregate_type,aggregate_id"
        )
    }


def _publish_new_file(temporary: Path, destination: Path) -> None:
    """Atomically publish without replacing a concurrently-created destination."""
    os.link(temporary, destination)
    temporary.unlink()
    if os.name != "nt":
        directory_fd = os.open(destination.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)


def _inspect(path: Path) -> dict[str, Any]:
    conn = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_key_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        if integrity != "ok" or foreign_key_errors:
            raise ValueError("snapshot failed SQLite integrity or foreign-key checks")
        return {
            "table_row_counts": _table_counts(conn),
            "schema_versions": {
                "core": _max_version(conn, "schema_migrations"),
                "sync": _max_version(conn, "sync_schema_migrations"),
            },
            "aggregate_versions": _aggregate_versions(conn),
            "aggregate_cursors": _aggregate_cursors(conn),
            "integrity_check": integrity,
        }
    finally:
        conn.close()


def create_snapshot(source_db: str | Path, snapshot_path: str | Path, *,
                    source_db_id: str) -> dict[str, Any]:
    """Create a consistent SQLite backup and return its verifiable manifest."""
    source = Path(source_db).resolve()
    destination = Path(snapshot_path).resolve()
    if not isinstance(source_db_id, str) or not source_db_id.strip():
        raise ValueError("source_db_id must be a non-empty stable identifier")
    if not source.is_file():
        raise FileNotFoundError(source)
    if source == destination:
        raise ValueError("snapshot destination must differ from source database")
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        source_conn = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
        target_conn = sqlite3.connect(temporary)
        try:
            source_conn.backup(target_conn)
            target_conn.commit()
        finally:
            target_conn.close()
            source_conn.close()

        inspected = _inspect(temporary)
        digest = _sha256(temporary)
        _publish_new_file(temporary, destination)
        return {
            "format_version": FORMAT_VERSION,
            "source_db_id": source_db_id,
            "created_at": datetime.now(timezone.utc).isoformat(
                timespec="seconds"
            ).replace("+00:00", "Z"),
            "snapshot_sha256": digest,
            **inspected,
        }
    finally:
        if temporary.exists():
            temporary.unlink()


def verify_snapshot(snapshot_path: str | Path,
                    manifest: dict[str, Any]) -> dict[str, Any]:
    """Verify exact bytes and logical SQLite contents against a manifest."""
    path = Path(snapshot_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    if not isinstance(manifest, dict) or manifest.get("format_version") != FORMAT_VERSION:
        raise ValueError("unsupported or invalid snapshot manifest")
    if not manifest.get("source_db_id"):
        raise ValueError("snapshot manifest lacks source_db_id")
    actual_hash = _sha256(path)
    if actual_hash != manifest.get("snapshot_sha256"):
        raise ValueError("snapshot SHA-256 mismatch")
    actual = _inspect(path)
    for key, value in actual.items():
        if manifest.get(key) != value:
            raise ValueError(f"snapshot manifest mismatch: {key}")
    return {
        "verified": True,
        "snapshot_sha256": actual_hash,
        "table_count": len(actual["table_row_counts"]),
        "row_count": sum(actual["table_row_counts"].values()),
        "schema_versions": actual["schema_versions"],
    }


def import_snapshot_atomic(snapshot_path: str | Path, receiver_db: str | Path,
                           manifest: dict[str, Any]) -> dict[str, Any]:
    """Import a verified snapshot into a new receiver path, never overwrite."""
    source = Path(snapshot_path).resolve()
    destination = Path(receiver_db).resolve()
    if source == destination:
        raise ValueError("receiver database must differ from snapshot")
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    verification = verify_snapshot(source, manifest)

    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".bootstrap",
        dir=destination.parent
    )
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        shutil.copyfile(source, temporary)
        with temporary.open("rb") as stream:
            os.fsync(stream.fileno())
        verify_snapshot(temporary, manifest)
        _publish_new_file(temporary, destination)
        return {
            "imported": True,
            "receiver_db": str(destination),
            "snapshot_sha256": verification["snapshot_sha256"],
            "table_count": verification["table_count"],
            "row_count": verification["row_count"],
        }
    finally:
        if temporary.exists():
            temporary.unlink()
