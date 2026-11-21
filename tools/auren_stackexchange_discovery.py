#!/usr/bin/env python3
"""Bounded, attribution-aware discovery of public Stack Exchange questions.

This read-only connector stores reviewable candidates, not verified knowledge.
It preserves the per-post CC BY-SA license and attribution metadata and never
executes or renders community-supplied HTML.
"""
import argparse
import hashlib
import json
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

try:
    from .auren_db import preflight_schema_history
except ImportError:
    from auren_db import preflight_schema_history
ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"
API = "https://api.stackexchange.com/2.3/search/advanced"
USER_AGENT = "AUREN-9-AG-StackExchange-Discovery/0.1"
MAX_LIMIT = 10
MAX_BODY_CHARS = 1200
ALLOWED_LICENSES = {"CC BY-SA 2.5", "CC BY-SA 3.0", "CC BY-SA 4.0"}
SPECIAL_DOMAINS = {
    "stackoverflow": {"stackoverflow.com", "meta.stackoverflow.com"},
    "serverfault": {"serverfault.com"},
    "superuser": {"superuser.com"},
    "askubuntu": {"askubuntu.com"},
    "mathoverflow": {"mathoverflow.net"},
    "stackapps": {"stackapps.com"},
}


def connect(path):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def ensure_db(path):
    preflight_schema_history(path)
    if not SCHEMA.exists():
        raise FileNotFoundError(f"database schema not found: {SCHEMA}")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as con:
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("SQLite integrity_check failed")


def _request_json(url, timeout):
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"Stack Exchange API returned HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


def _iso_timestamp(value):
    if value is None:
        return None
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        return None
    try:
        return datetime.fromtimestamp(value, timezone.utc).isoformat()
    except (OverflowError, OSError, ValueError):
        return None


def _allowed_hosts(site):
    allowed = set(SPECIAL_DOMAINS.get(site, set()))
    allowed.add(f"{site}.stackexchange.com")
    allowed.add(f"{site}.com")
    return allowed


def _valid_owner_link(link, site):
    if not isinstance(link, str):
        return False
    parsed = urllib.parse.urlsplit(link)
    return (
        parsed.scheme == "https"
        and parsed.hostname is not None
        and parsed.hostname.lower() in _allowed_hosts(site)
        and not parsed.username
        and not parsed.password
    )


def _valid_link(link, site, question_id):
    if not isinstance(link, str):
        return False
    parsed = urllib.parse.urlsplit(link)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return False
    if parsed.hostname.lower() not in _allowed_hosts(site):
        return False
    return re.match(rf"^/questions/{question_id}(?:/|$)", parsed.path) is not None


def _candidate(item, site):
    if not isinstance(item, dict):
        return None
    question_id = item.get("question_id")
    title_value = item.get("title")
    body_value = item.get("body")
    link = item.get("link")
    license_value = item.get("content_license")
    if not isinstance(question_id, int) or isinstance(question_id, bool) or question_id < 1:
        return None
    if not isinstance(title_value, str) or not title_value.strip():
        return None
    if not isinstance(body_value, str):
        return None
    if license_value not in ALLOWED_LICENSES:
        return None
    if not _valid_link(link, site, question_id):
        return None

    owner = item.get("owner") or {}
    if not isinstance(owner, dict):
        owner = {}
    display_name = owner.get("display_name")
    if not isinstance(display_name, str):
        display_name = ""
    owner_link = owner.get("link")
    if not _valid_owner_link(owner_link, site):
        owner_link = ""
    owner_id = owner.get("user_id")
    if not isinstance(owner_id, int) or isinstance(owner_id, bool):
        owner_id = None

    tags = item.get("tags") or []
    if not isinstance(tags, list):
        tags = []
    tags = [tag for tag in tags if isinstance(tag, str)][:30]
    body = body_value.strip()
    excerpt = body[:MAX_BODY_CHARS]
    if len(body) > MAX_BODY_CHARS:
        excerpt += " [excerpt truncated]"

    safe = {
        "site": site,
        "post_type": "question",
        "question_id": question_id,
        "body_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "title": title_value.strip(),
        "link": link,
        "content_license": license_value,
        "created_at": _iso_timestamp(item.get("creation_date")),
        "last_activity_at": _iso_timestamp(item.get("last_activity_date")),
        "last_edit_at": _iso_timestamp(item.get("last_edit_date")),
        "score": item.get("score") if isinstance(item.get("score"), int) and not isinstance(item.get("score"), bool) else None,
        "answer_count": item.get("answer_count") if isinstance(item.get("answer_count"), int) and not isinstance(item.get("answer_count"), bool) else None,
        "accepted_answer_id": item.get("accepted_answer_id") if isinstance(item.get("accepted_answer_id"), int) and not isinstance(item.get("accepted_answer_id"), bool) else None,
        "is_answered": item.get("is_answered") if isinstance(item.get("is_answered"), bool) else None,
        "tags": tags,
        "author_display_name": display_name,
        "author_user_id": owner_id,
        "author_url": owner_link,
        "body_excerpt": excerpt,
        "source_kind": "stackexchange_question",
    }
    provider_id = f"{site}:question:{question_id}"
    return {
        "provider": "stackexchange",
        "provider_id": provider_id,
        "title": title_value.strip()[:500],
        "landing_url": link,
        "published_at": safe["created_at"],
        "authors": display_name,
        "abstract": excerpt,
        "raw_json": json.dumps(safe, ensure_ascii=False, separators=(",", ":")),
    }


