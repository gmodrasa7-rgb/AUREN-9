# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed to support long-running work across conversations and tools.

## Current implementation status
- Architecture and governance documentation: present.
- SQLite schema v2: source/claim/evidence/memory/task/evaluation plus discovery candidates and ingestion audit runs.
- Local Python CLI: manual records, FTS5 search, integrity checks.
- Metadata discovery: bounded OpenAlex and Crossref search; results remain PENDING candidates.
- Tests: schema, FTS5, foreign keys, append-only log, candidate deduplication.
- Not implemented: scheduled discovery, automatic GPT review, MCP server, hosted database, ChatGPT synchronization, automatic candidate acceptance.

## Architecture
- `core/`: constitution and operating rules
- `memory/`: semantic, episodic, procedural, negative, and temporal memory
- `research/`: source, claim, evidence, and discovery guidance
- `database/`: SQLite schema and database guidance
- `tools/`: local knowledge-base and discovery CLIs
- `tests/`: automated tests
- `automation/`: orchestration status and rollout plan
- `evaluation/`: quality, safety, reliability, and cost tests
- `security/`: permissions, prompt-injection, and data-handling rules
- `changelog/`: durable change history

## Quick start
```bash
python tools/auren_kb.py init
python tools/auren_discovery.py discover --query "agent memory" --provider all --limit 10
python tools/auren_discovery.py list --status PENDING
python tools/auren_kb.py search --query "memory"
python tools/auren_kb.py check
python -m unittest discover -s tests -v
```

Requires Python 3.10+ and SQLite with FTS5. No third-party Python packages are required.

## Evidence states
Use explicit states: `OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Change policy
Prefer additive, reviewable changes. Preserve raw sources and historical decisions. Do not publish secrets, personal sensitive data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and merging changes from other repositories require explicit authorization.

See [core/constitution.md](core/constitution.md), [core/operating_principles.md](core/operating_principles.md), [database/README.md](database/README.md), and [research/DISCOVERY.md](research/DISCOVERY.md).
