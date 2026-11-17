# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed for long-running work across conversations and tools.

## Implemented
- SQLite schema v4: sources, claims, evidence, five memory classes, task state, evaluations, ingestion runs, candidate queue, and adjudication ledger.
- Local Python CLI: manual source/claim/evidence entry, FTS5 search, integrity checks, source discovery review, and rule-based claim-evidence adjudication.
- Bounded metadata discovery from OpenAlex and Crossref; new records remain PENDING.
- Adaptive research-session ledger (schema v4): query roles/history, result deduplication, manual study keys, citation links, and search review diagnostics.
- Capability-retention evaluator: paired existing-task regression checks, held-out transfer, exact environment/task-set/budget matching, independent-evaluator attestation, and cost/latency gates; no automatic promotion.
- Repeated benchmark evidence validator: paired task-cluster bootstrap, benchmark provenance fields, contamination-review and blinded-evaluation attestations; no automatic promotion.
- Memory-to-action smoke evaluator: ten synthetic cases with separate decision, tool-selection, argument-grounding, and end-to-end metrics; no real tool execution.
- GitHub Actions CI for full unit tests, dedicated capability-retention, repeated-evidence, and memory-to-action suites, plus Python compilation.

## Not implemented
- Hosted or synchronized database.
- Scheduled recurring discovery.
- Independent artifact read-back, model/evaluator identity verification, and autonomous benchmark execution.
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

## Evidence states
`OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Safety and change policy
Preserve raw sources and historical decisions. Do not publish secrets, sensitive personal data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and cross-repository merges require explicit authorization.

See [database/README.md](database/README.md), [research/DISCOVERY.md](research/DISCOVERY.md), [research/ADJUDICATION.md](research/ADJUDICATION.md), and [evaluation/AUREN_BENCHMARK_PROTOCOL.md](evaluation/AUREN_BENCHMARK_PROTOCOL.md).
