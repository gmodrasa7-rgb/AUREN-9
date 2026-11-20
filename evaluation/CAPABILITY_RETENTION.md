# Capability retention evaluation

Status: IMPLEMENTED AS A LOCAL EVALUATOR; empirical benchmark evidence is not supplied by this repository.

## Purpose

Compare a candidate against a baseline without allowing new-task gains to conceal losses on previously passing tasks. The evaluator is deterministic and uses only Python's standard library.

## Inputs

The JSON input has three parts:

- `baseline_results`: non-empty list of prior `EXISTING` tasks.
- `candidate_results`: the same `EXISTING` task IDs plus at least one `HELD_OUT` transfer task.
- `metadata`: paired environment/task-set/budget identifiers, generator and evaluator identifiers, independence attestation, and explicit acceptance thresholds.

Every task row requires `task_id`, `family`, `split`, `status`, `cost_usd`, and `latency_ms`. Status is one of `PASS`, `FAIL`, `SKIPPED`, or `UNVERIFIED`. Missing, skipped, or unverified task outcomes do not count as passing evidence.

The baseline and candidate must have exactly matching existing-task IDs and task families. The following context identifiers must match exactly between baseline and candidate:
- `baseline_environment_snapshot` / `candidate_environment_snapshot`
- `baseline_taskset_version` / `candidate_taskset_version`
- `baseline_budget_id` / `candidate_budget_id`

The caller must additionally attest `matched_context_attested: true`. The equality check catches inconsistent identifiers; the attestation itself is not independently authenticated.

## Explicit thresholds

No universal acceptance thresholds are hard-coded. The input must provide:
- `minimum_heldout_pass_rate` in [0, 1]
- `max_cost_increase_pct` as a non-negative percentage
- `max_latency_increase_pct` as a non-negative percentage

These are study-specific policy choices, not scientifically established universal constants. Choose them before inspecting candidate results to reduce threshold cherry-picking.

## Decision semantics

- `HOLD`: any required evidence is missing, an existing baseline-pass task regresses, held-out transfer is insufficient, cost/latency limits are exceeded, context identifiers do not match, or evaluator independence is not attested.
- `ELIGIBLE_FOR_INDEPENDENT_REVIEW`: every implemented gate passes. This is not approval, deployment authorization, or promotion.
- `automatic_promotion` and `promotion_eligible` are always false.

Capability retention is calculated only over tasks that passed in the baseline. Regressions are enumerated by task ID and family. Held-out transfer is reported separately. Cost and latency are compared as arithmetic means over matched, observed existing tasks; these summaries can conceal tail latency and subgroup effects, so inspect per-task records as well.

## Evaluator independence

The evaluator requires distinct non-empty `generator_id` and `evaluator_id`, plus `evaluator_independent: true`. These are submitted attestations, not proof of organizational, model, prompt, data, or source independence. A real independent evaluation requires a separately controlled evaluator, blinded candidate identity where feasible, and provenance/read-back of the benchmark and raw results.

## Use

```bash
python tools/auren_capability_eval.py path/to/evaluation.json
python tools/auren_capability_eval.py path/to/evaluation.json --output path/to/report.json
```

## Known limitations

- Does not execute agents or benchmark tasks.
- Does not verify model identity, environment snapshots, raw logs, cost invoices, wall-clock measurements, or evaluator independence.
- Does not calculate confidence intervals, statistical power, inter-rater reliability, tail latency, or family-weighted aggregate effects.
- A task set can be unrepresentative or contaminated; held-out labels alone do not establish external validity.
- A zero baseline cost/latency with a non-zero candidate value makes the percentage delta undefined and therefore fails closed.
- No capability improvement or AGI claim follows from passing synthetic unit tests.

## Required next validation

Before using this for a real capability decision, create a frozen, versioned benchmark with task-family coverage, preregistered thresholds, raw execution logs, repeat runs, blinded independent evaluation, and held-out transfer tasks. Keep failures and benchmark revisions in the evidence record.


## Repeated-run evidence envelope — 2026-11-17

A separate standard-library validator is available as `tools/auren_benchmark_evidence.py`. It does not alter the original capability evaluator's contract.

Each run requires a unique run ID, task/model/evaluator IDs, SHA-256-shaped prompt/output/environment digests, task-set version, timezone-aware timestamp, integer seed, PASS/FAIL outcome, latency, and cost. Baseline and candidate task coverage and per-task seed sets must match. Each task requires at least the explicitly configured number of unique-seed repeats and internally consistent model/evaluator/environment/task-set identifiers.

The report provides per-task pass rate with a Wilson 95% interval, arithmetic mean latency/cost, and nearest-rank empirical p95 latency. Wilson intervals assume independent Bernoulli trials; repeated seeds do not guarantee independence. Empirical p95 is unstable for small samples and is descriptive, not a tail-risk guarantee.

Usage:

```bash
python tools/auren_benchmark_evidence.py path/to/repeated_runs.json
python tools/auren_benchmark_evidence.py path/to/repeated_runs.json --output path/to/report.json
```

The validator checks hash syntax only. It does not retrieve artifact bytes, authenticate hashes, verify model/evaluator identities, inspect invoices, or prove the environment. Its strongest result is eligibility for independent review; automatic promotion and promotion eligibility remain false. The 95% interval and repeated-run summaries are not evidence of causal capability improvement.


## Prior-art crosswalk

