#!/usr/bin/env python3
"""Read-only GitHub API verification of recorded migration source identities."""
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from tools.validate_migration_lineage import audit_registry, DEFAULT_REGISTRY

API = "https://api.github.com"
HEX40 = re.compile(r"^[0-9a-f]{40}$")
MAX_RESPONSE_BYTES = 1_000_000


class VerificationError(RuntimeError):
    pass


def api_json(url, token, opener=urlopen):
    if not isinstance(token, str) or not token:
        raise VerificationError("GITHUB_TOKEN_MISSING")
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "AUREN-migration-lineage-verifier",
    })
    try:
        with opener(request, timeout=15) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except (HTTPError, URLError, TimeoutError) as exc:
        raise VerificationError("GITHUB_API_REQUEST_FAILED:" + type(exc).__name__) from exc
    if len(raw) > MAX_RESPONSE_BYTES:
        raise VerificationError("GITHUB_API_RESPONSE_TOO_LARGE")
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise VerificationError("GITHUB_API_INVALID_JSON") from exc
    if not isinstance(value, dict):
        raise VerificationError("GITHUB_API_RESPONSE_NOT_OBJECT")
    return value


def verify_candidate(repository, candidate, token, fetcher=api_json):
    pr_number = candidate.get("source_pr")
    head = candidate.get("head")
    branch = candidate.get("branch")
    path = candidate.get("path")
    expected_blob = candidate.get("git_blob_sha1")
    if not isinstance(pr_number, int) or isinstance(pr_number, bool) or pr_number < 1:
        raise VerificationError("CANDIDATE_PR_INVALID")
    if not isinstance(head, str) or not HEX40.fullmatch(head):
        raise VerificationError("CANDIDATE_HEAD_INVALID")
    if not isinstance(expected_blob, str) or not HEX40.fullmatch(expected_blob):
        raise VerificationError("CANDIDATE_BLOB_INVALID")
    if not isinstance(branch, str) or not branch:
        raise VerificationError("CANDIDATE_BRANCH_INVALID")
    if not isinstance(path, str) or not path or path.startswith("/") or ".." in Path(path).parts:
        raise VerificationError("CANDIDATE_PATH_UNSAFE")

    prefix = f"{API}/repos/{repository}"
    pr = fetcher(f"{prefix}/pulls/{pr_number}", token)
    pr_head = pr.get("head") if isinstance(pr, dict) else None
    if not isinstance(pr_head, dict):
        raise VerificationError("PR_HEAD_MISSING")
    if pr_head.get("sha") != head:
        raise VerificationError("PR_HEAD_MISMATCH")
    if pr_head.get("ref") != branch:
        raise VerificationError("PR_BRANCH_MISMATCH")
    head_repo = pr_head.get("repo")
    if isinstance(head_repo, dict) and head_repo.get("full_name") not in (None, repository):
        raise VerificationError("PR_HEAD_REPOSITORY_MISMATCH")

    commit = fetcher(f"{prefix}/commits/{head}", token)
    if commit.get("sha") != head:
        raise VerificationError("RECORDED_COMMIT_SHA_MISMATCH")

    encoded_path = quote(path, safe="/")
    content = fetcher(f"{prefix}/contents/{encoded_path}?ref={head}", token)
    if content.get("type") != "file" or content.get("sha") != expected_blob:
        raise VerificationError("RECORDED_FILE_BLOB_MISMATCH")

    base = pr.get("base") if isinstance(pr, dict) else None
    return {
        "source_pr": pr_number,
        "branch": branch,
        "head_sha": head,
        "path": path,
        "blob_sha": expected_blob,
        "pr_head_matches": True,
        "commit_exists": True,
        "file_blob_matches": True,
        "current_base_sha": base.get("sha") if isinstance(base, dict) else None,
        "status": "REMOTE_VERIFIED",
    }


def verify_registry(repository, registry, token, fetcher=api_json):
    static_errors = audit_registry(registry)
    if static_errors:
        return {"status": "FAIL", "static_errors": static_errors, "candidates": []}
    results = []
    for candidate in registry["candidates"]:
        try:
            results.append(verify_candidate(repository, candidate, token, fetcher))
        except Exception as exc:
            results.append({
                "source_pr": candidate.get("source_pr") if isinstance(candidate, dict) else None,
                "status": "FAIL",
                "error": str(exc),
            })
    passed = all(item.get("status") == "REMOTE_VERIFIED" for item in results)
    return {
        "status": "PASS_REMOTE_READBACK" if passed else "FAIL",
        "repository": repository,
        "candidate_count": len(results),
        "verified_count": sum(item.get("status") == "REMOTE_VERIFIED" for item in results),
        "candidates": results,
        "sql_executed": False,
        "database_opened": False,
        "write_requests_sent": False,
    }


def main():
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not re.fullmatch(r"[^/]+/[^/]+", repository):
        print(json.dumps({"status": "FAIL", "error": "GITHUB_REPOSITORY_INVALID"}, indent=2))
        raise SystemExit(2)
    if not token:
        print(json.dumps({"status": "FAIL", "error": "GITHUB_TOKEN_MISSING"}, indent=2))
        raise SystemExit(2)
    try:
        registry = json.loads(Path(DEFAULT_REGISTRY).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "FAIL", "error": "REGISTRY_READ_ERROR:" + type(exc).__name__}, indent=2))
        raise SystemExit(2)
    result = verify_registry(repository, registry, token)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["status"] == "PASS_REMOTE_READBACK" else 1)


if __name__ == "__main__":
    main()
