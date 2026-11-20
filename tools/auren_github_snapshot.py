"""Read-only GitHub REST adapter for AUREN session bootstrap.

No write endpoints are called. Public repositories can be read without a token;
a token, when supplied by the host, is used only for authenticated GET requests.
"""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from typing import Callable, Any

API_ROOT = "https://api.github.com"
API_VERSION = "2022-11-28"


class GitHubSnapshotError(RuntimeError):
    pass


def _http_get(url: str, token: str | None = None, timeout: float = 15.0) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": "AUREN-read-only-session-bootstrap",
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(url, headers=headers, method="GET")
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise GitHubSnapshotError(f"GitHub API unexpected HTTP {response.status}")
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Never include request headers or token in an error message.
        raise GitHubSnapshotError(f"GitHub API HTTP {exc.code} for {url.split('?')[0]}") from None
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise GitHubSnapshotError(f"GitHub API request failed: {type(exc).__name__}") from None
    if not isinstance(payload, dict):
        raise GitHubSnapshotError("GitHub API returned a non-object payload")
    return payload


def _required(mapping: dict, path: str, field: str) -> Any:
    value = mapping.get(field)
    if value is None or value == "":
        raise GitHubSnapshotError(f"GitHub API response missing {path}.{field}")
    return value


def collect_github_snapshot(
    manifest: dict,
    *,
    token: str | None = None,
    get_json: Callable[[str, str | None], dict] | None = None,
) -> dict:
    """Fetch authoritative read-only GitHub state and shape it for validate_bootstrap."""
    if not isinstance(manifest, dict):
        raise ValueError("manifest must be an object")
    repository = manifest.get("repository")
    if not isinstance(repository, str) or repository.count("/") != 1:
        raise ValueError("manifest.repository must be owner/repository")
    owner, name = repository.split("/")
    branch = manifest.get("expected_branch")
    if not isinstance(branch, str) or not branch:
        raise ValueError("manifest.expected_branch is required")
    current_pr_number = manifest.get("current_pr_number")
    if current_pr_number is not None and (
        not isinstance(current_pr_number, int) or current_pr_number < 1
    ):
        raise ValueError("manifest.current_pr_number must be a positive integer when set")

    request_json = get_json or _http_get
    effective_token = token if token is not None else os.environ.get("GITHUB_TOKEN")
    root = f"{API_ROOT}/repos/{quote(owner)}/{quote(name)}"

    def get(path: str) -> dict:
        result = request_json(root + path, effective_token)
        if not isinstance(result, dict):
            raise GitHubSnapshotError("GitHub API response must be an object")
        return result

    repo_info = get("")
    default_branch = _required(repo_info, "repository", "default_branch")
    branch_info = get("/branches/" + quote(branch, safe=""))
    head_sha = _required(_required(branch_info, "branch", "commit"), "branch.commit", "sha")

    current_pr = None
    if current_pr_number is not None:
        current_pr = get(f"/pulls/{current_pr_number}")
        if current_pr.get("head", {}).get("ref") != branch:
            raise GitHubSnapshotError("current PR head branch does not match manifest")
        if current_pr.get("head", {}).get("sha") != head_sha:
            raise GitHubSnapshotError("branch head SHA and current PR head SHA disagree")
        base_sha = _required(_required(current_pr, "pull_request", "base"), "pull_request.base", "sha")
    else:
        # A main-branch runtime has no current feature PR; its base is itself.
        base_sha = manifest.get("expected_base_sha") or head_sha

    prs = []
    for expected in manifest.get("required_pr_stack", []):
        number = expected.get("number") if isinstance(expected, dict) else None
        if not isinstance(number, int):
            raise ValueError("required_pr_stack entries need integer number")
        pr = get(f"/pulls/{number}")
        prs.append({
            "number": number,
            "head_sha": _required(_required(pr, f"PR {number}", "head"), f"PR {number}.head", "sha"),
            "base_sha": _required(_required(pr, f"PR {number}", "base"), f"PR {number}.base", "sha"),
            "state": _required(pr, f"PR {number}", "state"),
            "draft": pr.get("draft"),
            "merged": pr.get("merged"),
        })
    if current_pr is not None:
        prs.append({
            "number": current_pr_number,
            "head_sha": head_sha,
            "base_sha": base_sha,
            "state": current_pr.get("state"),
            "draft": current_pr.get("draft"),
            "merged": current_pr.get("merged"),
        })

    files = {}
    for artifact in manifest.get("required_artifacts", []):
        if not isinstance(artifact, dict) or not isinstance(artifact.get("path"), str):
            raise ValueError("required artifact entries need path")
        path = quote(artifact["path"], safe="/")
        item = get(f"/contents/{path}?ref={quote(branch, safe='')}")
        files[artifact["path"]] = _required(item, "content", "sha")

    checks = get(f"/commits/{quote(head_sha, safe='')}/check-runs?per_page=100")
    runs = checks.get("check_runs")
    if not isinstance(runs, list):
        raise GitHubSnapshotError("check-runs response missing check_runs list")
    total_count = checks.get("total_count")
    if isinstance(total_count, int) and total_count > len(runs):
        raise GitHubSnapshotError("check-runs response is truncated; refusing incomplete CI state")
    latest_by_name = {}
    for run in runs:
        if not isinstance(run, dict) or not isinstance(run.get("name"), str):
            raise GitHubSnapshotError("invalid check-run item")
        name_key = run["name"]
        stamp = run.get("started_at") or run.get("created_at") or ""
        previous = latest_by_name.get(name_key)
        if previous is None or stamp > previous[0]:
            latest_by_name[name_key] = (stamp, run)
    if not latest_by_name:
        ci_status = "pending"
    elif all(run.get("status") == "completed" and run.get("conclusion") == "success"
             for _, run in latest_by_name.values()):
        ci_status = "success"
    elif any(run.get("conclusion") == "failure" for _, run in latest_by_name.values()):
        ci_status = "failure"
    else:
        ci_status = "pending"

    recovery = manifest.get("recovery_state", {})
    if not isinstance(recovery, dict):
        raise ValueError("manifest.recovery_state must be an object")
    return {
        "repository": repository,
        "default_branch": default_branch,
        "branch": branch,
        "head_sha": head_sha,
        "base_sha": base_sha,
        "state_version": manifest.get("state_version"),
        "ci_status": ci_status,
        "files": files,
        "pull_requests": prs,
        "known_failures": recovery.get("known_failures", []),
        "open_tasks": recovery.get("open_tasks", []),
        "conflicts": recovery.get("conflicts", []),
        "permissions": {
            "source": "github_rest_read_only",
            "authenticated": bool(effective_token),
            "read": True,
            "write": False,
            "execute": False,
        },
    }
