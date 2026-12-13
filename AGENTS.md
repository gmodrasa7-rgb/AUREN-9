# AUREN-9 Agent Operating Contract

This file is the repository-level execution contract. Apply it to every task and every agent working in this repository.

## Mandatory execution loop

1. Recover the canonical prior state, related conversations/records available to the operator, open issues/PRs, prior failures, and incomplete work.
2. Inspect the live repository and target system before proposing changes. Treat the live target as authoritative over remembered summaries.
3. Search primary literature, official documentation, source repositories, and relevant engineering practice. Record exact URLs, versions, dates, and search failures for material technical decisions.
4. State the acceptance criteria internally as observable outcomes. Separate observed facts, source claims, calculations, inferences, hypotheses, and unknowns.
5. Implement the smallest end-to-end change that meets the request. Prefer a working test or a real read/write operation over another planning document.
6. Run focused tests and regression tests. Preserve failed attempts and their causes.
7. Independently read back the changed object from the target system and verify its identifier, revision, and content. A successful write response alone is not completion.
8. Report only changed files/objects, exact revision identifiers, tests and outcomes, external read-back evidence, and unresolved blockers.

## Communication constraints

- Do not repeat the user's request as an introduction.
- Do not add generic disclaimers, self-defensive caveats, or obvious distinctions that do not change the next action.
- Do not substitute a roadmap, explanation, or benchmark harness for the requested operational outcome.
- Do not claim a feature is absent/present without inspecting the current source and tests.
- Do not report a task complete because a document was written, a PR was opened, or a workflow was merely queued.
- If a real blocker exists, state the exact blocker and continue with all independent work that remains possible.
- Ask a question only when an essential decision or permission is unavailable; do not ask for information already present in the repository or available context.

## Evidence and memory

- Preserve negative results, regressions, superseded facts, and unresolved questions with provenance.
- Store facts with source, timestamp, scope, status, and validity. Newer values supersede older values without erasing history.
- Keep user conversation exports private. Never commit raw conversations, private qrels, API keys, tokens, or personal data.
- Import private conversation data only into a local/private database with explicit allowlisting and a preview before write.
- Do not invent ground truth. Memory-retrieval benchmarks require manually curated relevance labels or a published benchmark with its license and version recorded.
- Distinguish retrieval metrics from answer accuracy and full agent task success.

## Completion criteria

A material implementation is complete only when:
- the intended source change exists at the canonical target;
- focused and regression tests pass;
- the resulting state has been read back independently;
- evidence is retained in the task record;
- remaining limitations are expressed as concrete untested cases, not generic disclaimers.

## Required outcome metrics

Track, where applicable:
- retrieval: Hit@k, Precision@k, Recall@k, MRR, nDCG@k;
- answer quality: correctness, evidence faithfulness, abstention accuracy;
- execution: acceptance-criteria recall, externally verified action precision, unsupported-success rate;
- reliability: regression rate, recovery rate, idempotency violations, persistence digest match rate;
- efficiency: latency percentiles, throughput, resource use.

Every metric must include numerator/denominator or sample count, benchmark/data version, and evaluation environment. Mark unavailable metrics UNKNOWN rather than estimating them.

## Purpose Alignment Gate (PAG-0)

Before creating or materially changing a task, apply PAG-0. Record a concise decision in the task acceptance criteria or its investigation receipt; do not create a parallel task engine or memory store.

Answer each question with YES, NO, or UNKNOWN and attach evidence or a concrete reason:
1. **Top-level contribution:** What observable contribution does this work make to an active top-level goal? State the causal path and expected outcome.
2. **Prior-work recovery:** Were canonical records, conversations available to the operator, failures, unfinished tasks, and open PRs searched? Is this work already covered?
3. **Stage integrity:** Are investigation, design, implementation, execution, verification, and canonical promotion reported as separate states?
4. **Measured improvement:** Is there a baseline, an observable acceptance criterion, and a before/after or pass/fail result? A document, search count, or queued workflow is not an improvement metric.
5. **Unknown preservation:** Are missing evidence, failed searches, counterexamples, unobserved effects, and unresolved causes explicitly retained as UNKNOWN rather than silently closed?
6. **Simpler alternative:** Was reuse of existing code, records, open work, or a smaller change compared with the proposed work, including cost and regression risk?

Decision rules:
- **PASS:** All six checks have evidence; no unresolved blocker or material regression; measurable acceptance criteria are met.
- **CONDITIONAL:** A plausible contribution exists, but evidence, baseline, or implementation is incomplete. State the exact condition and next observable action.
- **HOLD:** Relevant prior work is unresolved, duplication is plausible, a required permission is missing, or a critical check is UNKNOWN.
- **REJECT:** The work has no defensible link to an active top-level goal, adds no marginal value over a simpler existing path, or fails its locked acceptance criteria without a justified recovery path.

Do not calculate a single weighted score that allows a critical failure to be offset by unrelated strengths. UNKNOWN is not PASS, zero, or evidence of absence. Re-evaluate PAG-0 when scope, evidence, dependencies, or acceptance criteria materially change. A task may proceed under CONDITIONAL only for bounded investigation needed to resolve the condition; do not proceed to irreversible or externally consequential actions while HOLD applies.

PAG-0 is a decision gate, not proof that a goal is correct or that the chosen work will succeed. Preserve the decision, evidence references, reviewer, timestamp, and superseding decision in the existing execution receipt/event trail where available.


### Runtime enforcement

The task lifecycle enforces PAG-0 in the INVESTIGATION, DESIGN, and IMPLEMENTATION receipts through `tools/auren_pag0.py`. These checks are structural and evidence-gated; they do not prove the truth of free-form rationales.

- Every check has `status`, `rationale`, and `evidence_refs`; YES requires at least one reference.
- A PASS requires six YES statuses, a locked acceptance set, outcome evidence, and comparable numeric baseline/observed snapshots with matching metric, sample size, dataset SHA-256, and environment.
- The measured direction must show a strict improvement. A flat or worse result is REJECT; incomparable or missing measurements remain CONDITIONAL.
- Unknown purpose or unresolved prior-work/stage/unknown-preservation/alternative checks force HOLD.
- HOLD and REJECT block progression beyond INVESTIGATED.
- CONDITIONAL permits only bounded investigation; implementation is restricted to a reversible evaluation harness explicitly declaring no external effects.
- DESIGN and IMPLEMENTATION PAG-0 acceptance criteria must exactly match the task's immutable acceptance criteria.
- No automatic promotion or merge is performed by this validator.


### PAG-0 conformance benchmark

Run `python benchmarks/benchmark_pag0.py --output benchmark-results/pag0-conformance.json`. The locked synthetic case file is `benchmarks/pag0_cases.jsonl`. The report includes dataset SHA-256, exact numerators/denominators, decision accuracy, false-pass, false-hold, false-reject and invalid-prediction counts. These fixtures validate the deterministic gate implementation only; they do not measure free-form LLM reasoning, real-world goal truth, or autonomous task success. Do not describe this score as model improvement.
