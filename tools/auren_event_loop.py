#!/usr/bin/env python3
"""Event-driven, restartable AUREN research worker (stdlib only).

The runner is awakened by GitHub events; this module deduplicates events, keeps a
durable ledger on a dedicated branch, schedules bounded retries, and executes
only metadata discovery. It never executes code or commands supplied by events.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = "auren-event-ledger-v1"
MAX_EVENTS = 2000
MAX_ATTEMPTS = 3
MAX_QUERY = 240
TRUSTED_AUTHOR_ASSOCIATIONS = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})

def utcnow():
    return datetime.now(timezone.utc)

def iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

def parse_time(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None

def stable_id(event_name, payload):
    if event_name == "issues":
        item = payload.get("issue", {})
        material = [event_name, payload.get("action"), item.get("id"), item.get("updated_at")]
    elif event_name in {"pull_request", "pull_request_target"}:
        item = payload.get("pull_request", {})
        material = [event_name, payload.get("action"), item.get("id"), item.get("updated_at"),
                    (item.get("head") or {}).get("sha")]
    elif event_name == "issue_comment":
        item = payload.get("comment", {})
        material = [event_name, payload.get("action"), item.get("id"), item.get("updated_at")]
    elif event_name == "push":
        material = [event_name, payload.get("after")]
    elif event_name == "workflow_run":
        item = payload.get("workflow_run", {})
        material = [event_name, item.get("id"), item.get("run_attempt"), item.get("conclusion")]
    elif event_name in {"schedule", "workflow_dispatch"}:
        # GitHub run IDs make timer/manual wake-ups distinct while preserving retry deduplication.
        material = [event_name, os.environ.get("GITHUB_RUN_ID", ""),
                    payload.get("repository", {}).get("full_name")]
    else:
        material = [event_name, payload.get("repository", {}).get("full_name"),
                    payload.get("after"), payload.get("action")]
    raw = json.dumps(material, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def clean_query(value):
    if not isinstance(value, str):
        return ""
    # Event text is untrusted data: strip URLs, markup, control chars, and commands.
    value = re.sub(r"https?://\S+", " ", value)
    value = re.sub(r"<[^>]*>", " ", value)
    value = re.sub(r"[\x00-\x1f\x7f]", " ", value)
    value = re.sub(r"[^\w\s.,:+#()/-]", " ", value, flags=re.UNICODE)
    value = re.sub(r"\s+", " ", value).strip()
    return value[:MAX_QUERY]

def derive_query(event_name, payload):
    action = payload.get("action", "")
    if event_name == "issues" and action in {"opened", "edited", "reopened"}:
        issue = payload.get("issue", {})
        return clean_query((issue.get("title", "") + " " + issue.get("body", ""))[:MAX_QUERY])
    if event_name in {"pull_request", "pull_request_target"} and action in {"opened", "synchronize", "reopened", "ready_for_review"}:
        pr = payload.get("pull_request", {})
        return clean_query((pr.get("title", "") + " " + pr.get("body", ""))[:MAX_QUERY])
    if event_name == "issue_comment" and action == "created":
        comment = payload.get("comment", {})
        body = comment.get("body", "")
        match = re.match(r"^\s*!auren\s+research\s+(.+)$", body, re.I | re.S)
        return clean_query(match.group(1)) if match else ""
    if event_name == "push":
        after = str(payload.get("after", ""))[:12]
        return clean_query("software agent event driven autonomy durable execution recovery benchmark " + after)
    if event_name == "workflow_run":
        run = payload.get("workflow_run", {})
        if run.get("conclusion") in {"failure", "timed_out", "action_required"}:
            return clean_query("GitHub Actions workflow failure recovery " + str(run.get("name", "")))
    if event_name == "schedule":
        return "autonomous agent durable execution event driven research self improvement evaluation"
    if event_name == "workflow_dispatch":
        return "AUREN unresolved research tasks failures and recursive improvement"
    return ""

def trusted_actor_association(event_name, payload):
    if event_name == "issues":
        return (payload.get("issue") or {}).get("author_association")
    if event_name in {"pull_request", "pull_request_target"}:
        return (payload.get("pull_request") or {}).get("author_association")
    if event_name == "issue_comment":
        return (payload.get("comment") or {}).get("author_association")
    return None


def is_trusted_trigger(event_name, payload):
    # Public issue/PR/comment events can be created by arbitrary accounts.
    # Only repository owners, members, and collaborators may enqueue work.
    if event_name in {"issues", "pull_request", "pull_request_target", "issue_comment"}:
        return trusted_actor_association(event_name, payload) in TRUSTED_AUTHOR_ASSOCIATIONS
    # Push, schedule, manual dispatch, and workflow_run originate from repo workflows.
    return event_name in {"push", "schedule", "workflow_dispatch", "workflow_run"}


def load_state(path):
    p = Path(path)
    if not p.exists():
        return {"schema": SCHEMA, "events": [], "updated_at": None}
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("events"), list):
        raise ValueError("event ledger schema invalid; refusing to overwrite")
    return data

def save_state(path, state):
    # Preserve the complete event history. Capacity is enforced at ingestion;
    # old evidence is never silently truncated during persistence.
    if len(state["events"]) > MAX_EVENTS:
        raise ValueError(f"event ledger exceeds capacity ({MAX_EVENTS}); archive explicitly before saving")
    state["updated_at"] = iso(utcnow())
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)

def ingest(state, event_name, payload):
    if not is_trusted_trigger(event_name, payload):
        return {"status": "IGNORED", "reason": "actor is not an owner, member, or collaborator"}
    query = derive_query(event_name, payload)
    if not query:
        return {"status": "IGNORED", "reason": "event is not a research trigger"}
    if len(state["events"]) >= MAX_EVENTS:
        return {"status": "BLOCKED_CAPACITY", "reason": "event ledger is full; archive explicitly before accepting new events"}
    event_id = stable_id(event_name, payload)
    if any(item.get("event_id") == event_id for item in state["events"]):
        return {"status": "DUPLICATE", "event_id": event_id}
    state["events"].append({
        "event_id": event_id, "event_name": event_name, "query": query,
        "status": "PENDING", "attempts": 0, "created_at": iso(utcnow()),
        "next_attempt_at": iso(utcnow()), "result": None, "last_error": None,
    })
    return {"status": "QUEUED", "event_id": event_id, "query": query}

def verify_discovery_output(path):
    """Verify the discovery summary before recording worker success."""
    artifact = Path(path)
    if not artifact.is_file():
        raise RuntimeError("discovery artifact missing")
    raw = artifact.read_bytes()
    try:
        summary = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("discovery artifact is not valid UTF-8 JSON") from exc
    if not isinstance(summary, dict) or not isinstance(summary.get("runs"), list):
        raise RuntimeError("discovery artifact lacks a runs array")
    expected = {"github_issues", "github_repositories", "hackernews", "stackoverflow"}
    runs = summary["runs"]
    if len(runs) != len(expected) or any(not isinstance(row, dict) for row in runs):
        raise RuntimeError("discovery artifact has an incomplete or malformed provider list")
    providers = [row.get("provider") for row in runs]
    if set(providers) != expected or len(set(providers)) != len(expected):
        raise RuntimeError("discovery artifact provider identities are missing, duplicated, or unexpected")
    if any(row.get("status") not in {"SUCCEEDED", "FAILED"} for row in runs):
        raise RuntimeError("discovery artifact contains an unknown provider status")
    succeeded = sum(row["status"] == "SUCCEEDED" for row in runs)
    failed = len(runs) - succeeded
    status = "SUCCEEDED" if failed == 0 else ("PARTIAL" if succeeded else "FAILED")
    return {
        "artifact": str(artifact),
        "artifact_sha256": hashlib.sha256(raw).hexdigest(),
        "provider_results": sorted(runs, key=lambda row: row["provider"]),
        "provider_successes": succeeded,
        "provider_failures": failed,
        "discovery_status": status,
    }


def ensure_execution_task(db, event):
    """Create/recover the canonical SQLite task for an event using AUREN's existing task engine."""
    try:
        from tools.auren_tasks import initialize, create_task
    except ModuleNotFoundError:
        from auren_tasks import initialize, create_task
    initialize(db)
    acceptance = [
        "Review canonical AUREN work, prior failures, and unfinished tasks",
        "Collect primary and independent sources; preserve contradictory evidence",
        "Record competing hypotheses and a falsification test",
        "Complete IVS-0R verification and remote persistence read-back",
    ]
    if event.get("event_name") == "schedule":
        day = str(event.get("created_at", ""))[:10] or "unknown-date"
        idempotency_key = "scheduled:" + day + ":" + hashlib.sha256(event["query"].encode("utf-8")).hexdigest()[:16]
    else:
        idempotency_key = "github-event:" + event["event_id"]
    args = argparse.Namespace(
        db=db,
        objective="Research request: " + event["query"],
        implementer_id="auren-event-worker",
        idempotency_key=idempotency_key,
        repo=os.environ.get("GITHUB_REPOSITORY", ""),
        base_ref=os.environ.get("DEFAULT_BRANCH", "main"),
        base_sha="",
        acceptance_json=json.dumps(acceptance, ensure_ascii=False),
    )
    return create_task(args)


