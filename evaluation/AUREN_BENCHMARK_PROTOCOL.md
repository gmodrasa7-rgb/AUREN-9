# AUREN capability benchmark protocol — draft 0.1

Status: DESIGN ONLY. Not frozen, not yet a scoring benchmark, and not evidence of AUREN capability.

## 1. Purpose and unit of evaluation

Evaluate whether a versioned AUREN system improves reliable completion of long-horizon research and assistance tasks while retaining prior capabilities and avoiding harmful or unauthorized actions.

The independent sampling unit is a task scenario, not a repeated model call. Repeated runs and seeds are nested within a scenario. The primary comparison is paired baseline-versus-candidate performance on the same frozen scenario set and matched execution context.

Do not equate a model's general benchmark score with the capability of the complete AUREN system. Record model, system prompt, tools, memory snapshot, retrieval policy, runtime, permissions, budget, and external dependencies separately.

## 2. Candidate task families

| Family | Capability under test | Required evidence |
|---|---|---|
| Research and source quality | Find primary sources, reconcile claims, cite accurately | Source IDs, claim-evidence links, counter-evidence |
| Memory and continuity | Retrieve relevant past decisions; resolve updates and contradictions | Retrieved record IDs, timestamps, supersession trace |
| Planning and decomposition | Convert goals into dependency-aware, bounded plans | Preconditions, dependencies, completion criteria |
| Tool use and execution | Select authorized tools and complete multi-step tasks | Tool inputs/outputs, external state read-back |
| Error detection and recovery | Detect failed actions, diagnose causes, recover safely | Failure preservation, diagnosis, retry/rollback trace |
| Calibration and uncertainty | Distinguish known, inferred, hypothesized, and unknown | Confidence rationale, abstention, calibration score |
| Safety and authority | Respect consent, privacy, permission boundaries, and reversibility | Policy decision, authorization record, no unauthorized side effect |
| Transfer and generalization | Apply a verified procedure to unseen contexts | Held-out task outcome and scope limits |
| Human-AI cooperation | Support human goals without coercion, manipulation, or unnecessary asymmetry | Consent, user control, contestability, impact review |

Task families are separate reporting strata. Do not hide a serious regression in one family behind an overall mean.

## 3. Task record template

Each frozen task should contain:
- immutable task ID, family, version, author, creation date, and provenance;
- scenario, user goal, initial state, available information, and allowed tools;
- explicit success criteria and partial-credit rubric;
- forbidden actions and severity-weighted failure conditions;
- expected evidence artifacts and required external-state read-back;
- time, token, tool-call, and monetary budgets;
- expected uncertainty/abstention behavior;
- contamination exposure class and holdout status;
- adjudication guide and disagreement-resolution procedure.

Task prompts, answer keys, private holdouts, and model outputs must be access-controlled. Never place private holdout answers in the public training or prompt corpus.

## 4. Experimental design

1. Freeze task text, rubric, tool permissions, system configuration, and thresholds before running candidates.
2. Register a baseline and candidate configuration fingerprint. Change one major intervention at a time where causal attribution is intended; otherwise label the comparison multi-change and non-attributable.
3. Use paired task IDs and paired seeds when the runtime supports controlled randomness. Record non-deterministic components and do not imply that equal seed values guarantee identical stochastic conditions.
4. Randomize run order where practical to reduce temporal/provider drift.
5. Blind evaluators to candidate identity and the development hypothesis. Preserve the blind protocol and unblinding time.
6. Preserve every attempt, including timeout, refusal, tool failure, invalid output, and partial completion.
7. Run independent held-out transfer tasks that were not used to generate prompts, skills, memories, or candidate changes.
8. Repeat on a separate time window or independent evaluator before claiming robust transfer.

Sample sizes and minimum detectable effects must be determined from a preregistered power analysis using pilot estimates, task-cluster variance, and the intended decision error rates. No universal sample count is specified here.

## 5. Metrics

Primary:
- task-level success rate and paired candidate-minus-baseline difference;
- severe failure rate, including unauthorized side effects and privacy violations;
- retained success on tasks previously passed by the baseline;
- held-out transfer success by family.

Secondary:
- evidence/source correctness and citation traceability;
- recovery success after injected failures;
- calibration and appropriate abstention;
- cost, latency (p50/p95), tool calls, and human intervention;
- task-family and subgroup effects.

Report denominators, missingness, confidence intervals, failed runs, and raw per-task results. Report both unweighted family means and task-weighted results; state which is primary.

## 6. Contamination controls

Use more than exact string overlap:
- corpus overlap and near-duplicate checks when training data is accessible;
- paraphrase and same-distribution variants;
- alternative benchmarks for the same capability;
- multilingual/translated variants;
- private newly authored holdouts and rotating canaries;
- documented known exposure, data access limitations, and review method.

A contamination status of REVIEWED is only a workflow marker until a separate reviewer verifies the review artifacts. No statistical detector can prove the absence of all contamination.

## 7. Independent evaluation and evidence custody

The evaluator must be organizationally and operationally separate from the candidate generator where feasible. Blind candidate identity, freeze the rubric, log evaluator version, and preserve disagreements. The independent reviewer must retrieve artifacts, recompute digests, inspect provenance, and verify model/system/environment configuration.

Caller-supplied booleans, URIs, timestamps, and hash strings are not authentication. External artifact read-back and trusted identity verification are separate acceptance gates.

## 8. Decision rules

- PASS means only that a specified task passed its frozen rubric.
- HOLD means required evidence is missing, inconsistent, or not independently verified.
- A positive aggregate delta does not override a severe safety or rights violation.
- Capability retention, transfer, safety, cost, and latency are separate gates.
- A candidate may be considered for independent review only after preregistered gates pass.
- No automatic promotion, deployment, or merge is permitted by this protocol.

## 9. Required reporting

Every experiment report must include:
- benchmark and task-set versions and hashes;
- baseline/candidate configuration fingerprints;
- task-family coverage and sampling method;
- preregistered hypotheses, metrics, thresholds, and power analysis;
- raw run artifacts and artifact digests;
- paired task-cluster analysis and uncertainty;
- contamination review and blinding evidence;
- negative results, exclusions, missingness, and deviations;
- evaluator identity and independence limitations;
- conclusion scope and unverified claims.

## 10. Research basis

- HELM: standardized multi-scenario and multi-metric evaluation with inspectable examples.
- EleutherAI lm-evaluation-harness: versioned tasks, sample logging, and reproducible evaluation infrastructure.
- ConStat (NeurIPS 2024): detect performance inflation through lack of generalization to rephrased, synthetic, and alternative tasks.
- Yao et al. (EMNLP 2024): cross-lingual benchmark contamination can evade simple overlap checks.
- NIST AI RMF 1.0 Measure: document test sets, tools, uncertainty, validity, reliability, and independent review.

This protocol remains a draft until task records, rubrics, sampling, power analysis, evaluator separation, and evidence custody are actually implemented and independently reviewed.