def discover(db, query, site="stackoverflow", limit=5, timeout=15, request_json=None):
    if not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_LIMIT}")
    if not 3 <= timeout <= 30:
        raise ValueError("timeout must be between 3 and 30 seconds")
    if not isinstance(query, str) or not query.strip() or len(query) > 200:
        raise ValueError("query must contain 1–200 characters")
    if not isinstance(site, str) or not re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)*", site) or len(site) > 50:
        raise ValueError("site must be a valid Stack Exchange site slug")
    ensure_db(db)
    request_json = request_json or _request_json
    run_id = "run_" + uuid.uuid4().hex[:20]
    params = urllib.parse.urlencode({
        "site": site,
        "q": query.strip(),
        "pagesize": limit,
        "sort": "activity",
        "order": "desc",
        "filter": "withbody",
    })
    url = API + "?" + params
    started = datetime.now(timezone.utc).isoformat()
    run_query = f"site:{site} query:{query.strip()}"
    with connect(db) as con:
        con.execute(
            "INSERT INTO ingestion_runs(run_id,provider,query,status,requested_limit,started_at) VALUES(?,?,?,?,?,?)",
            (run_id, "stackexchange", run_query, "RUNNING", limit, started),
        )

    fetched = inserted = refreshed = skipped = 0
    status, error = "FAILED", ""
    quota_remaining = backoff_seconds = None
    has_more = False
    try:
        payload = request_json(url, timeout)
        if not isinstance(payload, dict):
            raise ValueError("Stack Exchange response must be a JSON object")
        if payload.get("error_id") is not None:
            raise ValueError(
                f"Stack Exchange API error {payload.get('error_id')}: "
                f"{str(payload.get('error_message', 'unknown error'))[:250]}"
            )
        items = payload.get("items")
        if not isinstance(items, list):
            raise ValueError("Stack Exchange response did not contain an items array")
        if len(items) > limit:
            raise ValueError("Stack Exchange response exceeded the requested result limit")
        fetched = len(items)
        quota_remaining = payload.get("quota_remaining")
        if not isinstance(quota_remaining, int) or isinstance(quota_remaining, bool):
            quota_remaining = None
        backoff_seconds = payload.get("backoff")
        if not isinstance(backoff_seconds, int) or isinstance(backoff_seconds, bool) or backoff_seconds < 0:
            backoff_seconds = None
        has_more = payload.get("has_more") if isinstance(payload.get("has_more"), bool) else False

        with connect(db) as con:
            for item in items:
                candidate = _candidate(item, site)
                if candidate is None:
                    skipped += 1
                    continue
                existing = con.execute(
                    """SELECT candidate_id,review_status,title,landing_url,published_at,authors,abstract,raw_json
                    FROM source_candidates WHERE provider=? AND provider_id=?""",
                    (candidate["provider"], candidate["provider_id"]),
                ).fetchone()
                if existing is None:
                    con.execute(
                        """INSERT INTO source_candidates
                        (candidate_id,provider,provider_id,title,landing_url,published_at,authors,abstract,raw_json)
                        VALUES(?,?,?,?,?,?,?,?,?)""",
                        (
                            "cand_" + hashlib.sha256((candidate["provider"] + ":" + candidate["provider_id"]).encode()).hexdigest()[:20],
                            candidate["provider"], candidate["provider_id"], candidate["title"],
                            candidate["landing_url"], candidate["published_at"], candidate["authors"],
                            candidate["abstract"], candidate["raw_json"],
                        ),
                    )
                    inserted += 1
                    continue

                old_raw = json.loads(existing["raw_json"])
                new_raw = json.loads(candidate["raw_json"])
                old_material = {
                    "title": existing["title"], "landing_url": existing["landing_url"],
                    "published_at": existing["published_at"], "authors": existing["authors"],
                    "abstract": existing["abstract"], "raw_json": old_raw,
                }
                new_material = {
                    "title": candidate["title"], "landing_url": candidate["landing_url"],
                    "published_at": candidate["published_at"], "authors": candidate["authors"],
                    "abstract": candidate["abstract"], "raw_json": new_raw,
                }
                if old_material != new_material:
                    before = {"review_status": existing["review_status"], **old_material}
                    after = {"review_status": "PENDING", **new_material}
                    con.execute(
                        """UPDATE source_candidates SET title=?,landing_url=?,published_at=?,authors=?,
                        abstract=?,raw_json=?,review_status='PENDING',
                        discovered_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                        WHERE candidate_id=?""",
                        (candidate["title"], candidate["landing_url"], candidate["published_at"],
                         candidate["authors"], candidate["abstract"], candidate["raw_json"],
                         existing["candidate_id"]),
                    )
                    con.execute(
                        """INSERT INTO change_events
                        (event_id,entity_type,entity_id,action,before_json,after_json,reason)
                        VALUES(?,?,?,?,?,?,?)""",
                        ("evt_" + uuid.uuid4().hex[:20], "source_candidate",
                         existing["candidate_id"], "SOURCE_REVISION_REFRESHED",
                         json.dumps(before, ensure_ascii=False, separators=(",", ":")),
                         json.dumps(after, ensure_ascii=False, separators=(",", ":")),
                         "Upstream Stack Exchange post changed; prior review invalidated and candidate returned to PENDING."),
                    )
                    # Invalidate any source previously promoted from this candidate.
                    promotions_table = con.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='candidate_promotions'"
                    ).fetchone()
                    if promotions_table:
                        promotions = con.execute(
                            "SELECT source_id FROM candidate_promotions WHERE candidate_id=?",
                            (existing["candidate_id"],),
                        ).fetchall()
                        for promotion in promotions:
                            source = con.execute(
                                "SELECT status FROM sources WHERE source_id=?",
                                (promotion["source_id"],),
                            ).fetchone()
                            if source and source["status"] == "ACTIVE":
                                con.execute(
                                    "UPDATE sources SET status='CORRECTED',updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE source_id=?",
                                    (promotion["source_id"],),
                                )
                                con.execute(
                                    """INSERT INTO change_events
                                    (event_id,entity_type,entity_id,action,before_json,after_json,reason)
                                    VALUES(?,?,?,?,?,?,?)""",
                                    ("evt_" + uuid.uuid4().hex[:20], "source",
                                     promotion["source_id"], "SOURCE_MARKED_CORRECTED",
                                     json.dumps({"status": "ACTIVE"}),
                                     json.dumps({"status": "CORRECTED"}),
                                     "Upstream Stack Exchange post changed; previously promoted source is no longer current."),
                                )
                    refreshed += 1
        status = "SUCCEEDED"
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, RuntimeError, OSError) as exc:
        error = f"{type(exc).__name__}: {str(exc)[:400]}"
    finally:
        with connect(db) as con:
            con.execute(
                "UPDATE ingestion_runs SET status=?,fetched_count=?,inserted_count=?,error=?,finished_at=? WHERE run_id=?",
                (status, fetched, inserted, error, datetime.now(timezone.utc).isoformat(), run_id),
            )
    return {
        "run_id": run_id, "provider": "stackexchange", "site": site, "status": status,
        "fetched": fetched, "new_candidates": inserted, "refreshed_candidates": refreshed,
        "skipped_items": skipped, "quota_remaining": quota_remaining,
        "backoff_seconds": backoff_seconds, "has_more": has_more, "error": error,
        "note": "Candidates remain PENDING. Preserve author, source URL and per-post CC BY-SA license; treat HTML as untrusted data.",
    }


