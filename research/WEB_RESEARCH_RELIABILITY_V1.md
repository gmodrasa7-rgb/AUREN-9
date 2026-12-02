# AUREN-9 Web Research Reliability v1

This package extends the adaptive research-session branch without replacing schema v3-v5 or changing existing claim/source promotion rules.

## Scope
- Preserve existing research sessions, query roles, citation links, failure-resolution ledger, and PENDING candidate queue.
- Add schema v6 append-only source lineage, content-hash snapshots, and correction/retraction observations.
- Keep provider observations separate from the canonical `sources.status`; no automated status changes or claim promotion.
- Require human-reviewed relations for duplicate reports, same-study reports, corrections, retractions, citations, and versions.

## Apply
The v6 SQL is included at the end of `database/schema.sql`. Run the existing initializer against a backup first:
```bash
cp data/auren.sqlite data/auren.sqlite.pre-v6.bak
python tools/auren_kb.py init
python tools/auren_kb.py check
python -m unittest discover -s tests -v
```
The schema uses `CREATE TABLE/INDEX/TRIGGER IF NOT EXISTS` and `INSERT OR IGNORE`; existing v3-v5 rows are not rewritten.

## Source audit CLI
```bash
python tools/auren_source_audit.py snapshot --source SOURCE_ID --kind METADATA --content "exact captured metadata"
python tools/auren_source_audit.py relation --source SOURCE_ID --target OTHER_SOURCE_ID --relation SAME_STUDY_REPORT --notes "reviewed shared cohort"
python tools/auren_source_audit.py status-check --source SOURCE_ID --provider Crossref --status RETRACTED --details "provider notice observed; verify original notice"
python tools/auren_source_audit.py report --source SOURCE_ID
```

Snapshots store SHA-256 and byte length, not copyrighted full text. Keep permitted source material in its lawful location. Status checks are observations only and default to PENDING review. A reported retraction does not mutate the source status or claims.

## Verification boundary
- This branch adds schema and unit-test definitions; GitHub Actions results must be checked after push.
- Unit tests cover schema creation, append-only protection, and no automatic retraction promotion.
- No live provider status check, full-text fetch, search saturation proof, or scientific quality score is claimed.
- Existing adaptive search session functionality remains the preferred base; do not recreate it.
