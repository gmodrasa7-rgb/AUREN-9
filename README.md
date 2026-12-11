# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed for long-running work across conversations and tools.

## AG (AUREN GEAR) — research and knowledge operating framework

AG is the AUREN-level framework connecting discovery, research, evidence verification, knowledge stewardship, authorized execution, and measured evolution. AUREN-9 is its core implementation substrate; IVS-0R provides cross-cutting evidence and outcome verification. Supported research projects retain their own goals, conclusions, and canonical ownership.

- Initial definition: [AG_INITIAL_DEFINITION_v0.1.md](governance/AG_INITIAL_DEFINITION_v0.1.md) — baseline definition and system boundaries.
- Operating model: [AG_OPERATING_MODEL_v0.2_2026-11-21.md](governance/AG_OPERATING_MODEL_v0.2_2026-11-21.md) — proposal; not canonical or implemented.
- Lifespan engineering: [AG_LIFESPAN_ENGINEERING_AND_INTEGRATION_GAP_v0.3_2026-11-21.md](research/AG_LIFESPAN_ENGINEERING_AND_INTEGRATION_GAP_v0.3_2026-11-21.md) — research proposal; not implemented.

AG's target loop is discovery → analysis → evidence and counterevidence → reviewed knowledge → authorized execution → external read-back → evaluation and recovery. These documents do not establish that autonomous discovery, live semantic verification, continuous learning, or production execution is implemented. See the PR integration and evidence gates before treating any proposed capability as operational.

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
