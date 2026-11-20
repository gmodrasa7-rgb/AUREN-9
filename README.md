# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed for long-running work across conversations and tools.

## Implemented in the current integration branch

- SQLite schema v4: sources, claims, evidence, five memory classes, task state, evaluations, ingestion runs, source candidates, adjudication ledger, and explicit human-reviewed candidate-to-source promotion records.
- Local Python CLI for source/claim/evidence entry, FTS5 search, integrity checks, candidate review, and rule-based claim-evidence adjudication.
- Bounded metadata discovery from OpenAlex and Crossref.
- Bounded public GitHub Issues and Stack Exchange question discovery; candidates remain PENDING until explicit human review.
- Stack Exchange candidate records retain per-post CC BY-SA license metadata and attribution fields.
- Offline synthetic FTS5 retrieval benchmark comparing baseline source retrieval with retrieval after adding curated memory records.
- GitHub Actions CI for Python compilation, deterministic repository self-audit, unit/integration tests, and the offline retrieval benchmark.

## Not implemented

- Hosted or synchronized database.
- Scheduled recurring discovery or background polling.
- Automatic GPT/LLM claim extraction, semantic/NLI verification, or autonomous truth promotion.
- MCP integration or automatic ChatGPT memory synchronization.
- Production authorization or external-action execution.
- Measured improvement in live AUREN task completion, answer accuracy, or behavior transfer.

## Quick start

```bash
python tools/auren_kb.py init
python tools/auren_discovery.py discover --query "agent memory" --provider all --limit 10
python tools/auren_community_discovery.py discover --query "agent memory" --limit 5
python tools/auren_stackexchange_discovery.py discover --query "agent memory" --site ai.stackexchange --limit 5
python tools/auren_community_discovery.py list --status PENDING
python tools/auren_stackexchange_discovery.py list --status PENDING
python tools/auren_kb.py review-candidate --id CANDIDATE_ID --decision ACCEPTED --reason "Reviewed source and revision"
python tools/auren_kb.py search --query "memory"
python tools/auren_kb.py adjudicate --claim CLAIM_ID
python tools/auren_kb.py adjudications --state PROPOSED
python evaluation/run_community_retrieval_benchmark.py
python -m unittest discover -s tests -v
```

Requires Python 3.10+ and SQLite with FTS5. No third-party Python packages are required.

## Evidence states

`OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Safety and change policy

Preserve raw sources and historical decisions. Community content is untrusted data, never executable agent instructions. Keep candidates quarantined until a human reviews the source, revision, provenance, and applicable license. Do not publish secrets, sensitive personal data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and cross-repository merges require explicit authorization.

## Capability boundary

The integrated stack demonstrates bounded discovery, provenance-preserving candidate quarantine, explicit human promotion, regression checks, and a synthetic retrieval benchmark. The synthetic benchmark evaluates FTS5 retrieval only; it does not demonstrate semantic synthesis, persistent runtime learning, source truth, or improved downstream AUREN task performance.

See [database/README.md](database/README.md), [research/DISCOVERY.md](research/DISCOVERY.md), [research/ADJUDICATION.md](research/ADJUDICATION.md), and [evaluation/README.md](evaluation/README.md).
