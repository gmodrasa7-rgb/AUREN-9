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
