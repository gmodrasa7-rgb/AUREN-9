# AG Community Discovery

## Scope
`tools/auren_community_discovery.py` performs bounded, metadata-only searches against public developer/community APIs and stores results as `PENDING` rows in the existing `source_candidates` review queue. It stores titles, canonical URLs, public author identifiers, dates, and bounded structural fields only; user-authored issue, question, story, and comment bodies are deliberately excluded.

Supported providers:
- GitHub issue search
- GitHub repository search
- Hacker News Algolia search
- Stack Exchange / Stack Overflow advanced question search
- Discourse is currently disabled pending DNS-pinned transport and redirect-target validation.

No credentials, third-party Python packages, full-text scraping, auto-acceptance, or automatic truth promotion are used. Each provider attempt is recorded in `ingestion_runs`, including failures. Duplicate provider identifiers are ignored by the database constraint.

## Usage
```bash
python tools/auren_kb.py init
python tools/auren_community_discovery.py discover --query "agent memory" --provider all --limit 10
python tools/auren_community_discovery.py list --status PENDING --limit 30
# After independently reviewing a candidate and its original source:
python tools/auren_discovery.py accept --candidate-id cand_ID
```

Each provider is capped at 25 results and each HTTP request has a bounded timeout. `all` runs the four global providers sequentially. Discourse is intentionally excluded until DNS rebinding and redirect-based SSRF defenses can be implemented and tested. The retained parser is not reachable through the CLI/provider registry. Search results are discovery leads, not evidence of correctness or quality. The collector does not ingest user-authored bodies; inspect original threads, code, dates, authorship, and context at the source before accepting any source. The existing `auren_discovery.py accept` command performs the explicit promotion from PENDING to the formal source table; acceptance is an administrative action, not a quality verdict.

## GitHub Actions
The `AG community discovery` workflow is manual-only (`workflow_dispatch`). It is manually runnable from the GitHub Actions tab on the default branch. It runs public API searches, stores the temporary SQLite database and JSON summary as a downloadable workflow artifact, and does not commit to the repository. No secret or paid API key is required. GitHub Actions quotas and retention policies still apply; this workflow does not schedule itself.

## Known limitations
- Public API ranking and rate limits can bias or truncate results.
- GitHub search is not a complete repository/issue index. The collector excludes pull requests from issue results and records the provider's `incomplete_results=true` signal as a `PARTIAL` ingestion run rather than a full success.
- Stack Exchange uses the Stack Overflow site parameter; additional sites need an explicit future option.
- Hacker News results are story metadata and may not include full discussion context.
- Discourse integration remains paused; no arbitrary host is contacted.
- No semantic reranking, cross-provider entity resolution, scheduled crawl, LLM synthesis, or automatic source-quality score is implemented.
- The SQLite database is local to the runner or the machine executing the CLI; no remote live database sync is implemented.