- **HELM (Bommasani, Liang & Lee, 2023)** evaluates language models across standardized scenarios and multiple metrics, and releases raw prompts/completions. This supports broad scenario coverage, multi-metric reporting, and inspectable raw evidence. Its repository states that HELM entered maintenance mode on 2026-06-01; it is used here as a methodological precedent, not as an actively evolving benchmark dependency. Paper: https://doi.org/10.1111/nyas.15007 ; framework: https://github.com/stanford-crfm/helm
- **EleutherAI lm-evaluation-harness** uses task versions, sample logging, integrity checks, and supports multiple generations per document. This supports versioned tasks and retaining run-level outputs rather than only aggregate scores. https://github.com/EleutherAI/lm-evaluation-harness
- **Brown, Cai & DasGupta (2001), Statistical Science 16(2):101–133** show that the ordinary Wald interval has poor coverage behavior and recommend Wilson or equal-tailed Jeffreys intervals for small samples. The repeated-run validator therefore uses Wilson intervals for per-task binary pass rates; this does not resolve dependence between repeated runs. DOI: https://doi.org/10.1214/ss/1009213286
- **NIST AI RMF Measure** calls for documenting test sets, metrics, tools, measurement uncertainty, validity/reliability, and independent review. https://airc.nist.gov/airmf-resources/airmf/5-sec-core/ ; https://airc.nist.gov/airmf-resources/playbook/measure/

These precedents justify the measurement design only. They do not validate this implementation's measurements, establish sample-size sufficiency, or prove AUREN capability gains.


## Version 2.0 — paired task-cluster evidence protocol

The repeated-run validator now requires the following per-run metadata in addition to the prior fields:
- task family, benchmark ID/version, and task-set version;
- artifact URI and SHA-256 digest syntax;
- a contamination-review status/reference;
- a blinded-evaluation flag and blind-protocol reference;
- matching baseline/candidate task IDs, task families, seeds, environment, evaluator, benchmark and task-set versions.

The caller must explicitly supply `minimum_repeats`, `minimum_tasks`, `minimum_families`, `bootstrap_resamples` (at least 1,000), and `bootstrap_seed`. The structural minimum is two runs per task, two task clusters, and two task families. These are input-validation floors, **not statistically sufficient sample-size recommendations**. Set higher minima through a preregistered power analysis and representative task sampling.

The primary uncertainty estimate is a paired task-cluster bootstrap: all repeated runs for a sampled task stay together, and the statistic is the unweighted mean across task clusters of candidate-minus-baseline pass-rate. This avoids pretending that repeated runs of the same task are independent task samples. The per-task Wilson interval is retained only as a clearly labelled naive run-level descriptive interval; it must not be interpreted as a task-population confidence interval when repeats are dependent.

### Benchmark contamination protocol

A `REVIEWED` flag and reference are required, but the validator does not authenticate the review. A defensible review should combine:
1. exact and normalized text/near-duplicate overlap checks where training/evaluation corpora are accessible;
2. performance generalization checks using paraphrased, generated same-distribution, and alternative benchmark tasks;
3. multilingual/translated variants, because contamination can cross language boundaries;
4. a private, access-controlled canary or newly authored holdout split where feasible;
5. a contamination transparency record describing methods, access limits, known exposure, and unresolved risk.

ConStat treats contamination as inflated performance that fails to generalize to rephrased, synthetic, or alternative benchmark samples, and estimates the effect using reference models and benchmark comparisons. Yao et al. demonstrate that translated benchmark data can create cross-lingual contamination that simple overlap checks miss. Neither method proves a benchmark is clean in every setting.

### Blinding and evidence custody

The evaluator ID, `evaluator_blinded=true`, blind protocol reference, artifact URI, and artifact digest are submitted fields. They are not proof of independence or custody. A separate reviewer must retrieve the referenced bytes, recompute hashes, confirm access controls and timestamp provenance, verify model/system configuration, and check that the evaluator did not see model identity or candidate conclusions before scoring.

### Current limits

- The validator does not execute models, retrieve artifact URIs, recompute digests, verify timestamps against a trusted clock, or authenticate reviewer attestations.
- The paired bootstrap assumes task clusters are representative and independent enough for the intended inference. Few clusters produce unstable intervals; the two-task floor is not a recommended scientific sample size.
- Reusing a seed does not guarantee identical stochastic conditions unless RNG handling and runtime determinism are controlled and recorded.
- The benchmark package must be frozen before model runs. Changes to task wording, scoring rubrics, tools, system prompts, model versions, or budgets require a new benchmark/protocol version.
- A clean contamination review, blind evaluation, or positive score delta does not alone prove general intelligence, causal understanding, or broad real-world transfer.

### Research basis

- Dekoninck, Müller & Vechev, **ConStat**, NeurIPS 2024: contamination as non-generalizing score inflation; compare primary/reference tasks and models. https://proceedings.neurips.cc/paper_files/paper/2024/hash/a7f89793b9e6f8c6568dbbb6ff727b9b-Abstract-Conference.html
- Yao et al., **Data Contamination Can Cross Language Barriers**, EMNLP 2024: translated benchmark examples can evade simple overlap-based checks. https://doi.org/10.18653/v1/2024.emnlp-main.990
- NIST AI RMF 1.0, Measure 1.3, 2.1, 2.5: independent/internal review, test-set and tool documentation, and validity/reliability/generalization limitations. https://airc.nist.gov/airmf-resources/airmf/5-sec-core/
