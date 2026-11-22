# AG Community Discovery

## Scope
`tools/auren_community_discovery.py` performs bounded, metadata-only searches against public developer/community APIs and stores results as `PENDING` rows in the existing `source_candidates` review queue.

Supported providers:
- GitHub issue search
- GitHub repository search
- Hacker News Algolia search
- Stack Exchange / Stack Overflow advanced question search
- Optional Discourse instance search (only the explicitly supplied public instance URL)

No credentials, third-party Python packages, full-text scraping, auto-acceptance, or automatic truth promotion are used. Each provider attempt is recorded in `ingestion_runs`, including failures. Duplicate provider identifiers are ignored by the database constraint.

## Usage
```bash
python tools/auren_kb.py init
python tools/auren_community_discovery.py discover --query "agent memory" --provider all --limit 10
python tools/auren_community_discovery.py list --status PENDING --limit 30
# After independently reviewing a candidate and its original source:
python tools/auren_discovery.py accept --candidate-id cand_ID
python tools/auren_community_discovery.py discover --query "agent memory" --provider discourse --discourse-url https://meta.discourse.org
```

Each provider is capped at 25 results and each HTTP request has a bounded timeout. `all` runs the four global providers sequentially. Discourse is included only when a URL is explicitly supplied. Search results are discovery leads, not evidence of correctness or quality; inspect original threads, code, dates, authorship, and context before accepting any source. The existing `auren_discovery.py accept` command performs the explicit promotion from PENDING to the formal source table; acceptance is an administrative action, not a quality verdict.

## GitHub Actions
The `AG community discovery` workflow is manual-only (`workflow_dispatch`). It becomes manually runnable from the GitHub Actions tab after this pull request is merged into the default branch. It runs public API searches, stores the temporary SQLite database and JSON summary as a downloadable workflow artifact, and does not commit to the repository. No secret or paid API key is required. GitHub Actions quotas and retention policies still apply; this workflow does not schedule itself.

## Known limitations
- Public API ranking and rate limits can bias or truncate results.
- GitHub search is not a complete repository/issue index.
- Stack Exchange uses the Stack Overflow site parameter; additional sites need an explicit future option.
- Hacker News results are story metadata and may not include full discussion context.
- Discourse search support depends on public search access and instance policy.
- No semantic reranking, cross-provider entity resolution, scheduled crawl, LLM synthesis, or automatic source-quality score is implemented.
- The SQLite database is local to the runner or the machine executing the CLI; no remote live database sync is implemented.
