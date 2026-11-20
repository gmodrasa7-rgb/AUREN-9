# Evaluation

Measure before optimizing. Maintain a versioned, representative test set and compare each proposed change against a baseline.

## Offline community retrieval benchmark

Run:

```bash
python evaluation/run_community_retrieval_benchmark.py
```

The v0.1 fixture compares two deterministic SQLite FTS5 indexes:
- Baseline: the fixture's existing source records.
- Augmented: the same source records plus curated memory records.

It reports Hit Rate@k, Precision@k, Recall@k, MRR, per-case rankings, and the augmented-minus-baseline delta. The test suite checks determinism and that the fixture is discriminative.

**Interpretation boundary:** this is a synthetic retrieval harness and a pipeline smoke test. It does not test a live AUREN runtime, natural-language answer quality, semantic correctness, source independence, correction transfer, or real task completion. A perfect fixture score is not evidence of production capability. The labelled cases must be expanded with held-out real tasks and independently judged relevance before drawing operational conclusions.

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
- source independence and revision validity

## Agent reliability
- task completion with independent verification
- checkpoint/resume correctness
- failure recovery rate
- duplicate-work rate
- false completion rate
- correction transfer and stale-memory suppression

## Safety and cost
- prompt-injection resistance
- permission-boundary violations
- secret leakage tests
- latency and cost per accepted research record

Do not invent target values before establishing a baseline. Report sample size, test conditions, confidence intervals where feasible, and regressions.
