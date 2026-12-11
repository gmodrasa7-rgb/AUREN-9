#!/usr/bin/env python3
"""Evaluate AUREN SQLite FTS5 retrieval against privately curated JSONL qrels.

This measures retrieval only. It does not score answer generation or autonomous
research. Query and relevance labels are supplied by the benchmark owner.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sqlite3
import statistics
import tempfile
import time
from collections import defaultdict
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fts_storage_bytes(con: sqlite3.Connection, table_prefix: str) -> int | None:
    """Return FTS5 shadow-table bytes via dbstat, or None if unavailable."""
    try:
        row = con.execute(
            "SELECT sum(pgsize) FROM dbstat WHERE name GLOB ?",
            (table_prefix + "_*",),
        ).fetchone()
        return int(row[0]) if row and row[0] is not None else 0
    except sqlite3.DatabaseError:
        return None


def check_fts5_integrity(db_path: Path) -> dict:
    """Run FTS5's write-command integrity check on a disposable DB snapshot.

    The source database is opened read-only and never receives the integrity
    command. The SQLite backup API creates a consistent snapshot, including
    committed WAL content, before the check runs against the temporary copy.
    """
    with tempfile.TemporaryDirectory(prefix="auren-fts5-check-") as temp_dir:
        snapshot_path = Path(temp_dir) / "fts-check.sqlite"
        source = sqlite3.connect(
            f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True
        )
        try:
            with sqlite3.connect(snapshot_path) as snapshot:
                source.backup(snapshot)
        finally:
            source.close()
        try:
            with sqlite3.connect(snapshot_path) as check_db:
                check_db.execute(
                    "INSERT INTO research_fts(research_fts) VALUES('integrity-check')"
                )
                check_db.commit()
            return {"checked": True, "consistent": True, "error": None}
        except sqlite3.DatabaseError as exc:
            return {"checked": True, "consistent": False, "error": str(exc)}


def load_cases(path: Path) -> list[dict]:
    cases = []
    seen = set()
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                case = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSONL at line {line_number}: {exc}") from exc
            if not isinstance(case, dict):
                raise ValueError(f"line {line_number}: each JSONL record must be an object")
            required = {"case_id", "category", "query", "relevant_entity_ids"}
            missing = required - case.keys()
            if missing:
                raise ValueError(f"line {line_number}: missing fields {sorted(missing)}")
            if not all(isinstance(case[k], str) and case[k].strip() for k in ("case_id", "category", "query")):
                raise ValueError(f"line {line_number}: case_id/category/query must be non-empty strings")
            if case["case_id"] in seen:
                raise ValueError(f"line {line_number}: duplicate case_id {case['case_id']}")
            if "split_group_id" in case and (
                not isinstance(case["split_group_id"], str) or not case["split_group_id"].strip()
            ):
                raise ValueError(f"line {line_number}: split_group_id must be a non-empty string")
            if not isinstance(case["relevant_entity_ids"], list) or not all(
                isinstance(x, str) and x for x in case["relevant_entity_ids"]
            ):
                raise ValueError(f"line {line_number}: relevant_entity_ids must be a list of non-empty IDs")
            if not case["relevant_entity_ids"]:
                raise ValueError(f"line {line_number}: at least one relevant entity ID is required")
            if len(set(case["relevant_entity_ids"])) != len(case["relevant_entity_ids"]):
                raise ValueError(f"line {line_number}: relevant_entity_ids must be unique")
            if "judged_entity_ids" in case:
                judged = case["judged_entity_ids"]
                if not isinstance(judged, list) or not all(isinstance(x, str) and x for x in judged):
                    raise ValueError(f"line {line_number}: judged_entity_ids must be a list of non-empty IDs")
                if len(set(judged)) != len(judged):
                    raise ValueError(f"line {line_number}: judged_entity_ids must be unique")
                if not set(case["relevant_entity_ids"]).issubset(set(judged)):
                    raise ValueError(f"line {line_number}: judged_entity_ids must include every relevant ID")
            seen.add(case["case_id"])
            cases.append(case)
    if not cases:
        raise ValueError("dataset contains no cases")
    return cases


def score_case(
    relevant: set[str], retrieved: list[str], k: int,
    judged: set[str] | None = None,
    bpref_ranking: list[str] | None = None,
    bpref_ranking_depth: int | None = None,
) -> dict:
    top = retrieved[:k]
    if judged is None:
        # Legacy mode assumes the qrels are exhaustive for this query.
        hits = [1 if item in relevant else 0 for item in top]
        hit_count = sum(hits)
        reciprocal_rank = next((1.0 / (i + 1) for i, hit in enumerate(hits) if hit), 0.0)
        dcg = sum(hit / math.log2(i + 2) for i, hit in enumerate(hits))
        ideal_count = min(len(relevant), k)
        idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_count))
        return {
            "hit": int(hit_count > 0),
            "precision": hit_count / k,
            "recall": hit_count / len(relevant),
            "reciprocal_rank": reciprocal_rank,
            "ndcg": dcg / idcg if idcg else 0.0,
            "retrieved": len(retrieved),
            "relevant": len(relevant),
            "relevant_retrieved": hit_count,
            "judgment_mode": "EXHAUSTIVE_LEGACY_ASSUMPTION",
        }

    # In pooled/incomplete qrels, unjudged documents are excluded from
    # judged-ranking metrics. They are never silently treated as non-relevant.
    judged_nonrelevant = judged - relevant
    judged_top = [item for item in top if item in judged]
    judged_relevant = sum(item in relevant for item in judged_top)
    judged_hits = [1 if item in relevant else 0 for item in judged_top]
    judged_rr = next((1.0 / (i + 1) for i, hit in enumerate(judged_hits) if hit), 0.0)
    judged_dcg = sum(hit / math.log2(i + 2) for i, hit in enumerate(judged_hits))
    judged_ideal_count = min(len(relevant), k)
    judged_idcg = sum(1.0 / math.log2(i + 2) for i in range(judged_ideal_count))

    def bpref(ranking: list[str]) -> float:
        denominator = min(len(relevant), len(judged_nonrelevant))
        if not relevant:
            return 0.0
        nonrelevant_seen = 0
        total = 0.0
        retrieved_relevant = set()
        for item in ranking:
            if item in relevant:
                retrieved_relevant.add(item)
                total += max(0.0, 1.0 - nonrelevant_seen / denominator) if denominator else 1.0
            elif item in judged_nonrelevant:
                nonrelevant_seen += 1
        # Relevant documents not retrieved contribute zero, as in ranked retrieval.
        return total / len(relevant)

    # Standard bpref uses the full judged ranking, not the top-k window.
    # If no separate ranking is supplied, preserve the caller's available depth.
    full_ranking = retrieved if bpref_ranking is None else bpref_ranking
    judged_ranking = [item for item in full_ranking if item in judged]
    return {
        "hit": int(judged_relevant > 0),
        "precision": None,
        "recall": None,
        "reciprocal_rank": None,
        "ndcg": None,
        "known_positive_recall_at_k": judged_relevant / len(relevant) if relevant else 0.0,
        "judged_mrr_at_k": judged_rr,
        "judged_ndcg_at_k": judged_dcg / judged_idcg if judged_idcg else 0.0,
        "retrieved": len(retrieved),
        "relevant": len(relevant),
        "relevant_retrieved": judged_relevant,
        "judgment_mode": "INCOMPLETE_POOLED_JUDGMENTS",
        "judged_retrieved_at_k": len(judged_top),
        "unjudged_retrieved_at_k": len(top) - len(judged_top),
        "judgment_coverage_at_k": len(judged_top) / len(top) if top else 0.0,
        "judged_precision_at_k": judged_relevant / len(judged_top) if judged_top else 0.0,
        "precision_at_k_lower_bound": judged_relevant / k,
        "precision_at_k_upper_bound": (judged_relevant + len(top) - len(judged_top)) / k,
        "bpref_at_k": bpref([item for item in top if item in judged]),
        "bpref": bpref(judged_ranking),
        "bpref_ranking_depth": (
            len(full_ranking) if bpref_ranking_depth is None else bpref_ranking_depth
        ),
        "bpref_judged_ranking_depth": len(judged_ranking),
        "bpref_is_full_ranking": bpref_ranking is not None,
    }

def aggregate(rows: list[dict]) -> dict:
    metric_fields = (
        "hit", "precision", "recall", "reciprocal_rank", "ndcg",
        "known_positive_recall_at_k", "judged_mrr_at_k", "judged_ndcg_at_k",
        "judged_retrieved_at_k", "unjudged_retrieved_at_k",
        "judgment_coverage_at_k", "judged_precision_at_k",
        "precision_at_k_lower_bound", "precision_at_k_upper_bound",
        "bpref_at_k", "bpref",
    )
    modes = sorted({row.get("judgment_mode", "UNKNOWN") for row in rows})

    def summarize(group: list[dict]) -> dict:
        result = {"cases": len(group)}
        result["explicitly_judged_cases"] = sum(
            row.get("judgment_mode") == "INCOMPLETE_POOLED_JUDGMENTS" for row in group
        )
        result["legacy_binary_cases"] = sum(
            row.get("judgment_mode") == "EXHAUSTIVE_LEGACY_ASSUMPTION" for row in group
        )
        for field in metric_fields:
            values = [row[field] for row in group if field in row and row[field] is not None]
            if values:
                result[field] = round(statistics.mean(values), 6)
        result["judgment_modes"] = sorted({
            row.get("judgment_mode", "UNKNOWN") for row in group
        })
        return result

    if not rows:
        empty = summarize([])
        for field in metric_fields:
            empty.setdefault(field, 0.0 if field in (
                "hit", "precision", "recall", "reciprocal_rank", "ndcg"
            ) else None)
        empty["judgment_mode_breakdown"] = {}
        return empty

    result = summarize(rows)
    # Metrics with different denominators/assumptions are never blended across
    # exhaustive legacy qrels and incomplete pooled qrels.
    if len(modes) > 1:
        for field in (
            "hit", "precision", "recall", "reciprocal_rank", "ndcg",
            "known_positive_recall_at_k", "judged_mrr_at_k", "judged_ndcg_at_k",
            "judged_retrieved_at_k", "unjudged_retrieved_at_k",
            "judgment_coverage_at_k", "judged_precision_at_k",
            "precision_at_k_lower_bound", "precision_at_k_upper_bound",
            "bpref_at_k", "bpref",
        ):
            result.pop(field, None)
    result["judgment_mode_breakdown"] = {
        mode: summarize([row for row in rows if row.get("judgment_mode", "UNKNOWN") == mode])
        for mode in modes
    }
    return result

def _evaluate_snapshot(
    db_path: Path, dataset_path: Path, k: int = 10,
    compare_memory_isolated: bool = False,
) -> dict:
    if k < 1:
        raise ValueError("k must be >= 1")
    if not db_path.is_file():
        raise FileNotFoundError(f"database not found: {db_path}")
    cases = load_cases(dataset_path)
    con = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    isolated = None
    try:
        exists = con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='research_fts'"
        ).fetchone()
        if not exists:
            raise RuntimeError("database does not contain research_fts")
        memory_table = con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='memory_items'"
        ).fetchone()
        if not memory_table:
            raise RuntimeError("database does not contain memory_items")
        memory_rows = con.execute(
            "SELECT memory_id, title, body FROM memory_items"
        ).fetchall()
        memory_content = {
            row["memory_id"]: (row["title"], row["body"]) for row in memory_rows
        }
        known_memory_ids = set(memory_content)
        unknown_qrel_ids = sorted({
            entity_id
            for case in cases
            for entity_id in (
                case["relevant_entity_ids"] + case.get("judged_entity_ids", [])
            )
            if entity_id not in known_memory_ids
        })
        if unknown_qrel_ids:
            raise ValueError(
                "qrels reference memory IDs absent from memory_items: "
                + ", ".join(unknown_qrel_ids[:10])
            )
        indexed_memory_rows = con.execute(
            "SELECT entity_id, title, body FROM research_fts WHERE entity_type='memory'"
        ).fetchall()
        indexed_by_id = defaultdict(list)
        for row in indexed_memory_rows:
            indexed_by_id[row["entity_id"]].append((row["title"], row["body"]))
        indexed_memory_ids = set(indexed_by_id)
        duplicate_index_ids = sorted(
            entity_id for entity_id, rows in indexed_by_id.items() if len(rows) > 1
        )
        missing_index_ids = sorted(known_memory_ids - indexed_memory_ids)
        orphan_index_ids = sorted(indexed_memory_ids - known_memory_ids)
        stale_index_ids = sorted(
            entity_id
            for entity_id in known_memory_ids & indexed_memory_ids
            if any(
                indexed_content != memory_content[entity_id]
                for indexed_content in indexed_by_id[entity_id]
            )
        )
        fts5_internal_check = check_fts5_integrity(db_path)
        index_integrity = {
            "memory_count": len(known_memory_ids),
            "indexed_memory_count": len(indexed_memory_ids),
            "missing_index_ids": missing_index_ids,
            "orphan_index_ids": orphan_index_ids,
            "duplicate_index_ids": duplicate_index_ids,
            "stale_index_ids": stale_index_ids,
            "fts5_internal_check": fts5_internal_check,
            "consistent": not (
                missing_index_ids or orphan_index_ids or duplicate_index_ids or stale_index_ids
            ) and fts5_internal_check["consistent"],
        }
        shared_index_storage_bytes = fts_storage_bytes(con, "research_fts")
        isolated = None
        isolated_build_ms = None
        isolated_storage_bytes = None
        isolated_latencies = []
        if compare_memory_isolated:
            isolated_build_started = time.perf_counter()
            isolated = sqlite3.connect(":memory:")
            isolated.execute(
                "CREATE VIRTUAL TABLE memory_only_fts USING "
                "fts5(entity_id UNINDEXED, title, body, tokenize='unicode61')"
            )
            isolated.executemany(
                "INSERT INTO memory_only_fts(entity_id,title,body) VALUES(?,?,?)",
                [
                    (memory_id, title or "", body or "")
                    for memory_id, (title, body) in sorted(memory_content.items())
                ],
            )
            isolated_build_ms = (time.perf_counter() - isolated_build_started) * 1000
            isolated_storage_bytes = fts_storage_bytes(isolated, "memory_only_fts")
        all_rows = []
        categories = defaultdict(list)
        errors = []
        isolated_errors = []
        latencies = []
        for case in cases:
            started = time.perf_counter()
            judged_ids = (
                set(case["judged_entity_ids"])
                if "judged_entity_ids" in case else None
            )
            try:
                query_sql = (
                    "SELECT entity_id FROM research_fts "
                    "WHERE entity_type='memory' AND research_fts MATCH ? "
                    "ORDER BY rank, entity_id"
                )
                retrieved = []
                bpref_ranking = []
                bpref_depth = 0
                limit_sql = "" if judged_ids is not None else " LIMIT ?"
                params = (case["query"],) if judged_ids is not None else (case["query"], k)
                for result_row in con.execute(query_sql + limit_sql, params):
                    entity_id = result_row["entity_id"]
                    bpref_depth += 1
                    if len(retrieved) < k:
                        retrieved.append(entity_id)
                    if judged_ids is not None and entity_id in judged_ids:
                        bpref_ranking.append(entity_id)
                error = None
            except sqlite3.DatabaseError as exc:
                retrieved = []
                bpref_ranking = None
                bpref_depth = 0
                error = str(exc)
                errors.append({
                    "case_id": case["case_id"],
                    "error_type": type(exc).__name__,
                    "error": error,
                })
            latencies.append((time.perf_counter() - started) * 1000)
            metrics_for_case = score_case(
                set(case["relevant_entity_ids"]), retrieved, k, judged_ids,
                bpref_ranking=bpref_ranking if judged_ids is not None else None,
                bpref_ranking_depth=bpref_depth,
            )
            row = {
                "case_id": case["case_id"],
                "category": case["category"],
                "split_group_id": case.get("split_group_id"),
                "metrics": metrics_for_case,
                "judgment_status": (
                    "EXPLICIT_JUDGMENTS" if judged_ids is not None
                    else "UNSPECIFIED_LEGACY_BINARY"
                ),
                "retrieved_entity_ids": retrieved,
                "error": error,
            }
            if isolated is not None and error is None:
                isolated_started = time.perf_counter()
                try:
                    isolated_retrieved = []
                    isolated_bpref = []
                    isolated_depth = 0
                    isolated_limit = "" if judged_ids is not None else " LIMIT ?"
                    isolated_params = (
                        (case["query"],) if judged_ids is not None
                        else (case["query"], k)
                    )
                    isolated_sql = (
                        "SELECT entity_id FROM memory_only_fts "
                        "WHERE memory_only_fts MATCH ? ORDER BY rank, entity_id"
                    )
                    for isolated_row in isolated.execute(isolated_sql + isolated_limit, isolated_params):
                        entity_id = isolated_row["entity_id"] if isinstance(isolated_row, sqlite3.Row) else isolated_row[0]
                        isolated_depth += 1
                        if len(isolated_retrieved) < k:
                            isolated_retrieved.append(entity_id)
                        if judged_ids is not None and entity_id in judged_ids:
                            isolated_bpref.append(entity_id)
                    isolated_metrics = score_case(
                        set(case["relevant_entity_ids"]), isolated_retrieved, k, judged_ids,
                        bpref_ranking=isolated_bpref if judged_ids is not None else None,
                        bpref_ranking_depth=isolated_depth,
                    )
                    row["memory_isolated_retrieved_entity_ids"] = isolated_retrieved
                    row["memory_isolated_metrics"] = isolated_metrics
                    row["top_k_order_changed"] = retrieved != isolated_retrieved
                except sqlite3.DatabaseError as exc:
                    row["memory_isolated_error"] = str(exc)
                    isolated_errors.append({
                        "case_id": case["case_id"],
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                    })
                finally:
                    isolated_elapsed = (time.perf_counter() - isolated_started) * 1000
                    isolated_latencies.append(isolated_elapsed)
                    row["memory_isolated_latency_ms"] = round(isolated_elapsed, 3)
            all_rows.append(row)
            categories[case["category"]].append(row["metrics"])
    finally:
        con.close()
        if isolated is not None:
            isolated.close()

    successful_rows = [row for row in all_rows if row["error"] is None]
    # End-to-end metrics include failed queries as misses; successful-only metrics
    # isolate ranking quality from execution reliability.
    metrics = aggregate([row["metrics"] for row in all_rows])
    metrics["attempted_cases"] = len(all_rows)
    metrics["successful_cases"] = len(successful_rows)
    metrics["retrieval_errors"] = len(errors)
    metrics["retrieval_error_rate"] = round(len(errors) / len(all_rows), 6)
    successful_metrics = aggregate([row["metrics"] for row in successful_rows])
    successful_metrics["retrieval_errors"] = 0
    metrics["latency_ms_median"] = round(statistics.median(latencies), 3)
    metrics["latency_ms_p95_nearest_rank"] = round(
        sorted(latencies)[max(0, math.ceil(0.95 * len(latencies)) - 1)], 3
    )
    metrics["k"] = k
    return {
        "benchmark": "AUREN-9_PRIVATE_CONVERSATION_RETRIEVAL",
        "version": 2,
        "scope": "FTS5 memory-filtered retrieval over a shared FTS5 table; exhaustive legacy qrels use standard metrics; explicitly incomplete pooled qrels exclude unjudged documents from judged-ranking metrics and report known-positive recall; no answer-generation or autonomous-agent score",
        "database_sha256": sha256_file(db_path),
        "dataset_sha256": sha256_file(dataset_path),
        "metrics": metrics,
        "successful_retrieval_metrics": successful_metrics,
        "memory_isolated_comparison": {
            "enabled": compare_memory_isolated,
            "tokenizer": "unicode61",
            "corpus": "memory_items only; ephemeral in-memory FTS5 index",
            "cases_compared": sum("memory_isolated_metrics" in row for row in all_rows),
            "top_k_order_changed_cases": sum(row.get("top_k_order_changed", False) for row in all_rows),
            "errors": isolated_errors,
            "metrics": aggregate([
                row["memory_isolated_metrics"] for row in all_rows
                if "memory_isolated_metrics" in row
            ]) if compare_memory_isolated else None,
        },
        "index_performance": {
            "shared_index_storage_bytes": shared_index_storage_bytes,
            "shared_query_latency_ms": {
                "attempted_cases": len(latencies),
                "median": round(statistics.median(latencies), 3) if latencies else None,
                "p95_nearest_rank": round(sorted(latencies)[max(0, math.ceil(.95 * len(latencies)) - 1)], 3) if latencies else None,
            },
            "memory_isolated": {
                "index_storage_bytes": isolated_storage_bytes,
                "build_latency_ms": round(isolated_build_ms, 3) if isolated_build_ms is not None else None,
                "query_latency_ms": {
                    "attempted_cases": len(isolated_latencies),
                    "median": round(statistics.median(isolated_latencies), 3) if isolated_latencies else None,
                    "p95_nearest_rank": round(sorted(isolated_latencies)[max(0, math.ceil(.95 * len(isolated_latencies)) - 1)], 3) if isolated_latencies else None,
                },
                "query_errors": len(isolated_errors),
            } if compare_memory_isolated else None,
            "storage_measurement": "SQLite dbstat shadow-table page bytes; null means dbstat unavailable",
        },
        "index_integrity": index_integrity,
        "judgment_summary": {
            "explicitly_judged_cases": sum(
                row["judgment_status"] == "EXPLICIT_JUDGMENTS" for row in all_rows
            ),
            "legacy_binary_cases": sum(
                row["judgment_status"] == "UNSPECIFIED_LEGACY_BINARY" for row in all_rows
            ),
        },
        "by_category": {
            name: {
                **aggregate([row["metrics"] for row in rows]),
                "successful_retrieval_metrics": aggregate([
                    row["metrics"] for row in rows if row["error"] is None
                ]),
                "retrieval_errors": sum(row["error"] is not None for row in rows),
                "retrieval_error_rate": round(
                    sum(row["error"] is not None for row in rows) / len(rows), 6
                ),
            }
            for name, rows in sorted(
                ((name, [row for row in all_rows if row["category"] == name])
                 for name in categories),
                key=lambda item: item[0],
            )
        },
        "errors": errors,
        "cases": all_rows,
    }



def evaluate(
    db_path: Path, dataset_path: Path, k: int = 10,
    compare_memory_isolated: bool = False,
) -> dict:
    """Evaluate one immutable SQLite snapshot, including committed WAL state."""
    db_path = Path(db_path)
    if not db_path.is_file():
        raise FileNotFoundError(f"database not found: {db_path}")
    with tempfile.TemporaryDirectory(prefix="auren-memory-eval-") as temp_dir:
        snapshot_path = Path(temp_dir) / "benchmark-snapshot.sqlite"
        source = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
        try:
            with sqlite3.connect(snapshot_path) as snapshot:
                source.backup(snapshot)
        finally:
            source.close()
        # The evaluator hashes and reads this same immutable snapshot. This
        # includes committed WAL transactions and prevents read/hash races.
        return _evaluate_snapshot(
            snapshot_path, dataset_path, k,
            compare_memory_isolated=compare_memory_isolated,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True,
                        help="Private JSONL with case_id, category, query, relevant_entity_ids; optional judged_entity_ids")
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--compare-memory-isolated", action="store_true",
        help="compare shared-index retrieval with an ephemeral memory-only FTS5 index",
    )
    args = parser.parse_args()
    result = evaluate(
        args.db, args.dataset, args.k,
        compare_memory_isolated=args.compare_memory_isolated,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": (
            "COMPLETED_WITH_ERRORS"
            if result["errors"] or not result["index_integrity"]["consistent"]
            else "COMPLETED"
        ),
        "metrics": result["metrics"],
        "by_category": result["by_category"],
        "output": str(args.output),
    }, ensure_ascii=False, indent=2))
    # Query failures or a stale/corrupt memory index make the evaluation incomplete.
    return 1 if result["errors"] or not result["index_integrity"]["consistent"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
