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
