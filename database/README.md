# SQLite Knowledge Database

## Implemented in schema v1
- Sources with canonical URL, DOI uniqueness, version, license, content hash, publication/access dates, and correction/retraction status.
- Atomic claims with epistemic status, scope, confidence, and validity interval.
- Evidence linked to both claim and source, with support/contradict/qualify direction and precise locator.
- Five memory classes: semantic, episodic, procedural, negative, temporal.
- Decisions, resumable task checkpoints, evaluation measurements, and append-only change events.
- FTS5 full-text search over sources, claims, and memory items.

## CLI
Requires Python 3.10+ and a SQLite build with FTS5. No third-party Python packages are required.

```bash
python tools/auren_kb.py init --db data/auren.sqlite
python tools/auren_kb.py add-source --db data/auren.sqlite --url https://example.org/paper --title "Paper title" --summary "Abstract or concise summary"
python tools/auren_kb.py add-claim --db data/auren.sqlite --text "Atomic claim" --status HYPOTHESIS
python tools/auren_kb.py search --db data/auren.sqlite --query "memory"
python tools/auren_kb.py check --db data/auren.sqlite
python -m unittest discover -s tests -v
```

To attach evidence, use `add-evidence` with IDs returned by `add-source` and `add-claim`.

## Important limitations
- This is a local SQLite file created where the CLI runs. Committing the schema and CLI to GitHub does not create or synchronize a live database.
- The CLI records source metadata and user-supplied summaries; it does not crawl the web, fetch full text, or verify claims automatically.
- FTS5 `unicode61` is not a Korean morphological analyzer. Korean retrieval quality must be benchmarked separately.
- `change_events` is append-only, but automatic audit-event generation for every table mutation is not yet implemented.
- URL normalization beyond trimming whitespace, DOI resolution, source version comparison, backups, and concurrent multi-writer handling remain future work.
