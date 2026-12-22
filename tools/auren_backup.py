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

FORMAT_VERSION = 1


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
    con = open_readonly(path)
    try:
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_keys = [list(row) for row in con.execute("PRAGMA foreign_key_check")]
        schema_version = con.execute("PRAGMA user_version").fetchone()[0]
        return {
            "integrity_check": integrity,
            "foreign_key_violations": foreign_keys,
            "schema_version": schema_version,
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
        checks = inspect_database(temp_name)
        if checks["integrity_check"] != "ok" or checks["foreign_key_violations"]:
            raise RuntimeError("backup validation failed")
        size = os.path.getsize(temp_name)
        digest = sha256_file(temp_name)
        os.link(temp_name, destination)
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


def backup_manifest_path(backup, manifest_path=None):
    return Path(manifest_path) if manifest_path else Path(str(backup) + ".manifest.json")


def verify_backup(backup, manifest_path=None, public_key_path=None):
    if public_key_path is None:
        raise ValueError("trusted Ed25519 public key is required")
    verify_manifest_signature(backup_manifest_path(backup, manifest_path), public_key_path)
    if public_key_path is None:
        raise ValueError("trusted Ed25519 public key is required")
    verify_manifest_signature(backup_manifest_path(backup, manifest_path), public_key_path)
    backup = Path(backup)
    manifest_path = backup_manifest_path(backup, manifest_path)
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
    if checks["integrity_check"] != "ok" or checks["foreign_key_violations"]:
        raise RuntimeError("SQLite integrity or foreign-key check failed")
    for key in ("integrity_check", "foreign_key_violations", "schema_version"):
        if checks[key] != manifest.get(key):
            raise ValueError(f"manifest metadata mismatch: {key}")
    return {"status": "VERIFIED", "backup": str(backup), "size_bytes": size, "sha256": digest, **checks}


def restore_backup(backup, target, manifest_path=None, public_key_path=None):
    backup, target = Path(backup), Path(target)
    if target.exists():
        raise FileExistsError(f"refusing to overwrite restore target: {target}")
    verification = verify_backup(backup, manifest_path, public_key_path)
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
        checks = inspect_database(temp_name)
        if checks["integrity_check"] != "ok" or checks["foreign_key_violations"]:
            raise RuntimeError("restored database validation failed")
        os.link(temp_name, target)
        return {
            "status": "RESTORED_AND_VERIFIED",
            "target": str(target),
            "target_size_bytes": target.stat().st_size,
            "target_sha256": sha256_file(target),
            "source_backup_sha256": verification["sha256"],
            **checks,
        }
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)



def _load_crypto():
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
    except ImportError as exc:
        raise RuntimeError("Ed25519 support requires: python -m pip install -r requirements.txt") from exc
    return serialization, Ed25519PrivateKey, Ed25519PublicKey


def _assert_private_key_outside_repo(path):
    path = Path(path).resolve()
    repo_root = Path(__file__).resolve().parents[1]
    try:
        path.relative_to(repo_root)
    except ValueError:
        return
    raise ValueError("private key must be stored outside the repository")


def _write_new_file(path, data, mode=0o600):
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".auren-key-", dir=str(path.parent))
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp_name, path)
        if hasattr(os, "chmod"):
            os.chmod(path, mode)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def generate_ed25519_keypair(private_key_path, public_key_path):
    serialization, PrivateKey, _ = _load_crypto()
    private_path, public_path = Path(private_key_path), Path(public_key_path)
    _assert_private_key_outside_repo(private_path)
    if private_path.resolve() == public_path.resolve():
        raise ValueError("private and public key paths must differ")
    if private_path.exists() or public_path.exists():
        raise FileExistsError("refusing to overwrite an existing key")
    key = PrivateKey.generate()
    private_bytes = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_bytes = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    _write_new_file(private_path, private_bytes, 0o600)
    try:
        _write_new_file(public_path, public_bytes, 0o644)
    except BaseException:
        try:
            private_path.unlink()
        except OSError:
            pass
        raise
    return {"status": "KEYPAIR_CREATED", "private_key": str(private_path), "public_key": str(public_path),
            "private_key_mode": "0600", "algorithm": "Ed25519"}


