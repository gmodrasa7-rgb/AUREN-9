#!/usr/bin/env python3
"""Fail-closed pull-request overlap audit against other open PRs."""
from __future__ import annotations
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
import sys
import urllib.request


def audit_overlap(current_pr, body, current_paths, open_prs, files_by_pr):
    if not isinstance(body, str) or not re.search(r"^##\s+Duplication audit\s*$", body, re.I | re.M):
        raise ValueError("PR body must include a Duplication audit section")
    for field in ("Reviewed components:", "Open PRs reviewed:", "Disposition:"):
        match = re.search(r"^" + re.escape(field) + r"\s*(.+)$", body, re.I | re.M)
        if not match or match.group(1).strip().lower() in {"", "tbd", "todo", "none", "n/a"}:
            raise ValueError("Duplication audit must populate " + field)
    overlaps = []
    auditable = lambda path: (
        (path.startswith("tools/") and path.endswith(".py"))
        or (path.startswith(".github/workflows/") and path.endswith((".yml", ".yaml")) and path != ".github/workflows/tests.yml")
        or (path.startswith("database/") and path.endswith(".sql"))
    )
    current_paths = [path for path in current_paths if auditable(path)]
    for pr in open_prs:
        number = int(pr["number"])
        if number == int(current_pr):
            continue
        paths = sorted(set(current_paths) & set(files_by_pr.get(number, [])))
        if not paths:
            continue
        disposition = re.search(
            r"\b(?:integrates|supersedes|replaces|distinct[- ]scope|partial[- ]overlap)\s+#?" + str(number) + r"\b",
            body, re.I,
        )
        if not disposition:
            raise ValueError(
                "overlapping open PR #" + str(number) +
                " requires an explicit 'integrates #', 'supersedes #', or 'distinct-scope #' or 'partial-overlap #' disposition; paths: " +
                ", ".join(paths[:20])
            )
        overlaps.append({"pr": number, "title": pr.get("title", ""),
                          "disposition": disposition.group(0), "paths": paths})
    return {"status": "PASS", "current_pr": int(current_pr),
            "current_changed_paths": len(set(current_paths)),
            "overlapping_open_prs": overlaps}


def github_pages(repo, endpoint, token):
    rows, page = [], 1
    while True:
        url = "https://api.github.com/repos/" + repo + "/" + endpoint
        url += ("&" if "?" in url else "?") + "per_page=100&page=" + str(page)
        request = urllib.request.Request(url, headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "AUREN-PR-overlap-audit",
        })
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))
        if not isinstance(data, list):
            raise ValueError("GitHub API returned a non-list for " + endpoint)
        rows.extend(data)
        if len(data) < 100:
            return rows
        page += 1


def main():
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GH_TOKEN", "")
    pr_number = os.environ.get("PR_NUMBER", "")
    body = os.environ.get("PR_BODY", "")
    if not repo or not token or not pr_number:
        raise ValueError("GITHUB_REPOSITORY, GH_TOKEN, and PR_NUMBER are required")
    open_prs = github_pages(repo, "pulls?state=open", token)
    current_pr = next((pr for pr in open_prs if int(pr["number"]) == int(pr_number)), None)
    if current_pr is None:
        raise ValueError("current PR was not present in the open-PR inventory")
    base_ref = (current_pr.get("base") or {}).get("ref")
    if not base_ref:
        raise ValueError("current PR base ref is unavailable")
    open_prs = [pr for pr in open_prs if (pr.get("base") or {}).get("ref") == base_ref]
    current_files = github_pages(repo, "pulls/" + pr_number + "/files", token)
    files_by_pr = {}
    candidates = [pr for pr in open_prs if int(pr["number"]) != int(pr_number)]
    def fetch_pr_files(pr):
        number = int(pr["number"])
        files = github_pages(repo, "pulls/" + str(number) + "/files", token)
        return number, [item["filename"] for item in files]
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(fetch_pr_files, pr) for pr in candidates]
        for future in as_completed(futures):
            number, paths = future.result()
            files_by_pr[number] = paths
    result = audit_overlap(
        int(pr_number), body, [item["filename"] for item in current_files],
        open_prs, files_by_pr,
    )
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"status": "FAIL", "error_type": type(exc).__name__,
                          "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
