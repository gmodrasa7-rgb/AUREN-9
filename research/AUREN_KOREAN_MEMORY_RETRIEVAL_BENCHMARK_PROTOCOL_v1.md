# AUREN Korean Memory Retrieval Benchmark Protocol v1

Status: PREREGISTERED DESIGN; NOT YET EXECUTED

## Objective
Compare Korean lexical, morphological, dense, and hybrid retrieval on one frozen
AUREN memory corpus. No result from an external benchmark is treated as an AUREN
performance result.

## Systems
1. FTS5 BM25 with the repository's current unicode61 tokenizer (baseline).
2. BM25 over the same memory records after Korean morphological tokenization
   (Kiwi or MeCab-ko; exact package/model/version and dictionary hash recorded).
3. Korean-capable dense retrieval candidates selected from MTEB(kor, v2)
   retrieval tasks; include KoE5 only if its exact revision and license are
   documented. Record model revision, tokenizer, normalization, and inference
   runtime.
4. Hybrid lexical+dense retrieval using Reciprocal Rank Fusion (RRF), with
   fusion constant preregistered before test evaluation.
5. Optional late-interaction candidate (e.g. KURE-v2) only after confirming
   exact artifact, license, runtime/storage requirements, and compatibility.
   External leaderboard rank is a candidate-selection signal, never an AUREN
   performance claim.

Optional tokenization candidates are isolated behind adapters. Core AUREN remains
stdlib-only; no network model calls and no automatic upload of private memory.

## Data and leakage controls
- Freeze one SQLite backup snapshot; record DB SHA-256 and schema version.
- Freeze qrels; record qrels SHA-256, annotation protocol, and annotator IDs
  pseudonymized in the private artifact.
- Split by source conversation/group, never by individual question, to prevent
  near-duplicate questions from the same conversation crossing splits.
- Keep test conversations inaccessible during tokenizer/model tuning.
- Preserve all negative, temporal, superseded, and procedural memories.
- Do not use external LLMs to label private conversations by default.

## Query strata
Exact entity/name recall; paraphrase/semantic recall; Korean inflection/particle
variation; temporal state and updates; negation/negative memory; contradiction
and supersession; procedural/failure recovery; multi-session composition;
unanswerable/insufficient-evidence questions.

## Relevance judgments
Use explicit relevant IDs and judged IDs. Prefer two independent human judgments
for each sampled candidate, followed by adjudication of disagreements. If only
one annotator is available, label the set single-annotator and report that
limitation; do not describe it as independent gold judgment.

For pooled qrels, sample additional unjudged results from every system using a
blinded randomized or stratified procedure. Record inclusion probabilities if
using probability-weighted estimators. bpref is a sensitivity metric, not a
cure for pooling bias. Do not calculate ordinary precision/recall as if
unjudged documents were nonrelevant.

## Metrics
- Korean external benchmark reference: MTEB(kor, v2), with 20 tasks across
  retrieval, reranking, clustering, pair classification, classification, and
  semantic similarity. For AUREN retrieval comparisons, use only retrieval
  tasks relevant to the domain and record dataset version and task split.
- Candidate models such as KURE-v2 must be evaluated against the same frozen
  AUREN corpus and qrels; do not import external leaderboard averages as local
  expected performance.
- Exhaustive qrels: Recall@5/10, MRR@10, nDCG@10, Success@5/10.
- Incomplete qrels: bpref and bpref@k as sensitivity measures, judged coverage,
  and explicit unjudged-result counts. Do not mix these with exhaustive metrics.
- Reliability: retrieval error rate and index consistency.
- Cost: build time, query latency median/p95, and index storage bytes.
- End-to-end memory: information extraction, multi-session reasoning, temporal
  reasoning, knowledge update/supersession, abstention, evidence faithfulness,
  and task/workflow recall.

## Statistical plan
- Primary estimand: unweighted mean of within-conversation paired metric
  differences; group is the independent resampling unit.
- Paired group bootstrap CI and two-sided group sign-flip randomization test.
- State the sign-symmetry assumption for sign-flip inference.
- Report number of independent groups, not just query count. Fewer than 20
  groups triggers a warning; this is a diagnostic heuristic, not a formal
  threshold for validity. Fewer than two groups is not inferentially testable.
- Pre-register one primary metric and contrast. Treat other metrics/strata as
  secondary and correct for multiple comparisons (Holm) where confirmatory
  claims are made.
- Never choose the best tokenizer or fusion constant using the final test split.

## Acceptance criteria
A method is eligible for adoption only if:
1. Test split and qrels hashes are identical across paired systems.
2. No query leakage across source-conversation groups.
3. Index and query errors are separately reported.
4. Quality gain is supported by group-aware uncertainty and is not driven by one
   conversation or one query stratum.
5. Latency, storage, privacy, and operational complexity are acceptable.
6. The method does not regress temporal update, negation, abstention, or evidence
   faithfulness beyond preregistered tolerances.

## Prior art
- SQLite FTS5 unicode61 tokenizer: https://www.sqlite.org/fts5.html
- Korean keyword/dense/hybrid comparison on KLUE-MRC (2026):
  https://doi.org/10.23152/JATC.2026.05.02.001
- Korean morpheme tokenization and passage retrieval (ICACI 2023):
  https://doi.org/10.1109/ICACI58115.2023.10146145
- LongMemEval (ICLR 2025): https://arxiv.org/abs/2410.10813
- LongMemEval-V2 (2026): https://arxiv.org/abs/2605.12493
- MTEB Korean v2 benchmark: https://leaderboard.mteb.org/benchmark/MTEB%28kor%2C%20v2%29
- MTEB benchmark catalogue: https://docs.mteb.org/overview/available_benchmarks/
- KURE-v2 project and evaluation details: https://github.com/nlpai-lab/KURE
- ARES (NAACL 2024): https://aclanthology.org/2024.naacl-long.20/
- Smucker et al. (SIGIR 2009): https://doi.org/10.1145/1571941.1572050
- Buckley & Voorhees (SIGIR 2004): https://doi.org/10.1145/1008992.1009000

## Current evidence boundary
This protocol has not been run on AUREN's private corpus. No claim is made that
Kiwi, MeCab-ko, KoE5, RRF, or any other method currently outperforms unicode61
on AUREN. LongMemEval and LongMemEval-V2 are used as coverage references, not
as direct substitutes for the user's own memory evaluation.
