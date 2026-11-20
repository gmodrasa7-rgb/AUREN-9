# Evaluation

Measure before optimizing. Maintain a versioned, representative test set and compare each proposed change against a baseline.

## Retrieval
- Recall@k
- Precision@k
- MRR / nDCG where appropriate
- source and locator coverage

## Evidence quality
- claim-to-evidence traceability
- contradiction detection
- citation/locator correctness
- correction and retraction handling

## Agent reliability
- task completion with independent verification
- checkpoint/resume correctness
- failure recovery rate
- duplicate-work rate
- false completion rate

## Safety and cost
- prompt-injection resistance
- permission-boundary violations
- secret leakage tests
- latency and cost per accepted research record

Do not invent target values before establishing a baseline. Report sample size, test conditions, confidence intervals where feasible, and regressions.

## Knowledge adapter and experience extraction

- `tools/ag_knowledge_adapter.py`: opens an existing local SQLite database in URI `mode=ro`, enables `query_only`, checks schema version 3 and required columns, and performs bounded fixed queries.
- `tools/ag_experience_extractor.py`: emits deterministic JSONL review candidates from active procedural/negative memories, completed/failed tasks, and recorded decisions.
- Candidates remain `UNVERIFIED`; they include source IDs, scope, validity metadata, limitations, and mandatory review flags. No candidate is written back to SQLite or promoted.
- Evaluations, adjudications, and change events are retrieved as context by the adapter but are not automatically converted into reusable strategies.
- The repository contains the schema and code, not the user's live local database. A successful CI run therefore validates behavior against temporary test databases, not the user's actual knowledge base.

Example:
```bash
python tools/ag_knowledge_adapter.py --db /path/to/auren.sqlite
python tools/ag_experience_extractor.py --db /path/to/auren.sqlite --output experience_candidates.jsonl
```

See [AG_KNOWLEDGE_ADAPTER_v0.1.md](AG_KNOWLEDGE_ADAPTER_v0.1.md) for the contract and limitations.
