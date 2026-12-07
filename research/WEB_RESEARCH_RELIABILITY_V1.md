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
python tools/auren_source_audit.py review-status --check-id CHECK_ID --decision ACCEPTED
python tools/auren_source_audit.py report --source SOURCE_ID
```

Snapshots store SHA-256 and byte length, not copyrighted full text. Keep permitted source material in its lawful location. Status checks are observations only and default to PENDING review. Use `review-status` to accept/reject the observation; the source status and claims are never changed automatically. This CLI records supplied provider observations; it does not yet query provider status APIs itself.

## Verification boundary
- This branch adds schema and unit-test definitions; GitHub Actions results must be checked after push.
- Unit tests cover schema creation, append-only protection, and no automatic retraction promotion.
- No live provider status check, full-text fetch, search saturation proof, or scientific quality score is claimed.
- Existing adaptive search session functionality remains the preferred base; do not recreate it.


## Provider reliability controls (schema v7)

- Provider JSON GET responses are cached in SQLite for six hours by default (environment variable AUREN_PROVIDER_CACHE_TTL, in seconds). Cache keys are SHA-256 of the exact request URL; stored display URLs redact API keys and tokens.
- SQLite BEGIN IMMEDIATE reservations coordinate a conservative single in-flight request per provider across local processes, with provider-specific minimum intervals. This is local-database coordination, not a distributed lock across separate devices or databases.
- Crossref uses a conservative 1 request/second public interval or 0.34 seconds with CROSSREF_MAILTO; OpenAlex uses 0.1 seconds without a key or 1/30 seconds with a key. These are ceilings chosen below documented provider limits, not a guarantee against provider-side policy changes.
- Retry-After and bounded exponential retry remain active. Cache failures do not silently return expired data.
- On candidate acceptance, explicit OpenAlex/Crossref update metadata is copied into source_status_checks as a pending observation. OpenAlex is_pulled=true alone maps to UNKNOWN, never automatically to RETRACTED. Crossref retraction/correction relations are recorded for human review.
- schema.sql applies schema v8 additively. v8 adds fenced provider leases and shared retry-after coordination; existing local databases still require backup, migration, PRAGMA integrity_check, and PRAGMA foreign_key_check. Existing local databases still require backup, migration, PRAGMA integrity_check, and PRAGMA foreign_key_check.


## Retraction relationship direction correction (2026-12-03)

- OpenAlex discovery explicitly sets include_pulled=true because pulled works are excluded from default search/list results. is_pulled is not synonymous with retracted; is_retracted is evaluated separately, and pulled-only records remain UNKNOWN.
- Crossref update-to belongs to the notice/update record and points to the target DOI. The target/original record's updated-by points back to the notice. A notice is never marked RETRACTED merely because its update-to type is retraction.
- When both DOI records are already accepted, AUREN records a directed source_relations edge from the notice to the target (RETRACTS, CORRECTS, or VERSION_OF). If the target has not yet been accepted, the raw metadata remains available for later review; no unresolved FK edge is fabricated.
- Crossref update metadata can be incomplete. Absence of update-to/updated-by is not proof that a paper is safe; independent Retraction Watch and publisher checks remain necessary.


## Primary references reviewed

- OpenAlex API authentication and rate limits: https://help.openalex.org/api/authentication/
- OpenAlex result paging: https://help.openalex.org/api/paging/
- OpenAlex pulled-work semantics and known coverage gaps: https://help.openalex.org/data/works/pulled/
- Crossref REST API access, rate limits, caching, and polite pool: https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/
- Crossref Retraction Watch API field direction: https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/
- Crossref registering updates and notice/original relationship: https://www.crossref.org/documentation/register-maintain-records/maintaining-your-metadata/registering-updates/
- PRESS 2015 search-strategy review: https://pubmed.ncbi.nlm.nih.gov/27005575/
- PRISMA-S 16-item search reporting extension: https://www.prisma-statement.org/prisma-search
- Multidimensional RAG evaluation review (retrieval relevance, faithfulness, correctness, citation quality): https://link.springer.com/article/10.1007/s42979-026-05134-x

These sources define operational guardrails, not guarantees that any single provider's metadata is complete or current. Crossref and OpenAlex should be treated as independent observations, not a complete registry of all editorial updates.


## 2026-12-07 integration status

The clean-main integration candidate PR #60 includes schema v8, the bounded OpenAlex/Crossref retry/cache/lease work, source lineage and status observations, retrieval evaluation, and the standalone IVS-0R receipt validator. CI on head `6f1a9b939bf311414f280539602f197242badb11` passed 97 unit tests, including a synthetic v3-to-v8 migration preservation test, immutable Action SHA verification, and compileall. This is a branch result, not a main-branch release. Real provider recall, general web-search ingestion, persistent page-level resume, and multi-device synchronization remain unverified or unimplemented.
