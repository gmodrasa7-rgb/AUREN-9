# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed for long-running work across conversations and tools.

## Implemented
- SQLite schema v9: core knowledge base, source discovery, claim-evidence adjudication with immutable claim/evidence snapshots, adaptive research sessions, append-only query resolutions, and append-only source lineage.
- Local Python CLI: manual source/claim/evidence entry, FTS5 search, integrity checks, source discovery review, and rule-based claim-evidence adjudication.
- Schema v10 local synchronization primitives: transactional outbox, idempotent receiver inbox, durable receipts, expiring delivery leases, retry state, and conflict quarantine. `check` audits outbox/inbox/receipt consistency.
- Bounded metadata discovery from OpenAlex and Crossref; new records remain PENDING.
- Adaptive research-session ledger (schema v4), query-resolution ledger (schema v5), and source-lineage links (schema v6), evidence snapshots (schema v7), and claim-definition snapshots (schema v8), sealed adjudication manifests and source-state snapshots (schema v9): query roles/history, result deduplication, manual study keys, citation links, and search review diagnostics.
- GitHub Actions CI for unit tests and Python compilation.

## Not implemented
- Hosted or automatically connected cross-repository database; v10 provides local primitives only.
- Network transport, remote receiver deployment, automated retries/backoff scheduling, cross-repository owner mapping, and multi-device synchronization.
- Scheduled recurring discovery.
- Automatic GPT/LLM claim extraction or semantic/NLI verification.
- MCP integration or automatic ChatGPT memory synchronization.
- Autonomous promotion of research claims.

## Research workflow
- For technical, scientific, design, and failure-analysis questions, search prior art and real implementations before inventing a solution.
- Use the [Prior-Art Case Review Protocol](research/PRIOR_ART_CASE_REVIEW_PROTOCOL_KO.md) to structure the problem, compare direct and conditional analogues, search counterexamples, record transfer conditions, and preserve negative results.
- Use the [web-first research strategy](research/WEB_FIRST_RESEARCH_STRATEGY_KO.md) for query roles, citation expansion, counter-evidence, conservative stopping review, and efficiency measurement.
- Web search is not mandatory for pure calculation, formal proof, creative work, or cases where external information adds no value.
- Search frequency is not a quality metric; claims require source attribution and the search ledger does not prove literature saturation.
- The prior-art protocol is a human-applied procedure; the adaptive session ledger is an auditable metadata workflow. Neither automatically verifies scientific truth or transfers a solution.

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

## Evidence states
`OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Safety and change policy
Preserve raw sources and historical decisions. Do not publish secrets, sensitive personal data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and cross-repository merges require explicit authorization.

See [database/README.md](database/README.md), [research/DISCOVERY.md](research/DISCOVERY.md), and [research/ADJUDICATION.md](research/ADJUDICATION.md).
