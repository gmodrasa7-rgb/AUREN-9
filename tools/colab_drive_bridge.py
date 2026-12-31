#!/usr/bin/env python3
"""Immutable, read-back-verified SQLite snapshots for a mounted Google Drive folder."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BACKUP_TOOL=ROOT/"tools"/"auren_backup.py"

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")

def sha256(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def write_new(path, data):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())

def run_backup_tool(*args):
    p=subprocess.run([sys.executable,str(BACKUP_TOOL),*map(str,args)],capture_output=True,text=True)
    if p.returncode:
        raise RuntimeError(f"auren_backup.py failed ({p.returncode}): {p.stderr[-3000:]}")
    return json.loads(p.stdout)

def backup(db,drive_root,private_key,public_key):
    db=Path(db).resolve(); root=Path(drive_root)
    if not db.is_file(): raise FileNotFoundError(f"database not found: {db}")
    snapshots=root/"snapshots"; snapshots.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    sid=f"{stamp}_{uuid.uuid4().hex[:12]}"
    temp=Path(tempfile.mkdtemp(prefix="auren-drive-backup-"))
    try:
        local_db=temp/"auren.sqlite"
        run_backup_tool("backup","--db",db,"--out",local_db,"--private-key",private_key)
        run_backup_tool("verify","--backup",local_db,"--public-key",public_key)
        local_manifest=Path(str(local_db)+".manifest.json")
        local_signature=Path(str(local_manifest)+".sig")
        target=snapshots/sid
        target.mkdir(parents=False,exist_ok=False)
        remote_db=target/"auren.sqlite"
        remote_manifest=target/"auren.sqlite.manifest.json"
        remote_signature=target/"auren.sqlite.manifest.json.sig"
        shutil.copyfile(local_db,remote_db)
        shutil.copyfile(local_manifest,remote_manifest)
        shutil.copyfile(local_signature,remote_signature)
        # Re-read from the mounted Drive path; never mark the snapshot committed before both hashes and SQLite checks pass.
        verify=run_backup_tool("verify","--backup",remote_db,"--manifest",remote_manifest,"--public-key",public_key)
        marker={
            "format":"AUREN_DRIVE_SNAPSHOT",
            "format_version":1,
            "snapshot_id":sid,
            "created_at":now(),
            "database_sha256":sha256(remote_db),
            "manifest_sha256":sha256(remote_manifest),
            "signature_sha256":sha256(remote_signature),
            "database_size_bytes":remote_db.stat().st_size,
            "verification":verify,
            "readback_scope":"mounted_drive_filesystem_readback_not_independent_drive_api_readback"
        }
        write_new(target/"COMMITTED.json",(json.dumps(marker,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode("utf-8"))
        # Final read-back of the commit marker and data files.
        saved=json.loads((target/"COMMITTED.json").read_text(encoding="utf-8"))
        if saved!=marker or sha256(remote_db)!=marker["database_sha256"] or sha256(remote_manifest)!=marker["manifest_sha256"] or sha256(remote_signature)!=marker["signature_sha256"]:
            raise RuntimeError("Drive snapshot final read-back mismatch")
        run_backup_tool("verify","--backup",remote_db,"--manifest",remote_manifest,"--public-key",public_key)
        return {"status":"BACKUP_READBACK_VERIFIED","snapshot_id":sid,"snapshot_path":str(target),"database_sha256":marker["database_sha256"],"database_size_bytes":marker["database_size_bytes"],"readback_scope":marker["readback_scope"]}
    finally:
        shutil.rmtree(temp,ignore_errors=True)

def restore(db,drive_root,public_key):
    db=Path(db).resolve(); root=Path(drive_root)
    if db.exists(): raise FileExistsError(f"restore target already exists; refusing overwrite: {db}")
    snapshots=root/"snapshots"
    committed=[]
    if snapshots.is_dir():
        for folder in snapshots.iterdir():
            marker=folder/"COMMITTED.json"
            if folder.is_dir() and marker.is_file():
                try:
                    meta=json.loads(marker.read_text(encoding="utf-8"))
                    committed.append((meta.get("created_at",""),folder,meta))
                except Exception as e:
                    raise RuntimeError(f"unreadable commit marker; refusing silent fallback: {marker}: {e}")
    if not committed:
        return {"status":"NO_SNAPSHOT","drive_root":str(root)}
    _,folder,meta=sorted(committed,key=lambda x:x[0])[-1]
    if meta.get("format")!="AUREN_DRIVE_SNAPSHOT" or meta.get("format_version")!=1:
        raise ValueError("unsupported Drive snapshot marker")
    backup=folder/"auren.sqlite"; manifest=folder/"auren.sqlite.manifest.json"; signature=folder/"auren.sqlite.manifest.json.sig"
    if not backup.is_file() or not manifest.is_file() or not signature.is_file(): raise RuntimeError("latest committed snapshot is incomplete")
    if sha256(backup)!=meta.get("database_sha256") or sha256(manifest)!=meta.get("manifest_sha256") or sha256(signature)!=meta.get("signature_sha256"):
        raise RuntimeError("latest committed snapshot hash mismatch; refusing fallback or overwrite")
    run_backup_tool("verify","--backup",backup,"--manifest",manifest,"--public-key",public_key)
    db.parent.mkdir(parents=True,exist_ok=True)
    result=run_backup_tool("restore","--backup",backup,"--manifest",manifest,"--to",db,"--public-key",public_key)
    return {"status":"RESTORED_AND_VERIFIED","snapshot_id":meta["snapshot_id"],"target":str(db),"restore":result,"readback_scope":"local_restored_database_integrity_and_hash_verified"}

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest="cmd",required=True)
    b=sub.add_parser("backup"); b.add_argument("--db",required=True); b.add_argument("--drive-root",required=True); b.add_argument("--private-key",required=True); b.add_argument("--public-key",required=True)
    r=sub.add_parser("restore"); r.add_argument("--db",required=True); r.add_argument("--drive-root",required=True); r.add_argument("--public-key",required=True)
    a=p.parse_args()
    result=backup(a.db,a.drive_root,a.private_key,a.public_key) if a.cmd=="backup" else restore(a.db,a.drive_root,a.public_key)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if result["status"] not in {"BACKUP_READBACK_VERIFIED","RESTORED_AND_VERIFIED","NO_SNAPSHOT"}: raise SystemExit(1)

if __name__=="__main__":
    try: main()
    except Exception as e:
        print(json.dumps({"status":"FAIL","error_type":type(e).__name__,"error":str(e)},ensure_ascii=False),file=sys.stderr)
        raise SystemExit(1)
