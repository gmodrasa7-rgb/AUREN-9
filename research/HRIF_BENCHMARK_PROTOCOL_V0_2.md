# HRIF Benchmark Protocol v0.2

- Status: EXPERIMENT_DESIGN_ONLY
- Framework: HRIF 1.2.0
- Date: 2026-12-07
- Supersedes protocol v0.1 for new experiments; v0.1 remains preserved.
- No benchmark has been executed under this protocol.

## 1. Scope and estimands

Evaluate bounded research tasks, not general intelligence or scientific discovery. Report task-family-specific outcomes. Do not combine factuality, retrieval, process quality, preference, utility, novelty, safety, and cost into one score unless weights are preregistered, justified, and sensitivity-tested.

Use independent evidence axes for claims:
- claim status;
- artifact execution/reproduction;
- evaluator/source independence;
- empirical relevance;
- novelty review.

Do not assign one universal L1-L5 grade.

## 2. Conditions and task design

Compare:
A. HUMAN_ONLY
B. AI_ONLY
C. HUMAN_AI_COLLABORATION

Use equivalent task packets, access rules, tool permissions, and resource budgets. If unequal, mark budgets non-comparable and block comparative superiority claims.

A 30-task, three-domain pilot is protocol debugging only. It is not a powered superiority study. Confirmatory sample size requires prospective power analysis based on a prespecified primary outcome and expected effect/variance, with independent participants and a new task set.

Randomize task order and condition assignment where feasible. If randomization is not possible, document the reason and use counterbalancing/stratification. Address carryover and learning effects in crossover designs.

## 3. Preregistration and task-set integrity

Before the first scored attempt, freeze and retain:
- protocol version, task-set SHA-256 and actual task-set artifact; run the validator with `--task-set` to recompute the hash against those bytes;
- eligibility rules, gold evidence, rubric, and adjudication guide;
- primary/secondary outcomes and analysis script;
- selection/exclusion rules, stopping criteria, and planned number of attempts;
- condition assignment, randomization, and blinding plan;
- compute, wall-time, token, monetary, and human-review budgets; currency and compute-unit definition.

Record timezone-aware preregistration, freeze, first-scored, and per-attempt start timestamps. Preregistration and task freeze must precede first scoring.

## 4. Search-time contamination and data leakage

For each task, retain all search queries, result URLs/IDs, retrieval timestamps, and the full retrieval trajectory. Classify benchmark visibility as PUBLIC, PRIVATE_HELD_OUT, or MIXED.

For public tasks, apply at least one documented control:
- ISOLATED_SANDBOX;
- HELD_OUT_TASKS;
- RETRIEVAL_AUDIT;
- OTHER_DOCUMENTED with a detailed explanation.

Log whether retrieval exposed benchmark metadata, question context, or explicit answer material. Adjudicate affected attempts before scoring. Do not quietly remove contaminated cases after observing outcomes; use prespecified rules and report sensitivity analyses. No control proves that all contamination is absent.

## 5. Attempts and selection rules

Preserve every attempt: completed, failed, interrupted, retried, or excluded. Each attempt has a timezone-aware start timestamp and actual_human_review_minutes; failed/interrupted attempts include a failure reason. Each attempt receives a unique ID, condition, configuration, timestamps, outcome, and resource budget.

Declare the selection rule before scoring. BEST_OF_N requires preregistration and disclosure of all N attempts per condition. Report both the prespecified primary estimate and any exploratory best-of-N result separately. Never replace failures with a best-run-only summary.

## 6. Resource accounting

For each attempt record:
- wall_time_seconds;
- compute_units and hardware/runtime description;
- token_budget and actual token use where available;
- monetary_cost and currency;
- human_review_minutes and intervention count.

If budgets differ or vary within a condition, set budgets_comparable=false and comparative_claim_allowed=false. Descriptive results remain possible; superiority claims do not.

## 7. Evaluation and calibration

Report output, process, and human/utility evaluation separately. For every evaluator record type, version, property, rubric, calibration status/set, blinding, and adjudication.

For factuality, novelty, success, and utility, require calibrated human review. LLM-as-judge can assist but cannot be the sole authority. Record inter-rater agreement, disagreement cases, overrides, false positives/negatives, and the adjudication rule.

Retrieval precision/recall require a defensible relevance set. Without one, report known-item retrieval and citation-chain yield as diagnostics, not absolute recall. Forecast Brier scores require predeclared resolution rules and resolvable events.

## 8. Outcome measures

Report separately:
- retrieval precision/recall when gold relevance labels exist;
- source identity and lineage-clustering errors;
- citation support and contradiction coverage;
- unsupported-claim and false-success rates;
- execution/reproduction success and failure taxonomy;
- evaluator agreement and calibration;
- time, compute, token, human effort, and cost;
- controlled-failure recovery success;
- contamination exposure and affected-run sensitivity;
- uncertainty intervals and missingness.

## 9. Acceptance and stop rules

A pilot is reportable only if:
1. task set, protocol, primary outcome, and analysis were frozen before scoring;
2. task-set hash and source artifacts are retained;
3. all attempts and exclusions are disclosed;
4. public-benchmark contamination controls and traces are documented;
5. evaluator calibration and adjudication are reported;
6. resource budgets are equal or comparative claims are blocked;
7. null and negative results are retained.

Mark INDETERMINATE if gold evidence is inadequate, evaluator calibration fails, or critical provenance is missing. Stop comparative claims if budgets/access are materially unequal. Independent replication requires a new task set and an independent team or implementation.

## 10. Stop and interpretation limits

- A passing validator checks manifest structure only.
- CI success checks software behavior only.
- A successful task set does not establish external validity or scientific novelty.
- Repeated runs from the same model lineage are not independent replication.
- Benchmark contamination, task leakage, benchmark choice, metric misuse, and post-hoc selection must be reported as separate threats.
- Do not extrapolate pilot results to general research competence.

## 11. Change history

- 0.1 (2026-12-07): Initial design-only protocol.
- 0.2 (2026-12-07): Added preregistration chronology, frozen task-set hash, search-time contamination controls, all-attempt retention, best-of-N disclosure, human review time, budget parity gates, calibrated human evaluators, and independent evidence axes. Design only; no experiment executed.
