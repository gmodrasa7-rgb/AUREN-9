# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed for long-running work across conversations and tools.

## Implemented
- SQLite schema v8: sources, claims, evidence, five memory classes, task state, evaluations, ingestion runs, candidate queue, and adjudication ledger.
- Local Python CLI: manual source/claim/evidence entry, FTS5 search, integrity checks, source discovery review, and rule-based claim-evidence adjudication.
- Bounded metadata discovery from OpenAlex and Crossref; provider total counts are checked and incomplete/unknown single-page coverage is recorded PARTIAL; new records remain PENDING.
- Adaptive research-session ledger (schema v4) with append-only query-resolution ledger (schema v5): query roles/history, result deduplication, manual study keys, citation links, and search review diagnostics.
- Source audit ledger (schema v6): append-only source lineage, SHA-256 metadata snapshots, and human-reviewed correction/retraction observations.
- Discovery includes OpenAlex pulled works in search and distinguishes retraction from withdrawal/removal; Crossref notice→original DOI direction is preserved. Candidate acceptance creates pending status observations without auto-changing canonical source status.
- Retrieval evaluation utility: `python tools/auren_eval.py` calculates retrieval, contradiction, source-independence, citation-support, and benchmark claim-label metrics when their corresponding human labels exist.
- IVS-0R receipt gate: `python tools/auren_receipt.py --input receipt.json` validates query completion states and claim-evidence links/locators; independence assertions require reviewed source-cluster IDs.
- Bounded exponential retry/backoff, persistent six-hour SQLite response cache, and cross-process provider request pacing for OpenAlex/Crossref.
- GitHub Actions CI for unit tests and Python compilation.

## Not implemented
- Hosted or synchronized database.
- Scheduled recurring discovery.
- Automatic GPT/LLM claim extraction or semantic/NLI verification.
- MCP integration or automatic ChatGPT memory synchronization.
- Autonomous promotion of research claims.

## Quick start
```bash
python tools/auren_kb.py init
python tools/auren_discovery.py discover --query "agent memory" --provider all --limit 10
python tools/auren_discovery.py list --status PENDING
python tools/auren_research.py create --question "research question"
python tools/auren_research.py add-query --session SESSION_ID --query "search terms" --provider all --role DISCOVERY
python tools/auren_discovery.py discover --query "search terms" --provider all --session SESSION_ID --query-id QUERY_ID
python tools/auren_research.py report --session SESSION_ID
python tools/auren_kb.py search --query "memory"
python tools/auren_kb.py adjudicate --claim CLAIM_ID
python tools/auren_kb.py adjudications --state PROPOSED
python -m unittest discover -s tests -v
```

Requires Python 3.10+ and SQLite with FTS5. No third-party Python packages are required.

## Research workflow
- For technical, scientific, design, and failure-analysis questions, search prior art and real implementations before inventing a solution.
- Use the [web-first research strategy](research/WEB_FIRST_RESEARCH_STRATEGY_KO.md) for query roles, citation expansion, counter-evidence, conservative stopping review, and efficiency measurement.
- Web search is not mandatory for pure calculation, formal proof, creative work, or cases where external information adds no value.
- Search frequency is not a quality metric; claims require source attribution and the search ledger does not prove literature saturation.
- Use [Web Research Execution Standard v2](research/WEB_RESEARCH_EXECUTION_STANDARD_V2.md) for completion states, query receipts, claim-to-evidence traceability, source independence, stopping rules, failure recovery, privacy, and adversarial tests.
- See the [IVS-0R web research audit (2026-12-04)](research/IVS0R_WEB_RESEARCH_AUDIT_2026-12-04.md) for recovered failures, competing hypotheses, reverse/reverse-again analysis, exact changes, validation gates, and HOLD decisions.

## Web research reliability (schema v8)

The adaptive research-session ledger (v4-v5) is extended by schema v6-v8:
- Append-only source lineage relations (same-study reports, versions, citations, corrections, retractions).
- SHA-256 content snapshots that store hashes and byte lengths rather than copyrighted full text.
- Provider correction/retraction observations kept separate from canonical source status; human review is required.
- Persistent provider response cache (six-hour default) with API-key redaction; schema v8 adds fenced SQLite request leases and shared Retry-After backoff.
- Bounded exponential retry/backoff for transient OpenAlex/Crossref HTTP and network failures.
- Provider-reported total count is compared with returned records; one-page results remain PARTIAL when the total is not exhausted or unavailable.
- Source audit CLI: `python tools/auren_source_audit.py --help`.

Before schema changes, create and verify a backup with `python tools/auren_backup.py backup --db auren.sqlite --out backups/auren-backup.sqlite` and `python tools/auren_backup.py verify --backup backups/auren-backup.sqlite`. Restore only to a new path with `python tools/auren_backup.py restore --backup backups/auren-backup.sqlite --to recovery/auren-restored.sqlite`. The backup manifest records the actual maximum `schema_migrations.version` separately from SQLite `PRAGMA user_version`; restore refuses to overwrite an existing target. Then run `python tools/auren_kb.py init`, `python tools/auren_kb.py check`, and the full unittest suite. Backups remain local unless separately copied to an approved independent destination. Schema changes are additive; no source status or claim is automatically promoted.

See [Web Research Reliability v1](research/WEB_RESEARCH_RELIABILITY_V1.md), [Retrieval Evaluation Protocol v1](research/RETRIEVAL_EVALUATION_PROTOCOL_V1.md), and [Web Research Execution Standard v2](research/WEB_RESEARCH_EXECUTION_STANDARD_V2.md), plus the [IVS-0R audit](research/IVS0R_WEB_RESEARCH_AUDIT_2026-12-04.md).

## Human Expert Research Intelligence Framework (HRIF) v1.2.0

- [HRIF v1.2.0 specification](research/HUMAN_EXPERT_RESEARCH_METHODS_V1_2.md)
- [HRIF evidence ledger v1.2.0](research/HUMAN_EXPERT_RESEARCH_METHODS_EVIDENCE_V1_2.json) — 23 evidence records
- [HRIF benchmark protocol v0.2](research/HRIF_BENCHMARK_PROTOCOL_V0_2.md)
- [HRIF changelog](research/HRIF_CHANGELOG.md)
- Deterministic manifest/claim-axis validator: `python tools/auren_hrif.py --input hrif-manifest.json --task-set frozen_tasks.json`
- HRIF 1.2.0 retires scalar L1-L5 grading and uses five orthogonal evidence axes. Validator success is structural only; `--task-set` additionally verifies byte identity. Neither proves truth, novelty, or field validity.
- Claim/evidence linkage: when claims and an evidence ledger are supplied together, every claim must link valid ledger IDs, disclose relation/rationale, and record counter-evidence review.
- Status: EXPERIMENTAL_SPECIFICATION_CANDIDATE; exact-head CI and independent review required.

## Evidence states
`OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Safety and change policy
Preserve raw sources and historical decisions. Do not publish secrets, sensitive personal data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and cross-repository merges require explicit authorization.

See [database/README.md](database/README.md), [research/DISCOVERY.md](research/DISCOVERY.md), and [research/ADJUDICATION.md](research/ADJUDICATION.md).
