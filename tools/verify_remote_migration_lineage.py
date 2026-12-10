#!/usr/bin/env python3
"""Read-only GitHub API verification of recorded AUREN migration identities.

Checks the source PR's current head/base, commit object existence, and the
recorded file blob SHA. Requires a read-only GITHUB_TOKEN in CI.
Never opens a database or executes SQL.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

try:
    from .validate_migration_lineage import audit_registry
except ImportError:
    from validate_migration_lineage import audit_registry

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "database" / "migration_lineage.v2.json"
REPOSITORY_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")


class RemoteVerificationError(RuntimeError):
    pass


def _get_json(url: str, token: str, opener=None) -> dict:
    if not token:
        raise RemoteVerificationError("GITHUB_TOKEN_MISSING")
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "AUREN-9-migration-lineage-verifier",
        },
        method="GET",
    )
    open_url = opener or urllib.request.urlopen
    try:
        response = open_url(request, timeout=20)
        with response:
            payload = response.read()
    except urllib.error.HTTPError as exc:
        raise RemoteVerificationError("GITHUB_API_HTTP_" + str(exc.code)) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise RemoteVerificationError("GITHUB_API_NETWORK_ERROR") from None
    try:
        value = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RemoteVerificationError("GITHUB_API_INVALID_JSON") from None
    if not isinstance(value, dict):
        raise RemoteVerificationError("GITHUB_API_RESPONSE_NOT_OBJECT")
    return value


def verify_remote_registry(data: dict, repository: str, token: str, opener=None) -> dict:
    errors = audit_registry(data, ROOT)
    if errors:
        return {
            "status": "FAIL",
            "errors": ["STATIC_REGISTRY_INVALID:" + item for item in errors],
            "candidate_count": len(data.get("candidates", [])) if isinstance(data, dict) else 0,
            "remote_verified_candidate_count": 0,
            "database_opened": False,
            "sql_executed": False,
        }
    if not isinstance(repository, str) or not REPOSITORY_RE.fullmatch(repository):
        return {"status": "FAIL", "errors": ["REPOSITORY_INVALID"],
                "candidate_count": len(data["candidates"]),
                "remote_verified_candidate_count": 0,
                "database_opened": False, "sql_executed": False}
    if not token:
        return {"status": "FAIL", "errors": ["GITHUB_TOKEN_MISSING"],
                "candidate_count": len(data["candidates"]),
                "remote_verified_candidate_count": 0,
                "database_opened": False, "sql_executed": False}

    api = "https://api.github.com/repos/" + repository
    errors = []
    verified = 0

    def get(url: str, label: str):
        try:
            return _get_json(url, token, opener)
        except RemoteVerificationError as exc:
            errors.append(label + ":" + str(exc))
            return None

    def check_commit(sha: str, label: str) -> bool:
        if not isinstance(sha, str) or not HEX40.fullmatch(sha):
            errors.append(label + ":COMMIT_SHA_INVALID")
            return False
        result = get(api + "/commits/" + sha, label + ":COMMIT")
        if result is None:
            return False
        if result.get("sha") != sha:
            errors.append(label + ":COMMIT_SHA_MISMATCH")
            return False
        return True

    def check_blob(ref: str, path: str, expected: str, label: str) -> bool:
        encoded_path = urllib.parse.quote(path, safe="/")
        query = urllib.parse.urlencode({"ref": ref})
        result = get(api + "/contents/" + encoded_path + "?" + query, label + ":BLOB")
        if result is None:
            return False
        if result.get("type") != "file":
            errors.append(label + ":REMOTE_PATH_NOT_FILE")
            return False
        if result.get("sha") != expected:
            errors.append(label + ":BLOB_SHA_MISMATCH")
            return False
        return True

    baseline = data["baseline"]
    baseline_ok = check_commit(baseline["commit"], "BASELINE")
    baseline_ok = check_blob(
        baseline["commit"], baseline["schema_file"],
        baseline["schema_git_blob_sha1"], "BASELINE"
    ) and baseline_ok

    for item in data["candidates"]:
        pr = item["source_pr"]
        label = "PR" + str(pr)
        pr_data = get(api + "/pulls/" + str(pr), label + ":PULL_REQUEST")
        if pr_data is None:
            continue
        head = pr_data.get("head") if isinstance(pr_data.get("head"), dict) else {}
        base = pr_data.get("base") if isinstance(pr_data.get("base"), dict) else {}
        head_repo = head.get("repo") if isinstance(head.get("repo"), dict) else {}
        identity_ok = True
        if head.get("sha") != item["head"]:
            errors.append(label + ":RECORDED_HEAD_DIFFERS_FROM_CURRENT_PR_HEAD")
            identity_ok = False
        if base.get("sha") != item["base"]:
            errors.append(label + ":RECORDED_BASE_DIFFERS_FROM_CURRENT_PR_BASE")
            identity_ok = False
        if head_repo.get("full_name") != repository:
            errors.append(label + ":HEAD_REPOSITORY_MISMATCH")
            identity_ok = False

        commit_ok = check_commit(item["head"], label + ":HEAD")
        base_ok = check_commit(item["base"], label + ":BASE")
        blob_ok = check_blob(item["head"], item["path"], item["git_blob_sha1"], label)
        if identity_ok and commit_ok and base_ok and blob_ok:
            verified += 1

    status = "PASS_REMOTE_IDENTITIES" if baseline_ok and not errors and verified == len(data["candidates"]) else "FAIL"
    return {
        "status": status,
        "repository": repository,
        "candidate_count": len(data["candidates"]),
        "remote_verified_candidate_count": verified,
        "baseline_commit_and_blob": "REMOTE_VERIFIED" if baseline_ok else "FAILED",
        "errors": errors,
        "database_opened": False,
        "sql_executed": False,
        "migration_applied": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY", ""))
    args = parser.parse_args()
    try:
        data = json.loads(args.registry.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "FAIL", "errors": ["REGISTRY_READ_ERROR:" + type(exc).__name__]}))
        return 2
    result = verify_remote_registry(data, args.repository, os.environ.get("GITHUB_TOKEN", ""))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS_REMOTE_IDENTITIES" else 1


if __name__ == "__main__":
    raise SystemExit(main())
