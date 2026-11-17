# SQLite Knowledge Database

## Implemented in schema v2
- Sources with canonical URL, DOI uniqueness, version, license, content hash, publication/access dates, and correction/retraction status.
- Atomic claims with epistemic status, scope, confidence, and validity interval.
- Evidence linked to claims and sources, with support/contradict/qualify direction and precise locator.
- Five memory classes: semantic, episodic, procedural, negative, temporal.
- Decisions, resumable task checkpoints, evaluation measurements, and append-only change events.
- `source_candidates`: unverified metadata discovered from external indexes; default status PENDING.
- `ingestion_runs`: provider/query/run status, counts, errors, and timestamps.
- FTS5 full-text search over sources, claims, and memory items.

## CLI
```bash
python tools/auren_kb.py init
python tools/auren_kb.py add-source --url https://example.org/paper --title "Paper title"
python tools/auren_discovery.py discover --query "agent memory" --provider all --limit 10
python tools/auren_discovery.py list --status PENDING
python tools/auren_kb.py search --query "memory"
python tools/auren_kb.py check
python -m unittest discover -s tests -v
```

Requires Python 3.10+ and SQLite with FTS5. No third-party Python packages are required.

## Limitations
- The SQLite file is local to the machine running the CLI; GitHub stores code/schema, not a live synchronized database.
- Discovery stores metadata candidates only; it does not download full text, validate peer review, establish truth, or automatically promote candidates.
- FTS5 `unicode61` is not a Korean morphological analyzer; Korean retrieval requires a dedicated benchmark.
- Change-event rows are append-only, but automatic audit-event generation for every table mutation is not yet implemented.
- URL normalization, cross-provider DOI consolidation, backup automation, and multi-writer concurrency controls remain future work.
