#!/usr/bin/env python3
"""Create and verify consistent SQLite backups; restore only into a new path."""
import argparse
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

FORMAT_VERSION = 2


def fsync_file(path):
    with open(path, "rb") as stream:
        os.fsync(stream.fileno())


def fsync_directory(path):
    # Directory fsync is supported on POSIX; some platforms reject it.
    try:
        descriptor = os.open(str(path), os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    except OSError:
        pass

try:
    from .auren_db import preflight_schema_history
except ImportError:  # direct script execution
    from auren_db import preflight_schema_history


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def open_readonly(path):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True)


def inspect_database(path):
    # Backups are also useful for legacy SQLite files. Preserve their explicit
    # unversioned status, but reject a present, conflicting AUREN ledger.
    try:
        schema_history = preflight_schema_history(path)
    except SystemExit as exc:
        if "SCHEMA_HISTORY_UNKNOWN" not in str(exc):
            raise
        schema_history = {"status": "UNVERSIONED", "versions": []}
    con = open_readonly(path)
    try:
        integrity_rows = [row[0] for row in con.execute("PRAGMA integrity_check")]
        foreign_keys = [list(row) for row in con.execute("PRAGMA foreign_key_check")]
        schema_version = con.execute("PRAGMA user_version").fetchone()[0]
        if integrity_rows != ["ok"]:
            raise RuntimeError("SQLite integrity_check failed: " + repr(integrity_rows[:10]))
        if foreign_keys:
            raise RuntimeError("SQLite foreign_key_check failed: " + repr(foreign_keys[:10]))
        return {
            "integrity_check": "ok",
            "foreign_key_violations": [],
            "schema_version": schema_version,
            "schema_history": schema_history,
            "sqlite_version": sqlite3.sqlite_version,
        }
    finally:
        con.close()


def atomic_json(path, payload):
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".auren-manifest-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp_name, path)
        fsync_directory(path.parent)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def create_backup(source, destination):
    source, destination = Path(source), Path(destination)
    if not source.is_file():
        raise FileNotFoundError(f"source database not found: {source}")
    manifest_path = Path(str(destination) + ".manifest.json")
    if destination.exists() or manifest_path.exists():
        raise FileExistsError("backup or manifest already exists; refusing overwrite")
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".auren-backup-", suffix=".sqlite", dir=str(destination.parent))
    os.close(fd)
    os.unlink(temp_name)
    try:
        src = sqlite3.connect(str(source))
        dst = sqlite3.connect(temp_name)
        try:
            src.backup(dst, pages=256, sleep=0.1)
            dst.commit()
        finally:
            dst.close()
            src.close()
        fsync_file(temp_name)
        checks = inspect_database(temp_name)
        if checks["integrity_check"] != "ok" or checks["foreign_key_violations"]:
            raise RuntimeError("backup validation failed")
        size = os.path.getsize(temp_name)
        digest = sha256_file(temp_name)
        os.link(temp_name, destination)
        fsync_directory(destination.parent)
        try:
            manifest = {
                "format": "AUREN_SQLITE_BACKUP",
                "format_version": FORMAT_VERSION,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "source_filename": source.name,
                "backup_filename": destination.name,
                "backup_size_bytes": size,
                "backup_sha256": digest,
                **checks,
            }
            atomic_json(manifest_path, manifest)
        except BaseException:
            # Do not leave a seemingly completed backup without its manifest
            # when manifest publication fails. A hard process/power loss in
            # this tiny two-file publication window still requires manual
            # quarantine; the verifier will reject the incomplete pair.
            try:
                destination.unlink()
            except OSError:
                # Preserve the original publication error; a leftover file
                # will be rejected by verify_backup because its manifest is absent.
                pass
            raise
        return manifest
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def verify_backup(backup, manifest_path=None):
    backup = Path(backup)
    manifest_path = Path(manifest_path) if manifest_path else Path(str(backup) + ".manifest.json")
    if not backup.is_file() or not manifest_path.is_file():
        raise FileNotFoundError("backup file or manifest is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("format") != "AUREN_SQLITE_BACKUP" or manifest.get("format_version") != FORMAT_VERSION:
        raise ValueError("unsupported backup manifest")
    if manifest.get("backup_filename") != backup.name:
        raise ValueError("manifest backup filename does not match")
    size = backup.stat().st_size
    digest = sha256_file(backup)
    if size != manifest.get("backup_size_bytes") or digest != manifest.get("backup_sha256"):
        raise ValueError("backup size or SHA-256 mismatch")
    checks = inspect_database(backup)
    for key in ("integrity_check", "foreign_key_violations", "schema_version", "schema_history"):
        if checks[key] != manifest.get(key):
            raise ValueError(f"manifest metadata mismatch: {key}")
    return {"status": "VERIFIED", "backup": str(backup), "size_bytes": size, "sha256": digest, **checks}


def restore_backup(backup, target, manifest_path=None):
    backup, target = Path(backup), Path(target)
    if target.exists():
        raise FileExistsError(f"refusing to overwrite restore target: {target}")
    verification = verify_backup(backup, manifest_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".auren-restore-", suffix=".sqlite", dir=str(target.parent))
    os.close(fd)
    os.unlink(temp_name)
    try:
        src = sqlite3.connect(str(backup))
        dst = sqlite3.connect(temp_name)
        try:
            src.backup(dst, pages=256, sleep=0.1)
            dst.commit()
        finally:
            dst.close()
            src.close()
        fsync_file(temp_name)
        checks = inspect_database(temp_name)
        restored_digest = sha256_file(temp_name)
        if restored_digest != verification["sha256"]:
            raise RuntimeError("restored snapshot SHA-256 differs from verified backup")
        os.link(temp_name, target)
        fsync_directory(target.parent)
        return {
            "status": "RESTORED_AND_VERIFIED",
            "target": str(target),
            "target_size_bytes": target.stat().st_size,
            "target_sha256": sha256_file(target),
            "source_backup_sha256": verification["sha256"],
            "digest_match": sha256_file(target) == verification["sha256"],
            **checks,
        }
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    backup = commands.add_parser("backup")
    backup.add_argument("--db", required=True)
    backup.add_argument("--out", required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--backup", required=True)
    verify.add_argument("--manifest")
    restore = commands.add_parser("restore")
    restore.add_argument("--backup", required=True)
    restore.add_argument("--manifest")
    restore.add_argument("--to", required=True)
    args = parser.parse_args()
    if args.command == "backup":
        result = create_backup(args.db, args.out)
    elif args.command == "verify":
        result = verify_backup(args.backup, args.manifest)
    else:
        result = restore_backup(args.backup, args.to, args.manifest)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"status": "FAIL", "error_type": type(exc).__name__, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
