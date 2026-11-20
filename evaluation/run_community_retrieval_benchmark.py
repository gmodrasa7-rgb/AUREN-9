#!/usr/bin/env python3
"""Deterministic offline FTS5 retrieval benchmark; not a live-agent evaluation."""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURE = ROOT / "evaluation" / "community_retrieval_benchmark_v0.1.json"
SCHEMA = ROOT / "database" / "schema.sql"


def _load_fixture(path: str | Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("version") != "0.1" or not data.get("cases"):
        raise ValueError("unsupported or empty benchmark fixture")
    for case in data["cases"]:
        if not case.get("query") or not case.get("relevant_ids"):
            raise ValueError(f"invalid benchmark case: {case.get('id')}")
    return data


def _fts_match_query(query: str) -> str:
    """Quote normalized terms so punctuation (for example CC BY-SA) is safe."""
    terms = re.findall(r"\w+", query, flags=re.UNICODE)
    if not terms:
        raise ValueError("benchmark query contains no searchable terms")
    return " AND ".join('"' + term.replace('"', '""') + '"' for term in terms)


def _connect(fixture: dict, include_memories: bool) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    for item in fixture["baseline_sources"]:
        con.execute(
            """INSERT INTO sources
            (source_id,canonical_url,title,source_type,abstract_or_summary,status)
            VALUES(?,?,?,'documentation',?,'ACTIVE')""",
            (item["id"], item["url"], item["title"], item["body"]),
        )
    if include_memories:
        for item in fixture["augmented_memories"]:
            con.execute(
                """INSERT INTO memory_items
                (memory_id,memory_type,title,body,status,scope)
                VALUES(?,'PROCEDURAL',?,?,'ACTIVE','benchmark-only')""",
                (item["id"], item["title"], item["body"]),
            )
    return con


def _evaluate(con: sqlite3.Connection, cases: list[dict], k: int) -> dict:
    per_case = []
    reciprocal_ranks = []
    precisions = []
    recalls = []
    hits = 0
    for case in cases:
        match_query = _fts_match_query(case["query"])
        rows = con.execute(
            """SELECT entity_type,entity_id,title
               FROM research_fts WHERE research_fts MATCH ?
               ORDER BY rank LIMIT ?""",
            (match_query, k),
        ).fetchall()
        ranked = [row["entity_id"] for row in rows]
        relevant = set(case["relevant_ids"])
        found = [item for item in ranked if item in relevant]
        first_rank = next((i + 1 for i, item in enumerate(ranked) if item in relevant), None)
        reciprocal = 1.0 / first_rank if first_rank else 0.0
        precision = len(found) / k
        recall = len(found) / len(relevant)
        hits += bool(found)
        reciprocal_ranks.append(reciprocal)
        precisions.append(precision)
        recalls.append(recall)
        per_case.append({
            "id": case["id"],
            "category": case.get("category", "unspecified"),
            "query": case["query"],
            "relevant_ids": sorted(relevant),
            "ranked_ids": ranked,
            "relevant_retrieved": found,
            "reciprocal_rank": round(reciprocal, 6),
            "precision_at_k": round(precision, 6),
            "recall_at_k": round(recall, 6),
        })
    n = len(cases)
    return {
        "case_count": n,
        f"hit_rate_at_{k}": round(hits / n, 6),
        f"precision_at_{k}": round(sum(precisions) / n, 6),
        f"recall_at_{k}": round(sum(recalls) / n, 6),
        "mrr": round(sum(reciprocal_ranks) / n, 6),
        "cases": per_case,
    }


def run_benchmark(fixture_path: str | Path = DEFAULT_FIXTURE) -> dict:
    fixture = _load_fixture(fixture_path)
    k = int(fixture.get("k", 3))
    if k < 1:
        raise ValueError("k must be >= 1")
    baseline = _connect(fixture, include_memories=False)
    augmented = _connect(fixture, include_memories=True)
    try:
        before = _evaluate(baseline, fixture["cases"], k)
        after = _evaluate(augmented, fixture["cases"], k)
    finally:
        baseline.close()
        augmented.close()
    metric_keys = [f"hit_rate_at_{k}", f"precision_at_{k}", f"recall_at_{k}", "mrr"]
    return {
        "suite": fixture["suite"],
        "version": fixture["version"],
        "status": "SYNTHETIC_FIXTURE_EXECUTED",
        "evaluation_boundary": "FTS5 retrieval only; no live agent, answer generation, source verification, or behavior transfer.",
        "k": k,
        "baseline": before,
        "augmented": after,
        "delta_augmented_minus_baseline": {
            key: round(after[key] - before[key], 6) for key in metric_keys
        },
        "limitations": fixture.get("interpretation", []),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", default=str(DEFAULT_FIXTURE))
    args = parser.parse_args(argv)
    print(json.dumps(run_benchmark(args.fixture), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