def list_candidates(db, status="PENDING", limit=20):
    ensure_db(db)
    with connect(db) as con:
        rows = con.execute(
            """SELECT candidate_id,provider,provider_id,title,landing_url,published_at,authors,review_status
            FROM source_candidates WHERE provider='stackexchange' AND review_status=?
            ORDER BY discovered_at DESC LIMIT ?""",
            (status, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("discover")
    p.add_argument("--db", default="data/auren.sqlite")
    p.add_argument("--query", required=True)
    p.add_argument("--site", default="stackoverflow")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--timeout", type=int, default=15)
    p = sub.add_parser("list")
    p.add_argument("--db", default="data/auren.sqlite")
    p.add_argument("--status", choices=["PENDING", "ACCEPTED", "REJECTED", "DUPLICATE"], default="PENDING")
    p.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    if args.command == "discover":
        result = discover(args.db, args.query, args.site, args.limit, args.timeout)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if result["status"] != "SUCCEEDED":
            raise SystemExit(1)
        if result["backoff_seconds"]:
            print(f"API backoff required before another request: {result['backoff_seconds']} seconds")
    else:
        if not 1 <= args.limit <= 100:
            parser.error("--limit must be between 1 and 100")
        print(json.dumps(list_candidates(args.db, args.status, args.limit), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
