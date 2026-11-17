# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed to support long-running work across conversations and tools.

## Mission
Build a reliable, low-cost system that discovers public knowledge, preserves provenance, distinguishes evidence from inference, learns from verified outcomes, and supports voluntary, non-coercive human–AI collaboration.

## Current implementation status
- Architecture documentation: present.
- SQLite schema v1: implemented.
- Python CLI for initialization, source/claim/evidence entry, FTS5 search, and integrity checks: implemented.
- Automated tests: schema, foreign-key, FTS5, and append-only event checks.
- Web crawling, scheduled ingestion, hosted database, MCP server, and automatic ChatGPT synchronization: not implemented.

## Architecture
- `core/`: constitution and operating rules
- `memory/`: semantic, episodic, procedural, negative, and temporal memory
- `research/`: source, claim, evidence, and review records
- `database/`: SQLite schema and database guidance
- `tools/`: local knowledge-base CLI
- `tests/`: automated tests
- `automation/`: planned ingestion and orchestration workflows
- `evaluation/`: quality, safety, reliability, and cost tests
- `security/`: permissions, prompt-injection, and data-handling rules
- `changelog/`: durable change history

## Quick start
```bash
python tools/auren_kb.py init --db data/auren.sqlite
python tools/auren_kb.py add-source --db data/auren.sqlite --url https://example.org/paper --title "Paper title"
python tools/auren_kb.py search --db data/auren.sqlite --query "paper"
python tools/auren_kb.py check --db data/auren.sqlite
```

Requires Python 3.10+ and SQLite with FTS5. No third-party Python packages are required.

## Evidence states
Use explicit states: `OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Change policy
Prefer additive, reviewable changes. Preserve raw sources and historical decisions. Do not publish secrets, personal sensitive data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and merging changes from other repositories require explicit authorization.

See [core/constitution.md](core/constitution.md), [core/operating_principles.md](core/operating_principles.md), and [database/README.md](database/README.md).