def run_due(state, db, output_dir, limit=3, runner=subprocess.run):
    now = utcnow()
    completed = []
    due = [e for e in state["events"]
           if e.get("status") in {"PENDING", "RETRY"}
           and (parse_time(e.get("next_attempt_at")) or now) <= now
           and int(e.get("attempts", 0)) < MAX_ATTEMPTS]
    due.sort(key=lambda e: e.get("created_at", ""))
    for event in due[:limit]:
        event["attempts"] = int(event.get("attempts", 0)) + 1
        event["status"] = "RUNNING"
        event["started_at"] = iso(utcnow())
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        artifact = str(Path(output_dir) / (event["event_id"][:16] + ".json"))
        command = [sys.executable, "tools/auren_community_discovery.py", "discover",
                   "--db", db, "--query", event["query"], "--provider", "all",
                   "--limit", "5", "--timeout", "15", "--output", artifact]
        try:
            task = ensure_execution_task(db, event)
            event["execution_task_id"] = task["task_id"]
            event["execution_task_status"] = task["status"]
            try:
                from tools.auren_research_bridge import link_task
            except ModuleNotFoundError:
                from auren_research_bridge import link_task
            research_link = link_task(db, task["task_id"], event["query"])
            event["research_session_id"] = research_link["session_id"]
            event["research_query_id"] = research_link["query_id"]
            event["sync_outbox_event_id"] = research_link["outbox_event_id"]
            result = runner(command, check=False, capture_output=True, text=True, timeout=100)
            if result.returncode != 0:
                raise RuntimeError((result.stderr or result.stdout or "discovery failed")[-1200:])
            verified = verify_discovery_output(artifact)
            event["result"] = {"returncode": result.returncode, **verified}
            if verified["discovery_status"] == "SUCCEEDED":
                event["status"] = "SUCCEEDED"
                event["last_error"] = None
            elif verified["discovery_status"] == "PARTIAL":
                failed = [row["provider"] for row in verified["provider_results"] if row["status"] == "FAILED"]
                event["last_error"] = "partial provider failure: " + ", ".join(failed)
                if event["attempts"] >= MAX_ATTEMPTS:
                    event["status"] = "PARTIAL"
                else:
                    event["status"] = "RETRY"
                    delay = min(3600, 60 * (2 ** (event["attempts"] - 1)))
                    event["next_attempt_at"] = iso(utcnow() + timedelta(seconds=delay))
            else:
                raise RuntimeError("all discovery providers failed")
        except Exception as exc:
            event["last_error"] = type(exc).__name__ + ": " + str(exc)[:1200]
            if event["attempts"] >= MAX_ATTEMPTS:
                event["status"] = "FAILED"
            else:
                event["status"] = "RETRY"
                delay = min(3600, 60 * (2 ** (event["attempts"] - 1)))
                event["next_attempt_at"] = iso(utcnow() + timedelta(seconds=delay))
        event["finished_at"] = iso(utcnow())
        completed.append({"event_id": event["event_id"], "status": event["status"],
                          "attempts": event["attempts"], "last_error": event["last_error"]})
    return completed

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    ingest_p = sub.add_parser("ingest")
    ingest_p.add_argument("--state", required=True)
    ingest_p.add_argument("--event-name", required=True)
    ingest_p.add_argument("--event-file", required=True)
    run_p = sub.add_parser("run")
    run_p.add_argument("--state", required=True)
    run_p.add_argument("--db", default="artifacts/auren.sqlite")
    run_p.add_argument("--output-dir", default="artifacts/event-research")
    run_p.add_argument("--limit", type=int, default=3)
    status_p = sub.add_parser("status")
    status_p.add_argument("--state", required=True)
    args = parser.parse_args()
    state = load_state(args.state)
    if args.command == "ingest":
        payload = json.loads(Path(args.event_file).read_text(encoding="utf-8"))
        result = ingest(state, args.event_name, payload)
        save_state(args.state, state)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "run":
        if not 1 <= args.limit <= 10:
            parser.error("--limit must be between 1 and 10")
        result = run_due(state, args.db, args.output_dir, args.limit)
        save_state(args.state, state)
        print(json.dumps({"processed": result, "pending": sum(e["status"] in {"PENDING", "RETRY"} for e in state["events"]),
                          "failed": sum(e["status"] == "FAILED" for e in state["events"])}, ensure_ascii=False, indent=2))
    else:
        print(json.dumps({"schema": state["schema"], "events": state["events"][-50:]}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