def sign_manifest(manifest_path, private_key_path, signature_path=None):
    serialization, _, _ = _load_crypto()
    manifest_path, private_key_path = Path(manifest_path), Path(private_key_path)
    signature_path = Path(signature_path) if signature_path else Path(str(manifest_path) + ".sig")
    _assert_private_key_outside_repo(private_key_path)
    if not manifest_path.is_file() or not private_key_path.is_file():
        raise FileNotFoundError("manifest or private key is missing")
    if os.name == "posix" and (private_key_path.stat().st_mode & 0o077):
        raise PermissionError("private key permissions must be 0600 or stricter")
    key = serialization.load_pem_private_key(private_key_path.read_bytes(), password=None)
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("private key is not Ed25519")
    payload = manifest_path.read_bytes()
    signature = key.sign(payload)
    _write_new_file(signature_path, signature, 0o644)
    return {"status": "SIGNED", "algorithm": "Ed25519", "manifest": str(manifest_path),
            "signature": str(signature_path), "signature_bytes": len(signature),
            "manifest_sha256": hashlib.sha256(payload).hexdigest()}


def verify_manifest_signature(manifest_path, public_key_path, signature_path=None):
    serialization, _, PublicKey = _load_crypto()
    manifest_path, public_key_path = Path(manifest_path), Path(public_key_path)
    signature_path = Path(signature_path) if signature_path else Path(str(manifest_path) + ".sig")
    if not manifest_path.is_file() or not public_key_path.is_file() or not signature_path.is_file():
        raise FileNotFoundError("manifest, public key, or signature is missing")
    key = serialization.load_pem_public_key(public_key_path.read_bytes())
    if not isinstance(key, PublicKey):
        raise ValueError("public key is not Ed25519")
    payload, signature = manifest_path.read_bytes(), signature_path.read_bytes()
    if len(signature) != 64:
        raise ValueError("Ed25519 signature must be exactly 64 bytes")
    key.verify(signature, payload)
    return {"status": "SIGNATURE_VERIFIED", "algorithm": "Ed25519", "manifest": str(manifest_path),
            "signature": str(signature_path), "manifest_sha256": hashlib.sha256(payload).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    backup = commands.add_parser("backup")
    backup.add_argument("--db", required=True)
    backup.add_argument("--out", required=True)
    backup.add_argument("--private-key", required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--backup", required=True)
    verify.add_argument("--manifest")
    verify.add_argument("--public-key", required=True)
    restore = commands.add_parser("restore")
    restore.add_argument("--backup", required=True)
    restore.add_argument("--manifest")
    restore.add_argument("--public-key", required=True)
    restore.add_argument("--to", required=True)
    keygen = commands.add_parser("keygen", help="create an Ed25519 keypair outside the repository")
    keygen.add_argument("--private-key", required=True)
    keygen.add_argument("--public-key", required=True)
    sign = commands.add_parser("sign", help="sign a detached backup manifest")
    sign.add_argument("--manifest", required=True)
    sign.add_argument("--private-key", required=True)
    sign.add_argument("--signature")
    verify_sig = commands.add_parser("verify-signature", help="verify a detached manifest signature")
    verify_sig.add_argument("--manifest", required=True)
    verify_sig.add_argument("--public-key", required=True)
    verify_sig.add_argument("--signature")
    args = parser.parse_args()
    if args.command == "backup":
        result = create_backup(args.db, args.out)
        result["signature"] = sign_manifest(Path(str(args.out) + ".manifest.json"), args.private_key)
    elif args.command == "verify":
        result = verify_backup(args.backup, args.manifest, args.public_key)
    elif args.command == "restore":
        result = restore_backup(args.backup, args.to, args.manifest, args.public_key)
    elif args.command == "keygen":
        result = generate_ed25519_keypair(args.private_key, args.public_key)
    elif args.command == "sign":
        result = sign_manifest(args.manifest, args.private_key, args.signature)
    else:
        result = verify_manifest_signature(args.manifest, args.public_key, args.signature)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"status": "FAIL", "error_type": type(exc).__name__, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
