#!/usr/bin/env python3
"""Read-only, provenance-aware retrieval from an existing AUREN SQLite database.

This utility never initializes, migrates, or writes to the database. It searches
FTS5 first, then uses bounded LIKE fallbacks for legacy/unindexed records.
"""
import argparse
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import quote


def connect_read_only(db_path):
    path = Path(db_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError("Database does not exist: " + str(path))
    uri = "file:" + quote(str(path), safe="/") + "?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    return con


def _fts_queries(query):
    cleaned = query.replace('"', '""').strip()
    if not cleaned:
        return []
    terms = re.findall(r"[^\W_]+", query, flags=re.UNICODE)
    candidates = ['"' + cleaned + '"']
    if len(terms) > 1:
        candidates.append(" AND ".join('"' + t.replace('"', '""') + '"' for t in terms))
        candidates.append(" OR ".join('"' + t.replace('"', '""') + '"' for t in terms))
    return list(dict.fromkeys(candidates))


def _search_fts(con, query, limit):
    for expression in _fts_queries(query):
        try:
            rows = con.execute(
                "SELECT entity_type, entity_id, title, "
                "snippet(research_fts, 3, '[', ']', '…', 24) AS snippet "
                "FROM research_fts WHERE research_fts MATCH ? "
                "ORDER BY bm25(research_fts) LIMIT ?",
                (expression, limit),
            ).fetchall()
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc).lower():
                return []
            # A malformed/unsupported FTS expression is not allowed to stop
            # the safe fallback search.
            continue
        if rows:
            return [dict(row) for row in rows]
    return []


def _like_fallback(con, query, limit):
    terms = [t for t in re.findall(r"[^\W_]+", query, flags=re.UNICODE) if len(t) > 1]
    if not terms:
        terms = [query.strip()]
    terms = terms[:6]
    pattern = "%" + "%".join(terms) + "%"
    results = []
    probes = [
        ("memory", "memory_items", "memory_id", "title", "body",
         "memory_type, status, scope, confidence, valid_from, valid_until, created_at, updated_at"),
        ("claim", "claims", "claim_id", "claim_text", "scope",
         "epistemic_status AS status, confidence, valid_from, valid_until, created_at, updated_at"),
        ("source", "sources", "source_id", "title", "abstract_or_summary",
         "canonical_url, doi, source_type, status, published_at, accessed_at"),
        ("decision", "decisions", "decision_id", "subject", "rationale",
         "decision AS status, evidence_refs, created_at"),
        ("task", "tasks", "task_id", "title", "checkpoint",
         "status, next_action, updated_at"),
    ]
    for kind, table, id_col, title_col, body_col, extra in probes:
        try:
            rows = con.execute(
                "SELECT " + id_col + " AS entity_id, " + title_col +
                " AS title, " + body_col + " AS body, " + extra +
                " FROM " + table + " WHERE " + title_col + " LIKE ? OR " +
                body_col + " LIKE ? ORDER BY rowid DESC LIMIT ?",
                (pattern, pattern, limit),
            ).fetchall()
        except sqlite3.OperationalError:
            continue
        for row in rows:
            item = dict(row)
            body = str(item.pop("body", "") or "")
            item["entity_type"] = kind
            item["snippet"] = body[:360]
            results.append(item)
    return results[:limit]


def _enrich(con, results):
    for item in results:
        kind, entity_id = item.get("entity_type"), item.get("entity_id")
        if kind == "memory":
            row = con.execute(
                "SELECT memory_type, status, scope, confidence, valid_from, "
                "valid_until, created_at, updated_at FROM memory_items WHERE memory_id=?",
                (entity_id,),
            ).fetchone()
            if row:
                item["metadata"] = dict(row)
                item["provenance_warning"] = (
                    "The current schema has no source/session pointer for this memory item."
                )
        elif kind == "claim":
            row = con.execute(
                "SELECT epistemic_status, scope, confidence, valid_from, valid_until "
                "FROM claims WHERE claim_id=?", (entity_id,)
            ).fetchone()
            if row:
                item["metadata"] = dict(row)
                evidence = con.execute(
                    "SELECT e.direction, e.locator, e.excerpt_or_summary, "
                    "s.source_id, s.title, s.canonical_url, s.status AS source_status "
                    "FROM evidence e JOIN sources s ON s.source_id=e.source_id "
                    "WHERE e.claim_id=? ORDER BY e.created_at", (entity_id,)
                ).fetchall()
                item["evidence"] = [dict(x) for x in evidence]
        elif kind == "source":
            row = con.execute(
                "SELECT canonical_url, doi, source_type, status, published_at, accessed_at "
                "FROM sources WHERE source_id=?", (entity_id,)
            ).fetchone()
            if row:
                item["metadata"] = dict(row)
    return results


def recover(db_path, query, limit=10):
    if not query.strip():
        raise ValueError("Query must not be empty.")
    if not 1 <= limit <= 50:
        raise ValueError("Limit must be between 1 and 50.")
    con = connect_read_only(db_path)
    try:
        results = _search_fts(con, query, limit)
        if not results:
            results = _like_fallback(con, query, limit)
        results = _enrich(con, results)
        return {
            "query": query,
            "database": str(Path(db_path).expanduser().resolve()),
            "mode": "read_only",
            "result_count": len(results),
            "results": results,
            "limitations": [
                "Retrieval is lexical, not semantic; synonyms and paraphrases may be missed.",
                "The v3 memory_items schema does not preserve originating conversation/file identifiers.",
                "A retrieved record is a candidate memory, not proof that its contents remain current.",
                "No result means not found in this database, not proof that the information never existed.",
            ],
        }
    finally:
        con.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/auren.sqlite")
    parser.add_argument("--query", required=True)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    try:
        print(json.dumps(recover(args.db, args.query, args.limit),
                         ensure_ascii=False, indent=2))
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(2, "memory recovery failed: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
