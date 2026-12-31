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


## 2026-12-25 literature update: agentic and continual memory

This section extends the retrieval-only references above. It does not change the evaluator's existing scope or claim that the new benchmarks have been run on AUREN.

### Primary benchmark evidence

- He et al. (2026), **Benchmarking Agent Memory in Interdependent Multi-Session Agentic Tasks (MemoryArena)**, Proceedings of the 43rd ICML, PMLR 306, pp. 41975–42005. It evaluates interdependent subtasks across sessions in a Memory-Agent-Environment loop. The authors report that systems performing near-saturated on dialogue-memory benchmarks such as LoCoMo can perform poorly when prior experience must guide later agent actions. https://proceedings.mlr.press/v306/he26am.html
- Zhao et al. (2026), **AMA-Bench: Evaluating Long-Horizon Memory for Agentic Applications**, Proceedings of the 43rd ICML, PMLR 306, pp. 162781–162809. It combines real agent-environment trajectories with expert-curated questions and synthetic long-horizon trajectories. The paper reports 57.22% accuracy for AMA-Agent and an 11.16 percentage-point lead over its strongest baseline. These are author-reported benchmark results, not AUREN results or independent replications. https://proceedings.mlr.press/v306/zhao26bs.html
- Wang et al. (2026), **EvoMemBench: Benchmarking Agent Memory from a Self-Evolving Perspective**, arXiv:2605.18421 (18 May 2026). It compares 15 memory methods and long-context baselines across in-episode/cross-episode and knowledge-oriented/execution-oriented settings. Its reported results caution that long-context baselines remain competitive and no memory form wins consistently across all settings. https://arxiv.org/abs/2605.18421
- Ma et al. (2026), **Benchmarking Continual Agent Memory for Online Learning, Transfer, and Forgetting**, Lifelong Agent workshop at ICLR 2026. AgentMemoryBench combines system/experiential memory with personal/factual memory; five evaluation modes are offline, online, replay, transfer, and repair. The paper describes six datasets and four environment types. https://openreview.net/forum?id=MSXbrNExax ; code: https://github.com/solomoon313/AgentMemoryBench

### Relevance to the existing AUREN evaluator

The existing `auren_memory_eval.py` protocol measures retrieval ranking against private relevance labels (Hit@k, Precision@k, Recall@k, MRR, nDCG@k, and latency). It does not measure whether retrieved experience changes a later action, whether task procedures transfer, whether outdated knowledge is rejected, or whether personal and procedural memories contaminate one another.

The 2026 literature therefore supports a **scope extension for evaluation**, not an assumption that AUREN needs a new memory architecture. The current evidence favors testing memory representations against task type and time horizon rather than selecting one universal store or retrieval strategy.

### Proposed evaluation dimensions (not yet implemented or run)

1. **Memory scope:** within-session versus cross-session.
2. **Memory content:** factual/knowledge versus procedural/execution.
3. **Use consequence:** recall-only versus action-conditioned downstream task completion.
4. **Temporal change:** stable fact, revised fact, superseded fact, and explicit invalidation/forgetting.
5. **Transfer:** same task family versus changed task family and environment.
6. **Conflict/repair:** contradictory new evidence, contaminated memory, correction, and recovery.
7. **Controls:** long-context-only baseline, memory-off baseline, memory-on candidate, and matched compute/tool budgets.

### Falsifiable comparison

For a locked, independently labelled task set, compare (a) long-context-only, (b) current SQLite FTS5 retrieval, and (c) a task-matched memory condition. Measure retrieval quality separately from downstream task success, evidence faithfulness, obsolete-memory use, recovery, latency, and cost. Keep all variants of a task family in one split. Do not use development or visible test results to select candidates; reserve hidden task families for final evaluation.

A candidate memory method is not supported if it improves recall but fails to improve downstream task success, increases obsolete-memory use, causes cross-task contamination, or regresses on transfer/safety. A benchmark score alone does not establish real-world autonomy.

### Evidence and limitations

- The two ICML papers above are peer-reviewed proceedings entries in PMLR; their reported experiments remain author-reported and are not independent replications by AUREN.
- EvoMemBench is cited here as an arXiv research record; its results are not treated as independently reproduced.
- AgentMemoryBench is a workshop paper and its official repository is linked for implementation inspection; workshop publication is not equivalent to a separate independent replication.
- This is a targeted update, not a systematic review. Crossref, OpenAlex, Semantic Scholar, Google Scholar, and full citation-network saturation were not completed on this cycle.
- No AUREN dataset, qrels, private conversation, or runtime result was uploaded or evaluated for this literature update.
