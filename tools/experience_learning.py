#!/usr/bin/env python3
"""Evidence-gated experience learning for AUREN-9.

This component improves the agent harness, not foundation-model weights.
It stores episodes, proposes reusable lessons, and promotes them only after
paired, independently verified evaluation on held-out cases.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS episodes (
  episode_id TEXT PRIMARY KEY,
  task_family TEXT NOT NULL,
  executor_id TEXT NOT NULL,
  verifier_id TEXT NOT NULL,
  outcome TEXT NOT NULL CHECK(outcome IN ('success','failure','partial')),
  score REAL NOT NULL CHECK(score >= 0 AND score <= 1),
  evidence_ref TEXT NOT NULL,
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS candidates (
  candidate_id TEXT PRIMARY KEY,
  task_family TEXT NOT NULL,
  lesson TEXT NOT NULL,
  source_episode_ids TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('proposed','accepted','rejected')),
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS evaluations (
  evaluation_id INTEGER PRIMARY KEY AUTOINCREMENT,
  candidate_id TEXT NOT NULL REFERENCES candidates(candidate_id),
  sample_count INTEGER NOT NULL,
  mean_delta REAL NOT NULL,
  max_regression REAL NOT NULL,
  result_json TEXT NOT NULL,
  decision TEXT NOT NULL CHECK(decision IN ('accepted','rejected')),
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  event_json TEXT NOT NULL,
  previous_hash TEXT NOT NULL,
  event_hash TEXT NOT NULL UNIQUE
);
"""

def connect(db: Path) -> sqlite3.Connection:
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con

def emit_event(con: sqlite3.Connection, payload: dict[str, Any]) -> str:
    previous = con.execute(
        "SELECT event_hash FROM audit_events ORDER BY seq DESC LIMIT 1"
    ).fetchone()
    prev_hash = previous["event_hash"] if previous else "0" * 64
    event_json = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256((prev_hash + "\n" + event_json).encode("utf-8")).hexdigest()
    con.execute(
        "INSERT INTO audit_events(event_json,previous_hash,event_hash) VALUES(?,?,?)",
        (event_json, prev_hash, digest),
    )
    return digest

def record_episode(db: Path, episode_id: str, task_family: str, executor_id: str,
                   verifier_id: str, outcome: str, score: float, evidence_ref: str) -> None:
    if not all(x.strip() for x in (episode_id, task_family, executor_id, verifier_id, evidence_ref)):
        raise ValueError("IDs, task family, and evidence_ref must be non-empty")
    if executor_id == verifier_id:
        raise ValueError("independent verification required: executor_id must differ from verifier_id")
    if outcome not in {"success", "failure", "partial"} or not 0 <= score <= 1:
        raise ValueError("invalid outcome or score")
    with connect(db) as con:
        con.execute(
            "INSERT INTO episodes VALUES(?,?,?,?,?,?,?,?)",
            (episode_id, task_family, executor_id, verifier_id, outcome, score, evidence_ref, time.time()),
        )
        emit_event(con, {"type":"episode_recorded","episode_id":episode_id,
                         "task_family":task_family,"outcome":outcome,"score":score,
                         "executor_id":executor_id,"verifier_id":verifier_id,
                         "evidence_ref":evidence_ref})

def propose(db: Path, candidate_id: str, task_family: str, lesson: str,
            source_episode_ids: list[str]) -> None:
    if not candidate_id.strip() or not task_family.strip() or not lesson.strip():
        raise ValueError("candidate_id, task_family, and lesson are required")
    ids = sorted(set(x.strip() for x in source_episode_ids if x.strip()))
    if len(ids) < 2:
        raise ValueError("at least two distinct source episodes are required")
    with connect(db) as con:
        placeholders = ",".join("?" for _ in ids)
        rows = con.execute(
            f"SELECT episode_id,task_family FROM episodes WHERE episode_id IN ({placeholders})", ids
        ).fetchall()
        if len(rows) != len(ids):
            raise ValueError("one or more source episodes do not exist")
        if any(row["task_family"] != task_family for row in rows):
            raise ValueError("source episodes must belong to the candidate task_family")
        con.execute(
            "INSERT INTO candidates VALUES(?,?,?,?,?,?,?)",
            (candidate_id,task_family,lesson,json.dumps(ids), "proposed",time.time(),time.time()),
        )
        emit_event(con, {"type":"candidate_proposed","candidate_id":candidate_id,
                         "task_family":task_family,"source_episode_ids":ids,
                         "lesson_sha256":hashlib.sha256(lesson.encode()).hexdigest()})

