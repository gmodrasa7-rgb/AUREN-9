# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed for long-running work across conversations and tools.

## Implemented
- SQLite schema v3: sources, claims, evidence, five memory classes, task state, evaluations, ingestion runs, candidate queue, and adjudication ledger.
- Local Python CLI: manual source/claim/evidence entry, FTS5 search, integrity checks, source discovery review, and rule-based claim-evidence adjudication.
- Bounded metadata discovery from OpenAlex and Crossref; new records remain PENDING.
- GitHub Actions CI for unit tests and Python compilation.
- AG evolution P0: task lifecycle, experience recording/search, strategy candidates with cross-task verification gate, verified strategy reuse, and evaluation comparison.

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
python tools/auren_evolution.py task-create --title "Research task" --next-action "Set baseline"
python tools/auren_evolution.py experience-search --query "research baseline"
python -m unittest discover -s tests -v
```

Requires Python 3.10+ and SQLite with FTS5. No third-party Python packages are required.

## Evidence states
`OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Safety and change policy
Preserve raw sources and historical decisions. Do not publish secrets, sensitive personal data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and cross-repository merges require explicit authorization.

See [database/README.md](database/README.md), [research/DISCOVERY.md](research/DISCOVERY.md), [research/ADJUDICATION.md](research/ADJUDICATION.md), and [research/AG_EVOLVE_P0_IMPLEMENTATION.md](research/AG_EVOLVE_P0_IMPLEMENTATION.md).
