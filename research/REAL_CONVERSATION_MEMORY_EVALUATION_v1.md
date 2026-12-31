# AUREN-9 Real Conversation Memory Evaluation

## What this evaluates

`tools/auren_memory_eval.py` evaluates the existing SQLite FTS5 retriever against a private, manually labelled JSONL query/relevance dataset. It reports Hit@k, Precision@k, Recall@k, MRR, nDCG@k, category breakdowns, syntax errors, and latency.

It does not grade generated answers or claim full agent autonomy. Answer correctness, evidence faithfulness, abstention, and real action completion require separate gold labels and end-to-end tests.

## Private dataset format

One JSON object per line:

```json
{"case_id":"memory-001","category":"knowledge_update","query":"최신 확정된 AUREN 데이터 동기화 방식","relevant_entity_ids":["src_chatgpt_...","mem_..."]}
```

- `case_id`: unique stable identifier.
- `category`: one of information_extraction, multi_session, temporal_reasoning, knowledge_update, preference, failure_recovery, negative_result, or another explicitly named category.
- `query`: SQLite FTS5 MATCH expression, in the original language used by the user.
- `relevant_entity_ids`: exact source/claim/memory IDs that contain evidence required to answer.
- Do not put raw conversation text or personally identifying information in this benchmark file.

## Run against a private AUREN database

```bash
python tools/auren_memory_eval.py --db /private/path/auren.sqlite --dataset /private/path/auren-memory-qrels.jsonl --k 10 --output /private/path/results.json
```

The evaluator reads only the database and dataset. It does not transmit either to a service. Output includes file SHA-256 digests for reproducibility.

## Dataset construction protocol

1. Import only user-selected ChatGPT conversations using `tools/import_chatgpt_export.py`; preview first and require the explicit conversation-ID allowlist for import.
2. Select representative questions from actual historical requests, including earlier corrections, failed actions, superseded facts, and unresolved work.
3. Independently label the exact source/memory IDs that contain the answer. Do not use the retriever's output to create its own gold labels.
4. Include hard negatives, paraphrases, Korean spacing/particle variants, temporal updates, contradiction and abstention cases. Keep all query variants in the same split to avoid leakage.
5. Keep private labels and conversation data outside Git. Publish only aggregate metrics and dataset hashes.
6. Run baseline before changing retrieval. After any change, run the same locked dataset and report category-level deltas and regressions.

## Benchmark references

- LongMemEval (ICLR 2025): information extraction, multi-session reasoning, temporal reasoning, knowledge updates, and abstention; 500 questions. https://github.com/xiaowu0162/LongMemEval
- LoCoMo (ACL 2024): long-term dialogue memory, temporal/causal and multi-session reasoning. https://aclanthology.org/2024.acl-long.747/
- ARES (NAACL 2024): context relevance, answer faithfulness, answer relevance; combines automated evaluation with human-labelled calibration. https://aclanthology.org/2024.naacl-long.20/
- RAGAS (EACL 2024): reference-free evaluation across retrieval and generation dimensions. https://aclanthology.org/2024.eacl-demo.16/

## Known current retrieval limitation

The current SQLite FTS5 table uses the `unicode61` tokenizer. This evaluator deliberately measures the existing implementation without silently adding a Korean morphological analyzer. Korean particle/spacing/inflection variants must be represented in the labelled cases. A retrieval failure is a measured failure to fix, not something to hide by rewriting the query after seeing results.

## 2026 benchmark extensions: governed use, forgetting, and prospective memory

The retrieval-only score above is necessary but insufficient. Extend the private evaluation suite with separate task families; do not combine them into a single opaque score.

### Governed memory use (TimlMemBench, Findings of EMNLP 2026)

- Paper: https://aclanthology.org/2026.findings-emnlp.507/
- DOI: https://doi.org/10.18653/2026.findings-emnlp.507
- Tests revocation, supersession, scope/boundary restrictions, provenance recovery, activation and restraint.
- Add AUREN cases for: revoked user instruction, superseded fact, private-scope fact queried in a public context, evidence-source recovery, and abstention when authority to update is missing.
- Distinguish canonical-pool QA (retrieval supplied) from raw-native evaluation (system must ingest and govern raw sessions). Report separately.

### Forgetting-aware long-term memory (Memora, Findings of ACL 2026)

- Paper: https://aclanthology.org/2026.findings-acl.1337/
- Evaluate remembering, reasoning and recommending across weekly/monthly/quarterly timelines.
- Add a stale-memory penalty: an answer supported only by an invalidated memory must be scored as a failure even if the old fact was once true.
- Track update propagation delay and the fraction of obsolete memories still activated.

### Prospective memory and authority-controlled retirement (REALM 2026)

- Paper: https://aclanthology.org/2026.realm-1.43/
- Tests whether an agent proactively maintains a small set of relevant pending facts and retires them only when the authorized source confirms resolution.
- Add tasks for reminders/pending constraints, explicit retirement operations, correct authority, and protection against release cascades.
- Treat this as a separate background-agent capability; it is not ordinary question answering.

### IVS-0R oracle integrity controls

Every benchmark run must include:
1. Frozen input, dataset, system and configuration digests.
2. Pre-run and post-run database snapshots/digests; evaluation must not mutate the system under test.
3. Known-answer controls with predetermined outcomes.
4. Fault injection for missing, duplicated, stale, malformed and cross-linked receipts.
5. Repeated runs to expose nondeterminism; report all runs, not only the best.
6. Independent replay from recorded inputs and tool outputs.
7. Explicit distinction between structural PASS, independently reproduced PASS, FAIL and INDETERMINATE.

### Reporting rules

- Never merge retrieval, answer correctness, governed-use, prospective memory and action-execution into one score without publishing each component.
- Report denominators, sample counts, confidence intervals, per-category results, abstention quality, error taxonomy and latency.
- Keep raw conversations and private qrels local. Publish only sanitized aggregate results and cryptographic digests.
- Benchmark papers and datasets are references, not proof that AUREN implements or passes their tasks.
