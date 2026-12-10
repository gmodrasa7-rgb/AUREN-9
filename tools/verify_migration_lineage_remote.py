#!/usr/bin/env python3
"""Read-only GitHub API verification of recorded AUREN migration identities."""
import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from tools.validate_migration_lineage import audit_registry, DEFAULT_REGISTRY

API = "https://api.github.com"
HEX40 = re.compile(r"^[0-9a-f]{40}$")
REPOSITORY_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
MAX_RESPONSE_BYTES = 1_000_000


class VerificationError(RuntimeError):
    pass


def api_json(url, token, opener=None):
    if not isinstance(token, str) or not token:
        raise VerificationError("GITHUB_TOKEN_MISSING")
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "AUREN-migration-lineage-verifier",
    }, method="GET")
    try:
        with (opener or urlopen)(request, timeout=15) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        raise VerificationError("GITHUB_API_HTTP_" + str(exc.code)) from None
    except (URLError, TimeoutError, OSError):
        raise VerificationError("GITHUB_API_NETWORK_ERROR") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise VerificationError("GITHUB_API_RESPONSE_TOO_LARGE")
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise VerificationError("GITHUB_API_INVALID_JSON") from None
    if not isinstance(value, dict):
        raise VerificationError("GITHUB_API_RESPONSE_NOT_OBJECT")
    return value


def _verify_commit(prefix, sha, token, fetcher, label):
    if not isinstance(sha, str) or not HEX40.fullmatch(sha):
        raise VerificationError(label + "_COMMIT_SHA_INVALID")
    result = fetcher(prefix + "/commits/" + sha, token)
    if result.get("sha") != sha:
        raise VerificationError(label + "_COMMIT_SHA_MISMATCH")
    return True


def _verify_blob(prefix, ref, path, expected, token, fetcher, label):
    if not isinstance(path, str) or not path or path.startswith("/") or ".." in Path(path).parts:
        raise VerificationError(label + "_PATH_UNSAFE")
    if not isinstance(expected, str) or not HEX40.fullmatch(expected):
        raise VerificationError(label + "_BLOB_SHA_INVALID")
    url = prefix + "/contents/" + quote(path, safe="/") + "?ref=" + quote(ref, safe="")
    result = fetcher(url, token)
    if result.get("type") != "file":
        raise VerificationError(label + "_REMOTE_PATH_NOT_FILE")
    if result.get("sha") != expected:
        raise VerificationError(label + "_BLOB_SHA_MISMATCH")
    return True


def verify_candidate(repository, candidate, token, fetcher=api_json):
    pr_number = candidate.get("source_pr")
    head = candidate.get("head")
    base_sha = candidate.get("base")
    branch = candidate.get("branch")
    path = candidate.get("path")
    expected_blob = candidate.get("git_blob_sha1")
    if not isinstance(pr_number, int) or isinstance(pr_number, bool) or pr_number < 1:
        raise VerificationError("CANDIDATE_PR_INVALID")
    if not isinstance(branch, str) or not branch:
        raise VerificationError("CANDIDATE_BRANCH_INVALID")

    prefix = API + "/repos/" + repository
    pr = fetcher(prefix + "/pulls/" + str(pr_number), token)
    pr_head = pr.get("head") if isinstance(pr, dict) else None
    pr_base = pr.get("base") if isinstance(pr, dict) else None
    if not isinstance(pr_head, dict) or not isinstance(pr_base, dict):
        raise VerificationError("PR_HEAD_OR_BASE_MISSING")
    if pr_head.get("sha") != head:
        raise VerificationError("PR_HEAD_MISMATCH")
    if pr_head.get("ref") != branch:
        raise VerificationError("PR_BRANCH_MISMATCH")
    head_repo = pr_head.get("repo")
    if not isinstance(head_repo, dict) or head_repo.get("full_name") != repository:
        raise VerificationError("PR_HEAD_REPOSITORY_MISMATCH")
    if pr_base.get("sha") != base_sha:
        raise VerificationError("PR_BASE_MISMATCH")

    _verify_commit(prefix, head, token, fetcher, "HEAD")
    _verify_commit(prefix, base_sha, token, fetcher, "BASE")
    _verify_blob(prefix, head, path, expected_blob, token, fetcher, "CANDIDATE")

    return {
        "source_pr": pr_number,
        "branch": branch,
        "head_sha": head,
        "base_sha": base_sha,
        "path": path,
        "blob_sha": expected_blob,
        "pr_head_matches": True,
        "pr_base_matches": True,
        "head_commit_exists": True,
        "base_commit_exists": True,
        "file_blob_matches": True,
        "status": "REMOTE_VERIFIED",
    }


def verify_registry(repository, registry, token, fetcher=api_json):
    if not isinstance(repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        return {"status": "FAIL", "error": "GITHUB_REPOSITORY_INVALID", "candidates": []}
    if not isinstance(token, str) or not token:
        return {"status": "FAIL", "error": "GITHUB_TOKEN_MISSING", "candidates": []}
    static_errors = audit_registry(registry)
    if static_errors:
        return {"status": "FAIL", "static_errors": static_errors, "candidates": []}
    if not isinstance(repository, str) or not REPOSITORY_RE.fullmatch(repository):
        return {"status": "FAIL", "error": "GITHUB_REPOSITORY_INVALID", "candidates": []}
    if not isinstance(token, str) or not token:
        return {"status": "FAIL", "error": "GITHUB_TOKEN_MISSING", "candidates": []}

    prefix = API + "/repos/" + repository
    baseline_result = {"status": "FAIL"}
    try:
        baseline = registry["baseline"]
        _verify_commit(prefix, baseline["commit"], token, fetcher, "BASELINE")
        _verify_blob(prefix, baseline["commit"], baseline["schema_file"],
                     baseline["schema_git_blob_sha1"], token, fetcher, "BASELINE")
        baseline_result = {
            "status": "REMOTE_VERIFIED",
            "commit_sha": baseline["commit"],
            "schema_blob_sha": baseline["schema_git_blob_sha1"],
        }
    except Exception as exc:
        baseline_result = {"status": "FAIL", "error": str(exc)}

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
    verified = sum(item.get("status") == "REMOTE_VERIFIED" for item in results)
    passed = baseline_result["status"] == "REMOTE_VERIFIED" and verified == len(results)
    return {
        "status": "PASS_REMOTE_READBACK" if passed else "FAIL",
        "repository": repository,
        "baseline": baseline_result,
        "candidate_count": len(results),
        "verified_count": verified,
        "candidates": results,
        "sql_executed": False,
        "database_opened": False,
        "write_requests_sent": False,
    }


def main():
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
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
