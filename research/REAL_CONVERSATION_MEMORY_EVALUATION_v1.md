# AUREN-9 Real Conversation Memory Evaluation

## What this evaluates

`tools/auren_memory_eval.py` evaluates the existing SQLite FTS5 retriever against a private, manually labelled JSONL query/relevance dataset. It reports Hit@k, Precision@k, Recall@k, MRR, nDCG@k, category breakdowns, syntax errors, and latency.

It does not grade generated answers or claim full agent autonomy. Answer correctness, evidence faithfulness, abstention, and real action completion require separate gold labels and end-to-end tests.

## Private dataset format

One JSON object per line:

```json
{"case_id":"memory-001","category":"knowledge_update","query":"최신 확정된 AUREN 데이터 동기화 방식","relevant_entity_ids":["mem_..."]}
```

- `case_id`: unique stable identifier.
- `category`: one of information_extraction, multi_session, temporal_reasoning, knowledge_update, preference, failure_recovery, negative_result, or another explicitly named category.
- `query`: SQLite FTS5 MATCH expression, in the original language used by the user.
- `relevant_entity_ids`: exact `memory_items.memory_id` values that contain evidence required to answer. Source/claim IDs are not accepted by this evaluator; resolve them to memory IDs in the private annotation ledger.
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

## IVS-0R v2: annotation, split, and anti-leakage controls

### Qrels record contract

The retrieval evaluator accepts one JSON object per line with these required fields:

- `case_id`: unique, stable case identifier.
- `category`: one predeclared capability category.
- `query`: the exact user-language FTS5 query; preserve the original query and record any normalization as a separate field in the private annotation ledger.
- `relevant_entity_ids`: exhaustive known relevant memory IDs for this question.
- `judged_entity_ids`: optional explicit judgment pool. If present, it must include every relevant ID. Retrieved IDs outside this set are unjudged, not automatically non-relevant.

Example (synthetic IDs only):

```json
{"case_id":"case-0001","category":"failure_recovery","query":"양방향 동기화 실패 복구","relevant_entity_ids":["mem_synthetic_001"],"judged_entity_ids":["mem_synthetic_001","mem_synthetic_002","mem_synthetic_003"]}
```

Do not add raw conversation text, names, contact details, or answer excerpts to public GitHub. The JSONL file and annotation ledger remain private. Publish only aggregate metrics and cryptographic digests.

### Independent annotation

1. Freeze a database snapshot and record its SHA-256 before generating queries or judgments.
2. Select questions from historical conversations without looking at retrieval results. Keep the original language, wording, and temporal reference.
3. Two annotators independently identify the minimum sufficient memory IDs and supporting evidence spans. Annotators must not see system identity, rank, or score.
4. Pool candidate IDs from multiple retrieval systems and hard-negative sampling; randomize candidate order before annotation. A candidate is not non-relevant merely because one system did not retrieve it.
5. Resolve disagreements through a separately recorded adjudication. Preserve both original judgments and the adjudicated label; never overwrite disagreement history.
6. If only one annotator is available, mark the dataset exploratory and do not claim inter-annotator reliability or independent ground truth.
7. Every positive judgment must point to an exact memory ID and a supporting source/evidence reference. Unsupported labels are rejected or marked unresolved.

### Split and leakage prevention

- Assign all questions derived from the same source conversation, event, or paraphrase family to one `split_group_id`.
- Keep every query variant and all near-duplicate formulations in the same split.
- Freeze train/dev/test group assignments before tuning. A practical initial split is 60/20/20 by group, but report actual group and case counts; never split individual query rows at random.
- Use dev only for tokenizer, query-expansion, ranking, and parameter choices. Open test labels once for final comparison.
- Keep the memory corpus snapshot identical across retrievers. A change to the corpus, memory IDs, or labels creates a new benchmark version.
- Store a private manifest with `case_id`, `split_group_id`, split, source-conversation digest, annotator IDs/roles, adjudication status, and evidence references. The public repository receives only the schema and aggregate report.

### Required comparison protocol

For FTS5, BM25, and any hybrid candidate, use the same frozen memory snapshot, query strings, judged pool, cutoff values, and hardware/runtime environment. Report per-category Hit@k, Recall@k, MRR, nDCG@k, judged precision, judgment coverage, bpref, query error rate, median/p95 latency, and memory/index size. Report numerator/denominator and case counts. Use paired bootstrap confidence intervals over split groups; do not treat paraphrases from one conversation as independent samples.

