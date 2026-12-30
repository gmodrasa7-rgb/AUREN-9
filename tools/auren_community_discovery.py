#!/usr/bin/env python3
"""Bounded, metadata-only discovery from public developer communities into AUREN's review queue."""
import argparse
import hashlib
import ipaddress
import json
import sqlite3
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"
UA = "AUREN-9-community-discovery/0.1 (public metadata research)"
MAX_LIMIT = 25


def connect(path):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def ensure_db(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as con:
        con.executescript(SCHEMA.read_text(encoding="utf-8"))


def get_json(url, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def get_text(url, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/atom+xml, application/xml"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8")


def arxiv(query, limit, timeout):
    params = urllib.parse.urlencode({
        "search_query": 'all:"' + query + '"',
        "start": 0,
        "max_results": limit,
        "sortBy": "lastUpdatedDate",
        "sortOrder": "descending",
    })
    xml_text = get_text("https://export.arxiv.org/api/query?" + params, timeout)
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml_text)
    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    results = []
    for entry in root.findall("atom:entry", ns):
        url = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
        if not url:
            continue
        title = " ".join((entry.findtext("atom:title", default="", namespaces=ns) or "").split())
        abstract = " ".join((entry.findtext("atom:summary", default="", namespaces=ns) or "").split())
        authors = ", ".join(
            (author.findtext("atom:name", default="", namespaces=ns) or "").strip()
            for author in entry.findall("atom:author", ns)
        )
        arxiv_id = url.rstrip("/").rsplit("/", 1)[-1]
        results.append(candidate(
            "arxiv", arxiv_id, title, url,
            entry.findtext("atom:updated", default="", namespaces=ns),
            authors, abstract,
            {"published": entry.findtext("atom:published", default="", namespaces=ns),
             "categories": [item.attrib.get("term", "") for item in entry.findall("atom:category", ns)],
             "comment": entry.findtext("arxiv:comment", default="", namespaces=ns)},
        ))
    return [item for item in results if item]


def clean_text(value, limit=12000):
    if not isinstance(value, str):
        return ""
    return value[:limit]


class DiscoveryResults(list):
    """Normalized candidates plus provider-level completeness warnings."""
    def __init__(self, items=(), warnings=()):
        super().__init__(items)
        self.warnings = list(warnings)


def candidate(provider, provider_id, title, url, published="", authors="", abstract="", raw=None, doi=None):
    if not provider_id or not title or not url:
        return None
    return {
        "provider": provider,
        "provider_id": str(provider_id),
        "doi": doi,
        "title": clean_text(title, 1000),
        "url": url,
        "published": str(published or ""),
        "authors": clean_text(authors, 2000),
        "abstract": clean_text(abstract),
        "raw": raw or {},
    }


def github_issues(query, limit, timeout):
    params = urllib.parse.urlencode({"q": query + " type:issue", "sort": "updated", "order": "desc", "per_page": limit})
    data = get_json("https://api.github.com/search/issues?" + params, timeout)
    results = []
    for item in data.get("items", []):
        repo_url = item.get("repository_url", "")
        repo_name = repo_url.rsplit("/", 2)[-2:] if repo_url else []
        results.append(candidate(
            "github_issues", ("/".join(repo_name) + "#" + str(item.get("number"))) if repo_name else item.get("html_url"),
            item.get("title"), item.get("html_url"), item.get("updated_at"),
            item.get("user", {}).get("login", ""), "",
            {"state": item.get("state"), "labels": [x.get("name") for x in item.get("labels", [])],
             "comments": item.get("comments"), "repository_url": repo_url, "raw_url": item.get("url")}
        ))
    warnings = ["GitHub Search API marked results incomplete"] if data.get("incomplete_results") is True else []
    return DiscoveryResults((x for x in results if x), warnings)


def github_repositories(query, limit, timeout):
    params = urllib.parse.urlencode({"q": query, "sort": "updated", "order": "desc", "per_page": limit})
    data = get_json("https://api.github.com/search/repositories?" + params, timeout)
    results = []
    for item in data.get("items", []):
        results.append(candidate(
            "github_repositories", item.get("full_name"), item.get("full_name"), item.get("html_url"),
            item.get("updated_at"), item.get("owner", {}).get("login", ""),
            item.get("description", ""),
            {"stars": item.get("stargazers_count"), "forks": item.get("forks_count"),
             "language": item.get("language"), "license": (item.get("license") or {}).get("spdx_id"),
             "archived": item.get("archived"), "default_branch": item.get("default_branch")}
        ))
    warnings = ["GitHub Search API marked results incomplete"] if data.get("incomplete_results") is True else []
    return DiscoveryResults((x for x in results if x), warnings)


def hackernews(query, limit, timeout):
    params = urllib.parse.urlencode({"query": query, "tags": "story", "hitsPerPage": limit})
    data = get_json("https://hn.algolia.com/api/v1/search?" + params, timeout)
    results = []
    for item in data.get("hits", []):
        object_id = str(item.get("objectID", ""))
        url = item.get("url") or ("https://news.ycombinator.com/item?id=" + object_id)
        results.append(candidate(
            "hackernews", object_id, item.get("title") or item.get("story_title"), url,
            item.get("created_at"), item.get("author", ""),
            "",
            {"points": item.get("points"), "num_comments": item.get("num_comments"),
             "hn_url": "https://news.ycombinator.com/item?id=" + object_id}
        ))
    return [x for x in results if x]


def stackoverflow(query, limit, timeout):
    params = urllib.parse.urlencode({
        "order": "desc", "sort": "relevance", "q": query, "site": "stackoverflow",
        "pagesize": limit
    })
    data = get_json("https://api.stackexchange.com/2.3/search/advanced?" + params, timeout)
    results = []
    for item in data.get("items", []):
        qid = str(item.get("question_id", ""))
        tags = item.get("tags", [])
        results.append(candidate(
            "stackoverflow", qid, item.get("title"), item.get("link"),
            datetime.fromtimestamp(item.get("creation_date", 0), timezone.utc).isoformat(),
            item.get("owner", {}).get("display_name", ""), "",
            {"score": item.get("score"), "answer_count": item.get("answer_count"),
             "is_answered": item.get("is_answered"), "tags": tags,
             "last_activity_date": item.get("last_activity_date")}
        ))
    backoff = data.get("backoff")
    if isinstance(backoff, int) and 0 < backoff <= 2:
        time.sleep(backoff)
    return [x for x in results if x]


def discourse(query, limit, timeout, base_url):
    parsed = urllib.parse.urlsplit(base_url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Discourse URL must be an HTTPS origin without embedded credentials")
    if parsed.query or parsed.fragment:
        raise ValueError("Discourse URL must not contain query or fragment components")
    try:
        ipaddress.ip_address(parsed.hostname)
    except ValueError:
        pass
    else:
        raise ValueError("Discourse URL must use a hostname, not an IP literal")
    if parsed.hostname.lower() == "localhost" or parsed.hostname.lower().endswith((".localhost", ".local")):
        raise ValueError("Local Discourse hosts are not allowed")
    base = base_url.rstrip("/")
    params = urllib.parse.urlencode({"q": query})
    data = get_json(base + "/search.json?" + params, timeout)
    results = []
    for item in data.get("topics", [])[:limit]:
        slug = item.get("slug", "")
        topic_id = item.get("id")
        url = base + "/t/" + slug + "/" + str(topic_id)
        results.append(candidate(
            "discourse:" + urllib.parse.urlparse(base).netloc, topic_id,
            item.get("title"), url, item.get("last_posted_at") or item.get("created_at"),
            "", item.get("excerpt") or "",
            {"posts_count": item.get("posts_count"), "reply_count": item.get("reply_count"),
             "views": item.get("views"), "category_id": item.get("category_id")}
        ))
    return [x for x in results if x]


PROVIDERS = {
    "arxiv": arxiv,
    "github_issues": github_issues,
    "github_repositories": github_repositories,
    "hackernews": hackernews,
    "stackoverflow": stackoverflow,
    # Discourse intentionally disabled until DNS-pinned, redirect-safe transport exists.
}


def run(args):
    ensure_db(args.db)
    providers = list(PROVIDERS) if args.provider == "all" else [args.provider]
    summaries = []
    for provider in providers:
        run_id = "run_" + uuid.uuid4().hex[:20]
        fetched = inserted = 0
        error = ""
        status = "RUNNING"
        with connect(args.db) as con:
            con.execute(
                "INSERT INTO ingestion_runs(run_id,provider,query,status,requested_limit) VALUES(?,?,?,?,?)",
                (run_id, provider, args.query, status, args.limit)
            )
        try:
            items = PROVIDERS[provider](args.query, args.limit, args.timeout)
            warnings = getattr(items, "warnings", [])
            fetched = len(items)
            with connect(args.db) as con:
                for item in items:
                    candidate_id = "cand_" + hashlib.sha256(
                        (item["provider"] + "|" + item["provider_id"]).encode()
                    ).hexdigest()[:24]
                    cur = con.execute(
                        """INSERT OR IGNORE INTO source_candidates
                        (candidate_id,provider,provider_id,doi,title,landing_url,published_at,authors,abstract,raw_json)
                        VALUES(?,?,?,?,?,?,?,?,?,?)""",
                        (candidate_id, item["provider"], item["provider_id"], item["doi"],
                         item["title"], item["url"], item["published"], item["authors"],
                         item["abstract"], json.dumps(item["raw"], ensure_ascii=False))
                    )
                    inserted += cur.rowcount
            status = "PARTIAL" if warnings else "SUCCEEDED"
            error = "; ".join(warnings)
        except Exception as exc:
            error = type(exc).__name__ + ": " + str(exc)[:500]
            status = "FAILED"
        with connect(args.db) as con:
            con.execute(
                "UPDATE ingestion_runs SET status=?,fetched_count=?,inserted_count=?,error=?,finished_at=? WHERE run_id=?",
                (status, fetched, inserted, error, datetime.now(timezone.utc).isoformat(), run_id)
            )
        summaries.append({"provider": provider, "status": status, "fetched": fetched,
                          "new_candidates": inserted, "error": error})
    output = {"query": args.query, "limit_per_provider": args.limit, "runs": summaries}
    rendered = json.dumps(output, ensure_ascii=False, indent=2)
    print(rendered)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    if all(item["status"] == "FAILED" for item in summaries):
        raise SystemExit(1)


def list_candidates(args):
    ensure_db(args.db)
    with connect(args.db) as con:
        rows = con.execute(
            """SELECT candidate_id,provider,doi,title,landing_url,published_at,review_status
            FROM source_candidates WHERE review_status=? ORDER BY discovered_at DESC LIMIT ?""",
            (args.status, args.limit)
        ).fetchall()
    print(json.dumps([dict(row) for row in rows], ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    discover = sub.add_parser("discover")
    discover.add_argument("--db", default="data/auren.sqlite")
    discover.add_argument("--query", required=True)
    discover.add_argument("--provider", choices=["all", *PROVIDERS.keys()], default="all")
    discover.add_argument("--limit", type=int, default=10)
    discover.add_argument("--timeout", type=int, default=20)
    discover.add_argument("--output", default="")
    discover.set_defaults(func=run)
    listing = sub.add_parser("list")
    listing.add_argument("--db", default="data/auren.sqlite")
    listing.add_argument("--status", choices=["PENDING", "ACCEPTED", "REJECTED", "DUPLICATE"], default="PENDING")
    listing.add_argument("--limit", type=int, default=20)
    listing.set_defaults(func=list_candidates)
    args = parser.parse_args()
    if hasattr(args, "query") and not 1 <= len(args.query.strip()) <= 300:
        parser.error("--query must contain between 1 and 300 non-whitespace characters")
    if hasattr(args, "limit") and not 1 <= args.limit <= MAX_LIMIT:
        parser.error("--limit must be between 1 and 25")
    if hasattr(args, "timeout") and not 3 <= args.timeout <= 60:
        parser.error("--timeout must be between 3 and 60 seconds")
    args.func(args)


if __name__ == "__main__":
    main()
