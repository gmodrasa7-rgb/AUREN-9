"""Command-line bootstrap entry point for an AUREN host runtime.

Run from the repository root:
  AUREN_MANIFEST_SHA256=<trusted-sha> python -m tools.auren_session_start

The manifest digest must come from deployment configuration outside the
manifest itself. The SQLite path must be on durable host storage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from tools.auren_github_snapshot import collect_github_snapshot
from tools.auren_session_bootstrap import SessionLedger


def load_pinned_manifest(path: str | Path, expected_sha256: str | None) -> dict:
    if not expected_sha256 or len(expected_sha256) != 64:
        raise RuntimeError("AUREN_MANIFEST_SHA256 must be supplied by trusted host configuration")
    raw = Path(path).read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if actual.lower() != expected_sha256.lower():
        raise RuntimeError("manifest digest mismatch; bootstrap blocked")
    manifest = json.loads(raw.decode("utf-8"))
    if not isinstance(manifest, dict):
        raise RuntimeError("manifest must contain a JSON object")
    return manifest


def run_bootstrap(
    *,
    manifest_path: str | Path,
    database_path: str | Path,
    expected_manifest_sha256: str | None,
    session_id: str,
    at: str,
    token: str | None = None,
    get_json: Callable | None = None,
) -> dict:
    manifest = load_pinned_manifest(manifest_path, expected_manifest_sha256)
    snapshot = collect_github_snapshot(manifest, token=token, get_json=get_json)
    ledger = SessionLedger(database_path)
    return ledger.start(session_id=session_id, manifest=manifest,
                        snapshot=snapshot, at=at)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fail-closed AUREN session bootstrap")
    parser.add_argument("--manifest", default="state/session_manifest.json")
    parser.add_argument("--database", default=os.environ.get(
        "AUREN_SESSION_DB", ".auren/session_ledger.sqlite3"))
    args = parser.parse_args(argv)
    session_id = os.environ.get("AUREN_SESSION_ID") or str(uuid.uuid4())
    at = datetime.now(timezone.utc).isoformat()
    try:
        result = run_bootstrap(
            manifest_path=args.manifest,
            database_path=args.database,
            expected_manifest_sha256=os.environ.get("AUREN_MANIFEST_SHA256"),
            session_id=session_id,
            at=at,
            token=os.environ.get("GITHUB_TOKEN"),
        )
    except Exception as exc:
        # Keep output concise; never print environment variables or credentials.
        print(json.dumps({"status": "BLOCKED", "error": type(exc).__name__,
                          "message": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result.get("status") == "READY" else 2


if __name__ == "__main__":
    sys.exit(main())
