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


## Capability retention gate

A deterministic evaluator is available at `tools/auren_capability_eval.py`. It compares paired existing tasks, reports per-family regressions, evaluates held-out transfer, and checks explicit cost/latency limits and exact benchmark-context identifiers. It never promotes automatically. See [CAPABILITY_RETENTION.md](CAPABILITY_RETENTION.md) for the input contract, decision semantics, usage, and limitations.


## Repeated-run evidence

`tools/auren_benchmark_evidence.py` validates paired baseline/candidate runs and computes a paired task-cluster bootstrap. It requires explicit task/family minima, repeats, resample count, benchmark provenance, artifact digest metadata, contamination review reference, and blinded-evaluator protocol reference. These references and flags remain caller assertions until independently verified. See [CAPABILITY_RETENTION.md](CAPABILITY_RETENTION.md).

## Benchmark design

[AUREN_BENCHMARK_PROTOCOL.md](AUREN_BENCHMARK_PROTOCOL.md) defines draft task families, experimental design, contamination controls, evidence custody, and reporting requirements. It is not yet a frozen scoring benchmark.
