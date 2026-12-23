#!/usr/bin/env python3
"""Mine recent failed AUREN CI runs into privacy-minimized RSI experiences.

Only hashes, failure classes, test-family labels and GitHub run references are
persisted. Raw job logs are processed in memory and never written to artifacts.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# Direct execution sets sys.path[0] to tools/, so add the repository root
# before importing the sibling RSI engine.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.auren_rsi_cycle import propose_generation

API = "https://api.github.com"
MAX_RUNS = 30
MAX_LOG_BYTES = 20 * 1024 * 1024
MAX_LOG_ENTRIES = 200
REPO_NAME = re.compile(r\"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$\")

PATTERNS = (
    ("safety_violation", re.compile(r"safety[_ ]violation|security violation|policy violation", re.I)),
    ("timeout", re.compile(r"TimeoutError|timed out|deadline exceeded", re.I)),
    ("invalid_output", re.compile(r"JSONDecodeError|invalid json|malformed json|schema validation", re.I)),
    ("retrieval_miss", re.compile(r"retrieval miss|no relevant results|hit@\d+[^\n]*0(?:\.0+)?", re.I)),
    ("tool_error", re.compile(r"ModuleNotFoundError|ImportError|ConnectionError|tool call failed|HTTPError", re.I)),
    ("regression", re.compile(r"^FAIL:|^ERROR:|FAILED \((?:failures|errors)=|AssertionError", re.I | re.M)),
)
TEST_FAMILY = re.compile(r"^(?:FAIL|ERROR):.*?\(([A-Za-z_][A-Za-z0-9_.]*)\)", re.M)


def classify_failure(log_text: str) -> str | None:
    for failure_class, pattern in PATTERNS:
        if pattern.search(log_text):
            return failure_class
    return None


def extract_task_families(log_text: str, fallback: str) -> list[str]:
    families = sorted({match.group(1).split(".")[0] for match in TEST_FAMILY.finditer(log_text)})
    return families or [fallback]


def parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("GitHub timestamp must include timezone")
    return parsed.astimezone(timezone.utc)


def build_experiences(
    runs: list[dict[str, Any]],
    jobs_by_run: dict[int, list[dict[str, Any]]],
    logs_by_job: dict[int, str],
    now: datetime,
    lookback_days: int = 30,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    if isinstance(lookback_days, bool) or not isinstance(lookback_days, int) or lookback_days < 1:
        raise ValueError("lookback_days must be a positive integer")
    cutoff = now.astimezone(timezone.utc) - timedelta(days=lookback_days)
    experiences: list[dict[str, Any]] = []
    skipped = {"non_failure_runs": 0, "old_runs": 0, "non_failure_jobs": 0, "unknown_failures": 0}
    seen: set[str] = set()

    for run in runs:
        if run.get("conclusion") != "failure":
            skipped["non_failure_runs"] += 1
            continue
        created = parse_time(run["created_at"])
        if created < cutoff:
            skipped["old_runs"] += 1
            continue
        run_id = int(run["id"])
        jobs = jobs_by_run.get(run_id, [])
        for job in jobs:
            if job.get("conclusion") != "failure":
                skipped["non_failure_jobs"] += 1
                continue
            job_id = int(job["id"])
            log_text = logs_by_job.get(job_id, "")
            failure_class = classify_failure(log_text)
            if not failure_class:
                skipped["unknown_failures"] += 1
                continue
            fallback = "job:" + str(job.get("name") or "unknown").strip().lower().replace(" ", "_")
            families = extract_task_families(log_text, fallback)
            evidence_sha = hashlib.sha256(log_text.encode("utf-8")).hexdigest()
            for family in families:
                failure_id = f"run-{run_id}-job-{job_id}-{family}"
                if failure_id in seen:
                    continue
                seen.add(failure_id)
                experiences.append({
                    "episode_id": failure_id,
                    "source_run_id": run_id,
                    "source_head_sha": run.get("head_sha", ""),
                    "source_workflow": run.get("name", ""),
                    "task_family": family,
                    "failure_class": failure_class,
                    "evidence_sha256": evidence_sha,
                    "source_run_url": run.get("html_url", ""),
                    "source_job_url": job.get("html_url", ""),
                    "observed_at": run["created_at"],
                    "evidence_scope": "SHA256_OF_IN_MEMORY_JOB_LOG; RAW_LOG_NOT_PERSISTED",
                })
    experiences.sort(key=lambda row: (row["failure_class"], row["task_family"], row["episode_id"]))
    return experiences, skipped


def propose_from_experiences(
    population: list[dict[str, Any]],
    experiences: list[dict[str, Any]],
    min_source_runs: int = 2,
    min_source_commits: int = 2,
    min_task_families: int = 2,
) -> list[dict[str, Any]]:
    """Require repeated failures across runs, commits and task families before proposing."""
    if min_source_runs < 2 or min_source_commits < 2 or min_task_families < 2:
        raise ValueError("minimum source runs, source commits and task families must each be at least two")
    source_runs = {row.get("source_run_id") for row in experiences if row.get("source_run_id") is not None}
    source_commits = {row.get("source_head_sha") for row in experiences if row.get("source_head_sha")}
    task_families = {row.get("task_family") for row in experiences if row.get("task_family")}
    if len(source_runs) < min_source_runs or len(source_commits) < min_source_commits or len(task_families) < min_task_families:
        return []
    return propose_generation(
        population,
        experiences,
        max_candidates=8,
        min_distinct_families=min_task_families,
    )


def request_bytes(url: str, token: str) -> bytes:
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "AUREN-RSI-failure-ingest",
    })
    with urllib.request.urlopen(req, timeout=30) as response:
        payload = response.read(MAX_LOG_BYTES + 1)
    if len(payload) > MAX_LOG_BYTES:
        raise ValueError("GitHub job log exceeds configured 20 MiB safety limit")
    return payload


def request_json(url: str, token: str) -> Any:
    return json.loads(request_bytes(url, token).decode("utf-8"))


def decode_job_log(payload: bytes) -> str:
    if len(payload) > MAX_LOG_BYTES:
        raise ValueError("compressed job log exceeds configured size limit")
    if zipfile.is_zipfile(io.BytesIO(payload)):
        chunks = []
        total_uncompressed = 0
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            entries = [info for info in archive.infolist() if not info.is_dir()]
            if len(entries) > MAX_LOG_ENTRIES:
                raise ValueError("job log archive exceeds configured entry-count limit")
            for info in entries:
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_LOG_BYTES:
                    raise ValueError("job log archive exceeds cumulative uncompressed size limit")
                chunks.append(archive.read(info).decode("utf-8", errors="replace"))
        return "\\n".join(chunks)
    return payload.decode("utf-8", errors="replace")

def collect(repo: str, token: str, lookback_days: int) -> tuple[list[dict[str, Any]], dict[str, int]]:
    if not REPO_NAME.fullmatch(repo):
        raise ValueError("repo must be an owner/name pair")
    runs_data = request_json(f"{API}/repos/{repo}/actions/runs?per_page=100&status=completed", token)
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    runs = [
        run for run in runs_data.get("workflow_runs", [])
        if run.get("name") == "AUREN-9 tests"
        and run.get("conclusion") == "failure"
        and parse_time(run["created_at"]) >= cutoff
    ][:MAX_RUNS]
    jobs_by_run: dict[int, list[dict[str, Any]]] = {}
    logs_by_job: dict[int, str] = {}
    unavailable_logs = 0
    for run in runs:
        if run.get("conclusion") != "failure":
            continue
        run_id = int(run["id"])
        jobs_data = request_json(
            f"{API}/repos/{repo}/actions/runs/{run_id}/jobs?per_page=100", token
        )
        jobs = jobs_data.get("jobs", [])
        jobs_by_run[run_id] = jobs
        for job in jobs:
            if job.get("conclusion") != "failure":
                continue
            job_id = int(job["id"])
            try:
                payload = request_bytes(f"{API}/repos/{repo}/actions/jobs/{job_id}/logs", token)
                logs_by_job[job_id] = decode_job_log(payload)
            except urllib.error.HTTPError as exc:
                if exc.code not in (404, 410):
                    raise
                logs_by_job[job_id] = ""
                unavailable_logs += 1
    experiences, skipped = build_experiences(runs, jobs_by_run, logs_by_job, datetime.now(timezone.utc), lookback_days)
    skipped["runs_scanned"] = len(runs)
    skipped["job_logs_unavailable"] = unavailable_logs
    return experiences, skipped


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--token", default=None)
    parser.add_argument("--population-file", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--lookback-days", type=int, default=30)
    args = parser.parse_args()
    token = args.token or __import__("os").environ.get("GITHUB_TOKEN")
    if not token:
        parser.error("GITHUB_TOKEN or --token is required")
    if args.lookback_days < 1:
        parser.error("lookback-days must be positive")

    population_data = json.loads(Path(args.population_file).read_text(encoding="utf-8"))
    population = population_data.get("population")
    if not isinstance(population, list) or not population:
        raise ValueError("population file must contain a non-empty population array")

    experiences, skipped = collect(args.repo, token, args.lookback_days)
    output_dir = Path(args.output_dir)
    write_json(output_dir / "failure_experiences.json", {
        "schema": "auren-rsi-ci-experiences-v1",
        "repo": args.repo,
        "lookback_days": args.lookback_days,
        "experience_count": len(experiences),
        "skipped": skipped,
        "experiences": experiences,
        "raw_logs_persisted": False,
    })

    # Require distinct failed runs, distinct source commits, and distinct test
    # families. Re-running one commit cannot manufacture independent evidence.
    generation_input = {
        "population": population,
        "experiences": [
            {k: row[k] for k in ("episode_id", "source_run_id", "source_head_sha", "task_family", "failure_class", "evidence_sha256")}
            for row in experiences
        ],
        "min_distinct_families": 2,
    }
    write_json(output_dir / "generation_input.json", generation_input)
    candidates = propose_from_experiences(population, experiences,
                                          min_source_runs=2, min_source_commits=2, min_task_families=2)
    write_json(output_dir / "candidate_proposals.json", {
        "schema": "auren-rsi-ci-proposals-v1",
        "candidate_count": len(candidates),
        "candidates": candidates,
        "decision": "PROPOSALS_ONLY_NOT_EXECUTED",
        "promotion": "FORBIDDEN",
        "raw_logs_persisted": False,
    })
    print(json.dumps({
        "status": "AUREN_RSI_FAILURE_INGEST_COMPLETE",
        "runs_scanned": skipped.get("runs_scanned", 0),
        "experiences": len(experiences),
        "task_families": sorted({x["task_family"] for x in experiences}),
        "candidate_proposals": len(candidates),
        "skipped": skipped,
        "raw_logs_persisted": False,
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
