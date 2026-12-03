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

## Evidence states
`OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Safety and change policy
Preserve raw sources and historical decisions. Do not publish secrets, sensitive personal data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and cross-repository merges require explicit authorization.

See [database/README.md](database/README.md), [research/DISCOVERY.md](research/DISCOVERY.md), and [research/ADJUDICATION.md](research/ADJUDICATION.md).

## Long-running memory continuity

The schema-v3 continuity adapter is available at `tools/auren_continuity.py`. It refuses to create a missing database, checks exact v1-v3 history, required columns/triggers, SQLite integrity_check and foreign_key_check, and writes task checkpoints with append-only events in one transaction. Resume retrieval fails closed unless the task scope exactly matches an ACTIVE, currently valid memory. The `revise-memory` command atomically supersedes one ACTIVE memory and inserts its replacement. The `forget-memory` command redacts one row and removes its text from FTS retrieval, but is logical forgetting only: FTS5 shadow pages may retain old terms unless FTS5 secure-delete is enabled, and the command does not erase backups, WAL files, exports, duplicate records or other stores. The v3 schema still lacks normalized provenance/supersession relations. No DB migration or ChatGPT memory synchronization is performed. See `python tools/auren_continuity.py --help` and `tests/test_auren_continuity.py`.

Example checkpoint payload (pass as one shell argument):
```json
{"task_id":"research-001","title":"Memory audit","status":"RUNNING","objective":"Resume the audit without repeating verified work","next_action":"Run the next pending test","source_revision":"<exact-commit-sha>","scope":"PROJECT:AUREN","acceptance_criteria":["exact source revision recorded"],"completed":[],"failed":[],"decisions":[],"unresolved":[],"blockers":[]}
```


See [governance/AG_MEMORY_CONTINUITY_AND_FORGETTING_PROTOCOL_2026-12-03.md](governance/AG_MEMORY_CONTINUITY_AND_FORGETTING_PROTOCOL_2026-12-03.md) for the evidence-grounded design covering memory write/retrieval/revision/resumption failures, selective forgetting, evaluation gates, and the current implementation boundary. Use [governance/CONTINUITY_RECORD_TEMPLATE.md](governance/CONTINUITY_RECORD_TEMPLATE.md) as a manual checkpoint template. The adapter is a partial v3 runtime implementation; the protocol and template remain governance aids. See [governance/MEMORY_RELIABILITY_AND_NO_REGRESSION_GATES_2026-12-03.md](governance/MEMORY_RELIABILITY_AND_NO_REGRESSION_GATES_2026-12-03.md) for mandatory no-regression gates and unresolved limitations. CI success applies only to the exact tested commit; it is not proof of production data integrity or physical erasure.
