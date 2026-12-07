# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed for long-running work across conversations and tools.

## Implemented
- SQLite schema v3: sources, claims, evidence, five memory classes, task state, evaluations, ingestion runs, candidate queue, and adjudication ledger.
- Local Python CLI: manual source/claim/evidence entry, FTS5 search, integrity checks, source discovery review, and rule-based claim-evidence adjudication.
- Bounded metadata discovery from OpenAlex and Crossref; new records remain PENDING.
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
python tools/auren_kb.py search --query "memory"
python tools/auren_kb.py adjudicate --claim CLAIM_ID
python tools/auren_kb.py adjudications --state PROPOSED
python -m unittest discover -s tests -v
```

Requires Python 3.10+ and SQLite with FTS5. No third-party Python packages are required.

## Human Expert Research Intelligence Framework (HRIF) v1.1.0

- [HRIF v1.1.0 specification](research/HUMAN_EXPERT_RESEARCH_METHODS_V1.md)
- [HRIF evidence ledger](research/HUMAN_EXPERT_RESEARCH_METHODS_EVIDENCE_V1.json)
- [HRIF changelog](research/HRIF_CHANGELOG.md)
- [HRIF benchmark protocol v0.1](research/HRIF_BENCHMARK_PROTOCOL_V0_1.md)
- Status: DOCUMENTED_PROPOSAL; documentation-only, not implemented or independently benchmark-validated; benchmark protocol v0.1 is design-only.
- ACH is optional only; lateral source evaluation, PRESS-style search review, causal assumptions, forecast scoring, conditional expert intuition, and scientific-integrity checks are specified with evidence limits.
- HRIF 1.1.0 is a methodology-document version and does not change the current main-branch SQLite schema v3. PR #60 separately proposes schema v8 and remains unmerged. HRIF does not claim automatic canonical promotion.

## Evidence states
`OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Safety and change policy
Preserve raw sources and historical decisions. Do not publish secrets, sensitive personal data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and cross-repository merges require explicit authorization.

See [database/README.md](database/README.md), [research/DISCOVERY.md](research/DISCOVERY.md), and [research/ADJUDICATION.md](research/ADJUDICATION.md).
