#!/usr/bin/env python3
"""Reproducible, dependency-free AUREN-9 baseline benchmark.

Measures SQLite/FTS5 ingest and retrieval plus end-to-end task CLI latency.
This is a synthetic baseline, not a production workload or a quality benchmark.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KB = ROOT / "tools" / "auren_kb.py"
TASKS = ROOT / "tools" / "auren_tasks.py"
SCHEMA = ROOT / "database" / "schema.sql"


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = max(0, min(len(ordered) - 1, math.ceil(p * len(ordered)) - 1))
    return ordered[index]


def summary(values: list[float], unit: str = "ms") -> dict:
    ms = [v * 1000 for v in values]
    return {
        "samples": len(ms),
        "median_" + unit: round(statistics.median(ms), 3),
        "p95_" + unit: round(percentile(ms, 0.95), 3),
        "min_" + unit: round(min(ms), 3),
        "max_" + unit: round(max(ms), 3),
    }


def run(args: list[str]) -> str:
    proc = subprocess.run(args, cwd=ROOT, text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(args)}\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout


def make_database(path: Path, records: int) -> float:
    started = time.perf_counter()
    run([sys.executable, str(KB), "init", "--db", str(path)])
    con = sqlite3.connect(path)
    try:
        with con:
            for i in range(records):
                sid = f"src_bench_{i:07d}"
                cid = f"clm_bench_{i:07d}"
                con.execute(
                    "INSERT INTO sources(source_id,canonical_url,title,abstract_or_summary) VALUES(?,?,?,?)",
                    (sid, f"https://benchmark.invalid/source/{i}", f"AUREN benchmark source {i}",
                     f"AURENbenchmarktoken retrieval evidence corpus shard {i % 17}"),
                )
                con.execute(
                    "INSERT INTO claims(claim_id,claim_text,scope,epistemic_status) VALUES(?,?,?,?)",
                    (cid, f"AURENbenchmarktoken claim {i}", "synthetic benchmark corpus", "HYPOTHESIS"),
                )
                con.execute(
                    "INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES(?,?,?,?,?,?)",
                    (f"evd_bench_{i:07d}", cid, sid, "SUPPORTS", f"section-{i % 11}",
                     f"Synthetic evidence record {i} for benchmark retrieval."),
                )
    finally:
        con.close()
    return time.perf_counter() - started


def bench_fts(path: Path, repeats: int) -> dict:
    con = sqlite3.connect(path)
    try:
        def query():
            return con.execute(
                "SELECT entity_type,entity_id FROM research_fts WHERE research_fts MATCH ? ORDER BY rank LIMIT 20",
                ("AURENbenchmarktoken",),
            ).fetchall()
        query()
        timings = []
        counts = []
        for _ in range(repeats):
            started = time.perf_counter()
            rows = query()
            timings.append(time.perf_counter() - started)
            counts.append(len(rows))
        return {"latency": summary(timings), "result_count_per_query": counts,
                "distinct_result_counts": sorted(set(counts))}
    finally:
        con.close()


def bench_cli_search(path: Path, repeats: int) -> dict:
    timings = []
    result_counts = []
    for _ in range(repeats):
        started = time.perf_counter()
        output = run([sys.executable, str(KB), "search", "--db", str(path),
                      "--query", "AURENbenchmarktoken", "--limit", "20"])
        timings.append(time.perf_counter() - started)
        result_counts.append(len(json.loads(output)))
    return {"latency": summary(timings), "result_count_per_query": result_counts}


def bench_task_create(path: Path, samples: int) -> dict:
    timings = []
    for i in range(samples):
        started = time.perf_counter()
        output = run([
            sys.executable, str(TASKS), "create", "--db", str(path),
            "--objective", f"synthetic benchmark task {i}",
            "--implementer-id", "benchmark-runner",
            "--idempotency-key", f"benchmark-task-{i}",
            "--acceptance-json", '["task persists"]',
        ])
        result = json.loads(output)
        if not result.get("task_id") or result.get("idempotent_replay"):
            raise RuntimeError("task create did not create a new task")
        timings.append(time.perf_counter() - started)
    return {"latency": summary(timings), "tasks_created": len(timings)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=int, default=1000)
    parser.add_argument("--repeats", type=int, default=30)
    parser.add_argument("--task-samples", type=int, default=15)
    parser.add_argument("--output", default="benchmark-results/auren-baseline.json")
    args = parser.parse_args()
    if args.records < 100 or args.repeats < 5 or args.task_samples < 5:
        parser.error("minimums: --records 100, --repeats 5, --task-samples 5")

    with tempfile.TemporaryDirectory(prefix="auren-bench-") as tmp:
        db = Path(tmp) / "auren-benchmark.sqlite"
        ingest_seconds = make_database(db, args.records)
        integrity = sqlite3.connect(db).execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"SQLite integrity_check failed: {integrity}")
        result = {
            "benchmark_version": 1,
            "classification": "SYNTHETIC_BASELINE_NOT_PRODUCTION_SLO",
            "environment": {
                "python": sys.version,
                "sqlite": sqlite3.sqlite_version,
                "platform": platform.platform(),
                "processor": platform.processor(),
                "cpu_count": os.cpu_count(),
            },
            "workload": {
                "records": args.records,
                "sources": args.records,
                "claims": args.records,
                "evidence": args.records,
                "fts_rows_expected": args.records * 2,
                "fts_repeats": args.repeats,
                "task_create_samples": args.task_samples,
            },
            "ingest": {
                "elapsed_seconds": round(ingest_seconds, 6),
                "claim_evidence_source_sets_per_second": round(args.records / ingest_seconds, 2),
                "database_rows_per_second": round((args.records * 3) / ingest_seconds, 2),
                "fts_index_rows": sqlite3.connect(db).execute("SELECT COUNT(*) FROM research_fts").fetchone()[0],
                "integrity_check": integrity,
            },
            "fts5_direct": bench_fts(db, args.repeats),
            "fts5_cli_end_to_end": bench_cli_search(db, max(5, min(args.repeats, 15))),
            "execution_task_create_cli": bench_task_create(db, args.task_samples),
            "limits": [
                "Synthetic English-token corpus; does not measure Korean morphology or semantic retrieval.",
                "Single-run CI timings are directional; compare repeated runs on the same runner class.",
                "FTS5 direct query is warmed once before timed samples; p95 uses nearest-rank percentile.",
                "No autonomous research, external-provider latency, Drive sync, concurrency, or LLM quality is measured.",
                "No pass/fail performance threshold is set before a stable baseline exists.",
            ],
        }

    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
