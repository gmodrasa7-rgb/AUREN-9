# Conversation Memory Recovery Gate — 2026-11-22

## Incident
AUREN GEAR (AG) was defined in prior project context, but the assistant failed to retrieve it and asked the user to redefine it. A later recovery found the approved definition. This is a retrieval/continuity failure, not evidence that the source memory never existed.

## Evidence and scope
- The AUREN-9 v3 schema contains five memory classes and FTS5 indexes for memories, claims, and sources.
- `memory_items` has no originating conversation/session/file pointer, source confidence rationale, or explicit supersession relation.
- The repository README states ChatGPT memory synchronization and MCP integration are not implemented.
- The new `tools/auren_memory_recovery.py` is a read-only lexical recovery utility. It does not initialize or migrate databases.
- Notion Custom Agent discovery was attempted but denied by workspace entitlement. No AG Custom Agent session was started. Do not report AG as executed.

## Required response-time gate
1. Resolve the user's referents and project aliases.
2. Search the conversation memory, project knowledge base, and authoritative repository record before asking the user to repeat a known fact.
3. Prefer explicit user-confirmed records over assistant-generated summaries.
4. Resolve temporal conflicts using explicit validity/supersession metadata; do not silently overwrite history.
5. Return provenance and epistemic status with recovered facts.
6. If retrieval is incomplete, report exactly which stores were searched and abstain from guessing.
7. Preserve the failure as a negative-memory regression case.

## Implemented in this change
- Read-only CLI for searching existing SQLite FTS5 and bounded LIKE fallbacks.
- Enrichment with memory type/status/validity and claim-linked evidence.
- Explicit warning that v3 memory rows lack originating source/session pointers.
- Tests for memory retrieval, evidence enrichment, read-only behavior, and invalid input.

## Not implemented / follow-up
- Conversation transcript ingestion or ChatGPT Memory API synchronization.
- Source/session provenance columns and temporal supersession edges.
- Hybrid semantic retrieval, reranking, multilingual Korean benchmark.
- Automatic retrieval gate in ChatGPT's runtime.
- Full LongMemEval benchmark integration.

## Benchmark plan
Use LongMemEval's five dimensions: information extraction, multi-session reasoning, knowledge updates, temporal reasoning, and abstention. Add project-specific cases for alias recovery, canonical definitions, assistant/user disagreement, superseded definitions, and missing-source abstention. Report precision@k, recall@k, exact-answer accuracy, false-recall rate, abstention accuracy, and latency. Do not claim benchmark improvement until a reproducible baseline and evaluation run exist.

## Run
```bash
python tools/auren_memory_recovery.py --db data/auren.sqlite --query "AUREN GEAR"
python -m unittest discover -s tests -v
```
