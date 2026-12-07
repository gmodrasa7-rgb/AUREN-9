# SQLite Knowledge Database

## Schema v8
- Sources with DOI, URL, version, license, content hash, publication/access dates, and correction/retraction status.
- Atomic claims with epistemic status, scope, confidence, and validity interval.
- Evidence linked to claims and sources, with SUPPORTS/CONTRADICTS/QUALIFIES direction and locator.
- Five memory classes: semantic, episodic, procedural, negative, temporal.
- Decisions, task checkpoints, evaluations, and append-only change events.
- Discovery candidates and provider ingestion audit records.
- Adjudication proposals with evidence counts, verdict, limitations, and review state.
- Research sessions and append-only query-resolution ledger (v4-v5).
- Append-only source lineage, SHA-256 metadata snapshots, and reviewed correction/retraction observations (v6).
- Persistent provider response cache and local request pacing (v7), plus fenced leases and shared retry backoff (v8).
- FTS5 full-text search.

## Commands
```bash
python tools/auren_kb.py init
python tools/auren_backup.py backup --db auren.sqlite --out backups/auren-backup.sqlite
python tools/auren_backup.py verify --backup backups/auren-backup.sqlite
python tools/auren_backup.py restore --backup backups/auren-backup.sqlite --to recovery/auren-restored.sqlite
python tools/auren_kb.py add-claim --text "Claim" --status HYPOTHESIS
python tools/auren_kb.py add-source --url https://example.org --title "Source"
python tools/auren_kb.py add-evidence --claim CLAIM_ID --source SOURCE_ID --direction SUPPORTS --summary "Evidence summary"
python tools/auren_kb.py adjudicate --claim CLAIM_ID
python tools/auren_kb.py adjudications --state PROPOSED
python tools/auren_kb.py review-adjudication --id ADJ_ID --decision ACCEPTED --reason "Review notes"
python -m unittest discover -s tests -v
```

Requires Python 3.10+ and SQLite with FTS5; no third-party Python packages.

## Backup and migration safety
`tools/auren_backup.py` uses SQLite's online backup API, validates `integrity_check` and foreign keys, records SHA-256 and the actual maximum `schema_migrations.version`, and refuses to overwrite existing backup or restore paths. Restore is to a new path only. This does not create an off-device or cloud backup. Keep at least one verified copy on independent storage before changing the canonical database.

## Limits
The SQLite file is local to the machine running the CLI. GitHub stores source code and schema, not a live synchronized database. Discovery is metadata-only. Adjudication is transparent evidence-count triage, not truth scoring or scientific quality review. Claim status is never automatically changed by adjudication. Korean FTS5 retrieval requires separate benchmarking.