def evaluate(db: Path, candidate_id: str, results_path: Path, min_samples: int = 5,
             min_mean_gain: float = 0.02, max_allowed_regression: float = 0.20) -> dict[str, Any]:
    with results_path.open(encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    if len(rows) < min_samples:
        raise ValueError(f"need at least {min_samples} paired held-out cases; got {len(rows)}")
    seen: set[str] = set()
    deltas: list[float] = []
    for row in rows:
        required = {"case_id","baseline_score","candidate_score","executor_id","verifier_id"}
        if not required.issubset(row):
            raise ValueError(f"each result needs fields: {sorted(required)}")
        cid = str(row["case_id"])
        if not cid or cid in seen:
            raise ValueError("case_id values must be non-empty and unique")
        seen.add(cid)
        if row["executor_id"] == row["verifier_id"]:
            raise ValueError(f"case {cid}: independent verifier required")
        base, candidate = float(row["baseline_score"]), float(row["candidate_score"])
        if not (0 <= base <= 1 and 0 <= candidate <= 1):
            raise ValueError(f"case {cid}: scores must be in [0,1]")
        deltas.append(candidate - base)
    mean_delta = sum(deltas) / len(deltas)
    max_regression = max((max(0.0, -d) for d in deltas), default=0.0)
    accepted = mean_delta >= min_mean_gain and max_regression <= max_allowed_regression
    decision = "accepted" if accepted else "rejected"
    summary = {
        "candidate_id": candidate_id, "sample_count": len(rows),
        "mean_delta": round(mean_delta, 6), "max_regression": round(max_regression, 6),
        "min_mean_gain": min_mean_gain, "max_allowed_regression": max_allowed_regression,
        "decision": decision, "case_deltas": {r["case_id"]: round(d, 6) for r, d in zip(rows, deltas)},
    }
    with connect(db) as con:
        candidate = con.execute("SELECT status FROM candidates WHERE candidate_id=?",
                                (candidate_id,)).fetchone()
        if not candidate:
            raise ValueError("candidate does not exist")
        con.execute(
            "INSERT INTO evaluations(candidate_id,sample_count,mean_delta,max_regression,result_json,decision,created_at) VALUES(?,?,?,?,?,?,?)",
            (candidate_id,len(rows),mean_delta,max_regression,
             json.dumps(summary,sort_keys=True),decision,time.time()),
        )
        con.execute("UPDATE candidates SET status=?,updated_at=? WHERE candidate_id=?",
                    (decision,time.time(),candidate_id))
        emit_event(con, {"type":"candidate_evaluated",**summary,
                         "results_sha256":hashlib.sha256(results_path.read_bytes()).hexdigest()})
    return summary

def verify_ledger(db: Path) -> dict[str, Any]:
    with connect(db) as con:
        rows = con.execute("SELECT * FROM audit_events ORDER BY seq").fetchall()
    previous = "0" * 64
    for row in rows:
        expected = hashlib.sha256((previous + "\n" + row["event_json"]).encode("utf-8")).hexdigest()
        if row["previous_hash"] != previous or row["event_hash"] != expected:
            return {"valid":False,"checked":row["seq"]-1,"failed_seq":row["seq"]}
        previous = row["event_hash"]
    return {"valid":True,"checked":len(rows),"head_hash":previous}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("auren-experience.sqlite"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    ep = sub.add_parser("record")
    for name in ("episode-id","task-family","executor-id","verifier-id","outcome","evidence-ref"):
        ep.add_argument("--"+name, required=True)
    ep.add_argument("--score", type=float, required=True)
    pr = sub.add_parser("propose")
    pr.add_argument("--candidate-id", required=True)
    pr.add_argument("--task-family", required=True)
    pr.add_argument("--lesson", required=True)
    pr.add_argument("--source-episode-ids", nargs="+", required=True)
    ev = sub.add_parser("evaluate")
    ev.add_argument("--candidate-id", required=True)
    ev.add_argument("--results", type=Path, required=True)
    ev.add_argument("--min-samples", type=int, default=5)
    ev.add_argument("--min-mean-gain", type=float, default=0.02)
    ev.add_argument("--max-allowed-regression", type=float, default=0.20)
    sub.add_parser("verify-ledger")
    args = parser.parse_args()
    try:
        if args.command == "init":
            with connect(args.db): pass
            result = {"status":"initialized","db":str(args.db)}
        elif args.command == "record":
            record_episode(args.db,args.episode_id,args.task_family,args.executor_id,
                           args.verifier_id,args.outcome,args.score,args.evidence_ref)
            result = {"status":"recorded","episode_id":args.episode_id}
        elif args.command == "propose":
            propose(args.db,args.candidate_id,args.task_family,args.lesson,args.source_episode_ids)
            result = {"status":"proposed","candidate_id":args.candidate_id}
        elif args.command == "evaluate":
            result = evaluate(args.db,args.candidate_id,args.results,args.min_samples,
                              args.min_mean_gain,args.max_allowed_regression)
        else:
            result = verify_ledger(args.db)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 0 if result.get("valid",True) else 2
    except (ValueError,sqlite3.Error,OSError,json.JSONDecodeError) as exc:
        print(json.dumps({"status":"error","error":str(exc)},ensure_ascii=False),file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
