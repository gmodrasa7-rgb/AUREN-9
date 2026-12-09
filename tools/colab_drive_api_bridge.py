#!/usr/bin/env python3
"""Drive API v3 snapshot bridge with resumable upload and independent remote read-back.

This is separate from the mounted-filesystem v1 bridge. It uses the Colab user's
Application Default Credentials and the least-privilege drive.file OAuth scope.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUP_TOOL = ROOT / "tools" / "auren_backup.py"
SCOPES = ["https://www.googleapis.com/auth/drive.file"]
FOLDER_MIME = "application/vnd.google-apps.folder"
ROOT_FOLDER_NAME = "AUREN-9-API"
SNAPSHOTS_FOLDER_NAME = "snapshots"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_backup_tool(*args):
    p = subprocess.run(
        [sys.executable, str(BACKUP_TOOL), *map(str, args)],
        capture_output=True, text=True
    )
    if p.returncode:
        raise RuntimeError(f"auren_backup.py failed ({p.returncode}): {p.stderr[-3000:]}")
    return json.loads(p.stdout)


def build_service():
    try:
        import google.auth
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError(
            "Install google-api-python-client and google-auth in the Colab runtime"
        ) from exc
    credentials, _ = google.auth.default(scopes=SCOPES)
    if not credentials:
        raise RuntimeError("No Colab user credentials; run google.colab.auth.authenticate_user()")
    return build("drive", "v3", credentials=credentials, cache_discovery=False)


def list_files(service, query):
    response = service.files().list(
        q=query, spaces="drive", pageSize=1000,
        fields="files(id,name,mimeType,createdTime,parents),nextPageToken",
        orderBy="createdTime"
    ).execute()
    files = response.get("files", [])
    while response.get("nextPageToken"):
        response = service.files().list(
            q=query, spaces="drive", pageSize=1000,
            pageToken=response["nextPageToken"],
            fields="files(id,name,mimeType,createdTime,parents),nextPageToken",
            orderBy="createdTime"
        ).execute()
        files.extend(response.get("files", []))
    return files


def ensure_folder(service, name, parent_id=None):
    escaped = name.replace("'", "\\'")
    q = f"name = '{escaped}' and mimeType = '{FOLDER_MIME}' and trashed = false"
    if parent_id:
        q += f" and '{parent_id}' in parents"
    matches = list_files(service, q)
    if matches:
        return matches[0]["id"]
    metadata = {"name": name, "mimeType": FOLDER_MIME}
    if parent_id:
        metadata["parents"] = [parent_id]
    created = service.files().create(
        body=metadata, fields="id,name,mimeType"
    ).execute()
    if not created.get("id"):
        raise RuntimeError(f"Drive did not return an ID for folder {name}")
    return created["id"]


def upload_file(service, local_path: Path, name: str, parent_id: str):
    try:
        from googleapiclient.http import MediaFileUpload
    except ImportError as exc:
        raise RuntimeError("google-api-python-client is required for resumable uploads") from exc

    # Retry transient chunk failures on the same resumable session. A 404 means
    # the session expired, so create a fresh session and restart from byte zero.
    for session_attempt in range(2):
        media = MediaFileUpload(
            str(local_path), mimetype="application/octet-stream",
            chunksize=8 * 1024 * 1024, resumable=True
        )
        request = service.files().create(
            body={"name": name, "parents": [parent_id]},
            media_body=media, fields="id,name,size,md5Checksum"
        )
        for retry in range(6):
            try:
                result = None
                while result is None:
                    _, result = request.next_chunk()
                if not result.get("id"):
                    raise RuntimeError("Drive upload returned no file ID for " + name)
                return result
            except Exception as exc:
                status = getattr(getattr(exc, "resp", None), "status", None)
                retryable = status in {429, 500, 502, 503, 504}
                if status == 403:
                    content = getattr(exc, "content", b"")
                    if isinstance(content, bytes):
                        content = content.decode("utf-8", errors="replace")
                    retryable = ("rateLimitExceeded" in str(content) or
                                 "userRateLimitExceeded" in str(content))
                if status == 404 and session_attempt == 0:
                    break
                if not retryable or retry == 5:
                    raise
                time.sleep(min(2 ** retry, 32))
        else:
            raise RuntimeError("resumable upload retries exhausted for " + name)
    raise RuntimeError("Drive resumable upload session expired twice for " + name)


def download_bytes(service, file_id: str) -> bytes:
    # files.get_media maps to GET /drive/v3/files/{fileId}?alt=media.
    return service.files().get_media(fileId=file_id).execute()


def upload_and_verify(service, local_path: Path, name: str, parent_id: str):
    uploaded = upload_file(service, local_path, name, parent_id)
    remote = download_bytes(service, uploaded["id"])
    local_hash = sha256_file(local_path)
    remote_hash = sha256_bytes(remote)
    if local_hash != remote_hash:
        raise RuntimeError(
            f"independent Drive API read-back hash mismatch for {name}: "
            f"local={local_hash} remote={remote_hash}"
        )
    return {
        "id": uploaded["id"], "name": name,
        "size_bytes": len(remote), "sha256": remote_hash,
        "verification": "DRIVE_API_REMOTE_READBACK_SHA256_MATCH"
    }


def backup(db, service):
    db = Path(db).resolve()
    if not db.is_file():
        raise FileNotFoundError(f"database not found: {db}")
    root_id = ensure_folder(service, ROOT_FOLDER_NAME)
    snapshots_id = ensure_folder(service, SNAPSHOTS_FOLDER_NAME, root_id)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot_id = f"{stamp}_{uuid.uuid4().hex[:12]}"
    snapshot_folder_id = ensure_folder(service, snapshot_id, snapshots_id)

    with tempfile.TemporaryDirectory(prefix="auren-drive-api-") as tmp:
        work = Path(tmp)
        local_db = work / "auren.sqlite"
        run_backup_tool("backup", "--db", db, "--out", local_db)
        run_backup_tool("verify", "--backup", local_db)
        local_manifest = Path(str(local_db) + ".manifest.json")

        db_result = upload_and_verify(service, local_db, "auren.sqlite", snapshot_folder_id)
        manifest_result = upload_and_verify(
            service, local_manifest, "auren.sqlite.manifest.json", snapshot_folder_id
        )

        # Verify the exact bytes returned by Drive, not the mounted Drive filesystem.
        remote_db = work / "remote-auren.sqlite"
        remote_manifest = work / "remote-auren.sqlite.manifest.json"
        remote_db.write_bytes(download_bytes(service, db_result["id"]))
        remote_manifest.write_bytes(download_bytes(service, manifest_result["id"]))
        run_backup_tool(
            "verify", "--backup", remote_db, "--manifest", remote_manifest
        )

        marker = {
            "format": "AUREN_DRIVE_API_SNAPSHOT",
            "format_version": 2,
            "snapshot_id": snapshot_id,
            "created_at": now(),
            "database_file_id": db_result["id"],
            "manifest_file_id": manifest_result["id"],
            "database_sha256": db_result["sha256"],
            "manifest_sha256": manifest_result["sha256"],
            "database_size_bytes": db_result["size_bytes"],
            "verification": "DRIVE_API_REMOTE_READBACK_SHA256_AND_SQLITE_INTEGRITY_OK"
        }
        marker_path = work / "COMMITTED.json"
        marker_path.write_text(
            json.dumps(marker, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
            encoding="utf-8"
        )
        marker_result = upload_and_verify(
            service, marker_path, "COMMITTED.json", snapshot_folder_id
        )
        saved_marker = json.loads(download_bytes(service, marker_result["id"]))
        if saved_marker != marker:
            raise RuntimeError("independent Drive API read-back mismatch for COMMITTED.json")

    return {
        "status": "DRIVE_API_BACKUP_REMOTE_READBACK_VERIFIED",
        "snapshot_id": snapshot_id,
        "snapshot_folder_id": snapshot_folder_id,
        "files": [db_result, manifest_result, marker_result],
        "verification": marker["verification"]
    }


def restore(db, service):
    db = Path(db).resolve()
    if db.exists():
        raise FileExistsError(f"restore target exists; refusing overwrite: {db}")
    root_q = (
        f"name = '{ROOT_FOLDER_NAME}' and mimeType = '{FOLDER_MIME}' "
        "and trashed = false"
    )
    roots = list_files(service, root_q)
    if not roots:
        return {"status": "NO_API_SNAPSHOT"}
    snapshots_q = (
        f"name = '{SNAPSHOTS_FOLDER_NAME}' and mimeType = '{FOLDER_MIME}' "
        f"and '{roots[0]['id']}' in parents and trashed = false"
    )
    snapshots_folders = list_files(service, snapshots_q)
    if not snapshots_folders:
        return {"status": "NO_API_SNAPSHOT"}
    folders = list_files(
        service,
        f"mimeType = '{FOLDER_MIME}' and '{snapshots_folders[0]['id']}' in parents "
        "and trashed = false"
    )
    committed = []
    for folder in folders:
        files = list_files(
            service, f"'{folder['id']}' in parents and trashed = false"
        )
        by_name = {item["name"]: item for item in files}
        if "COMMITTED.json" not in by_name:
            continue
        marker = json.loads(download_bytes(service, by_name["COMMITTED.json"]["id"]))
        committed.append((marker.get("created_at", ""), folder, by_name, marker))
    if not committed:
        return {"status": "NO_API_SNAPSHOT"}
    _, folder, by_name, marker = sorted(committed, key=lambda item: item[0])[-1]
    if marker.get("format") != "AUREN_DRIVE_API_SNAPSHOT" or marker.get("format_version") != 2:
        raise RuntimeError("unsupported latest committed API snapshot; refusing fallback")
    db_file = by_name.get("auren.sqlite")
    manifest_file = by_name.get("auren.sqlite.manifest.json")
    if not db_file or not manifest_file:
        raise RuntimeError("latest committed API snapshot is incomplete; refusing fallback")
    if db_file["id"] != marker.get("database_file_id") or manifest_file["id"] != marker.get("manifest_file_id"):
        raise RuntimeError("snapshot file IDs differ from commit marker; refusing fallback")

    with tempfile.TemporaryDirectory(prefix="auren-drive-api-restore-") as tmp:
        work = Path(tmp)
        backup_path = work / "auren.sqlite"
        manifest_path = work / "auren.sqlite.manifest.json"
        db_bytes = download_bytes(service, db_file["id"])
        manifest_bytes = download_bytes(service, manifest_file["id"])
        if sha256_bytes(db_bytes) != marker.get("database_sha256"):
            raise RuntimeError("latest API snapshot database hash mismatch; refusing fallback")
        if sha256_bytes(manifest_bytes) != marker.get("manifest_sha256"):
            raise RuntimeError("latest API snapshot manifest hash mismatch; refusing fallback")
        backup_path.write_bytes(db_bytes)
        manifest_path.write_bytes(manifest_bytes)
        run_backup_tool("verify", "--backup", backup_path, "--manifest", manifest_path)
        db.parent.mkdir(parents=True, exist_ok=True)
        result = run_backup_tool(
            "restore", "--backup", backup_path, "--manifest", manifest_path, "--to", db
        )
    return {
        "status": "DRIVE_API_RESTORE_VERIFIED",
        "snapshot_id": marker["snapshot_id"],
        "target": str(db),
        "restore": result,
        "verification": "DRIVE_API_REMOTE_READBACK_SHA256_AND_SQLITE_INTEGRITY_OK"
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("backup", "restore"):
        command = sub.add_parser(name)
        command.add_argument("--db", required=True)
    args = parser.parse_args()
    # Authenticate in the notebook kernel before launching this CLI.
    # Credentials are read from Colab ADC; no token is written to this repository.
    service = build_service()
    result = backup(args.db, service) if args.cmd == "backup" else restore(args.db, service)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    expected = (
        "DRIVE_API_BACKUP_REMOTE_READBACK_VERIFIED"
        if args.cmd == "backup" else "DRIVE_API_RESTORE_VERIFIED"
    )
    if result["status"] not in {expected, "NO_API_SNAPSHOT"}:
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({
            "status": "FAIL", "error_type": type(exc).__name__, "error": str(exc)
        }, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
