# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed to support long-running work across conversations and tools.

## Mission
Build a reliable, low-cost system that discovers public knowledge, preserves provenance, distinguishes evidence from inference, learns from verified outcomes, and supports voluntary, non-coercive human–AI collaboration.

## Operating status
This repository is an initial architecture scaffold. It does **not** yet contain a running crawler, scheduled workflow, hosted database, MCP server, or automatic ChatGPT synchronization.

## Architecture
- `core/`: constitution and operating rules
- `memory/`: semantic, episodic, procedural, negative, and temporal memory specifications
- `research/`: source, claim, evidence, and review records
- `database/`: schema and migration documentation
- `automation/`: planned ingestion and orchestration workflows
- `evaluation/`: quality, safety, reliability, and cost tests
- `security/`: permissions, prompt-injection, and data-handling rules
- `changelog/`: durable change history

## Evidence states
Use explicit states: `OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Change policy
Prefer additive, reviewable changes. Preserve raw sources and historical decisions. Do not publish secrets, personal sensitive data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and merging changes from other repositories require explicit authorization.

## Initial roadmap
1. Establish source/claim/evidence records and stable identifiers.
2. Add a portable SQLite schema and integrity tests.
3. Add a read-only research ingestion workflow.
4. Add retrieval and evaluation benchmarks.
5. Only then consider scheduled automation, MCP write access, embeddings, or model APIs.

See [core/operating_principles.md](core/operating_principles.md) and [automation/README.md](automation/README.md).