A retrieval score is not answer accuracy. Answer correctness, evidence faithfulness, temporal update correctness, and abstention need separate gold labels and separate metrics. The current retrieval evaluator requires at least one relevant memory ID per retrieval case; unanswerable/abstention cases must be evaluated in a separate answerability benchmark, not encoded as empty-relevance retrieval cases.

### Shared-index vs memory-only BM25 diagnostic

Run `--compare-memory-isolated` to compare the current shared `research_fts` ranking with an ephemeral FTS5 index built only from `memory_items`. Both indexes use the same `unicode61` tokenizer and the same frozen memory snapshot. This is a diagnostic comparison only: it does not alter the production schema or database. Record ranking changes, per-case metrics, latency, and index-build cost before considering a production migration.

For incomplete qrels, report judged precision together with judgment coverage and the lower/upper Precision@k bounds. The bounds treat every unjudged retrieved result as non-relevant (lower) or relevant (upper); they expose uncertainty rather than silently assigning a single truth value.

### Paired statistical comparison

Every benchmark case may include a private `split_group_id` that groups questions derived from the same source conversation/event or paraphrase family. Keep each group entirely within one frozen split. After producing baseline and candidate evaluator JSON files against the exact same database and qrels digests, run:

```bash
python tools/auren_ir_stats.py --baseline baseline.json --candidate candidate.json --metric hit --iterations 10000 --permutations 10000 --seed 0
```

The utility rejects mismatched database/qrels hashes, case IDs, judgment modes, or group assignments. It computes the candidate-minus-baseline mean of group-level paired differences, a group bootstrap confidence interval, and a two-sided paired sign-flip randomization p-value. Use a predeclared primary metric and report effect size and interval; do not infer practical importance from p-values alone. The method does not create independent ground truth and cannot correct biased or incomplete qrels.

### FTS5 integrity boundary

The evaluator checks source-row versus indexed-row identity/content and runs the FTS5 `integrity-check` command on a disposable SQLite backup. The original database remains read-only. This checks the internal FTS index separately from the evaluator's source/index row comparison. It does not prove that the memory content itself is true or relevant.

## Known current retrieval limitation

The current SQLite FTS5 table uses the `unicode61` tokenizer. This evaluator deliberately measures the existing implementation without silently adding a Korean morphological analyzer. Korean particle/spacing/inflection variants must be represented in the labelled cases. A retrieval failure is a measured failure to fix, not something to hide by rewriting the query after seeing results.


### Shared-table BM25 statistics caveat

The query filters returned rows with `entity_type='memory'`, but the FTS5 `rank`/BM25 statistics are calculated over the complete `research_fts` virtual table. Non-memory rows can therefore change memory result scores and potentially their ordering. The evaluator currently measures this production query path; it does not claim memory-isolated BM25 statistics. Compare the shared production index against a memory-only index and a hybrid reranker on the same frozen corpus, query set, judgments, and cutoffs before changing production retrieval.


## Statistical comparison safeguards (2026-12-11)

The paired inference utility now enforces identical benchmark name/version, database
snapshot hash, qrels hash, cutoff K, case IDs, split-group assignments, and
per-case judgment modes. Mixed judgment datasets must be analyzed by an explicitly
selected judgment mode; incompatible modes are never pooled into one test.

The estimand is explicitly the unweighted mean of within-conversation (group)
mean paired differences. The group is the resampling unit. At least two independent
groups are required; fewer than 20 groups produces a low-sample warning rather
than an automatic claim of validity. For up to 16 groups, the two-sided sign-flip
test enumerates all sign assignments exactly; larger samples use seeded Monte
Carlo sign flips with the plus-one correction. The test assumes sign symmetry
of paired group differences under the null. Bootstrap intervals with few groups
remain unstable and must be interpreted cautiously.

The tool can compare shared-index and memory-isolated per-case metrics directly
using `--baseline-index` and `--candidate-index`. This is a paired comparison,
not evidence that either index is superior until a held-out corpus evaluation
has been run. Incomplete pooled judgments remain subject to pooling bias;
bpref does not remove that bias. Prefer randomized/stratified adjudication of
previously unjudged retrieved items when estimating real-system differences.

Sources: Smucker, Allan & Carterette (SIGIR 2009), NIST Buckley & Voorhees
(SIGIR 2000, 2004), LongMemEval (ICLR 2025), ARES (NAACL 2024), and SQLite FTS5
official documentation. See the linked sources in the accompanying evaluation
research notes and PR discussion.
