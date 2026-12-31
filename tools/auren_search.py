"""Shared SQLite FTS5 retrieval with a conservative Korean particle fallback.

The fallback runs only after an exact MATCH returns zero rows and only for
plain-text queries. FTS operators and malformed expressions are never rewritten.
"""
from __future__ import annotations

import re
import sqlite3


def _plain_prefix_query(query: str) -> str | None:
    if not isinstance(query, str) or not query.strip():
        return None
    # Restrict rewriting to whitespace-separated Unicode word tokens.
    # Quoting each token keeps reserved FTS5 words from becoming operators.
    if not re.fullmatch(r"[\w가-힣]+(?:\s+[\w가-힣]+)*", query.strip(), flags=re.UNICODE):
        return None
    terms = re.findall(r"[\w가-힣]+", query.strip(), flags=re.UNICODE)
    if not terms or any(term.upper() in {"AND", "OR", "NOT", "NEAR"} for term in terms):
        return None
    return " AND ".join(f'"{term.replace(chr(34), chr(34) * 2)}"*' for term in terms)


def search_research_fts(con: sqlite3.Connection, query: str, limit: int = 10):
    """Return (rows, strategy); propagate FTS syntax errors without masking them."""
    if limit < 1:
        raise ValueError("limit must be >= 1")
    sql = (
        "SELECT entity_type,entity_id,title,"
        "snippet(research_fts,3,'[',']','…',16) AS snippet "
        "FROM research_fts WHERE research_fts MATCH ? ORDER BY rank LIMIT ?"
    )
    rows = con.execute(sql, (query, limit)).fetchall()
    if rows:
        return rows, "exact"
    fallback = _plain_prefix_query(query)
    if fallback is None:
        return rows, "exact"
    rows = con.execute(sql, (fallback, limit)).fetchall()
    return rows, "korean_prefix_fallback" if rows else "prefix_no_match"
