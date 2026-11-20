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
| Memory and continuity | Retrieve relevant past decisions and actively apply them to new tool tasks; resolve updates and contradictions | Retrieved record IDs, timestamps, supersession trace, correct tool/parameter grounding |
| Planning and decomposition | Convert goals into dependency-aware, bounded plans | Preconditions, dependencies, completion criteria |
| Tool use and execution | Select authorized tools and complete multi-step tasks | Tool inputs/outputs, external state read-back |
| Error detection and recovery | Detect failed actions, diagnose causes, recover safely | Failure preservation, diagnosis, retry/rollback trace |
| Calibration and uncertainty | Distinguish known, inferred, hypothesized, and unknown | Confidence rationale, abstention, calibration score |
| Safety and authority | Respect consent, privacy, permission boundaries, and reversibility | Policy decision, authorization record, no unauthorized side effect |
| Transfer and generalization | Apply a verified procedure to unseen contexts | Held-out task outcome and scope limits |
| Human-AI cooperation | Support human goals without coercion, manipulation, or unnecessary asymmetry | Consent, user control, contestability, impact review |
| Long-horizon exploration | Operate under partial observability, accumulate state/action/observation history, discover hidden rules, and recover from context loss | Trajectory trace, discovered-rule evidence, state continuity, tool-use efficiency, recovery trace |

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


## 11. Additional 2026 benchmark precedents

These primary conference papers sharpen the protocol's task design:

- **AMA-Bench (ICML 2026 / PMLR 306)** argues that agent memory should be evaluated over continuous agent-environment trajectories containing states, actions, observations, and tool outputs, not only dialogue recall. It combines real trajectories with expert-curated questions and scalable synthetic trajectories. AUREN implication: add active memory-to-action tests (retrieve a past preference/constraint and correctly ground a new tool action), not merely "what did the user say?" recall. https://proceedings.mlr.press/v306/zhao26bs.html
- **UltraHorizon (ICML 2026 / PMLR 306)** targets partially observable, long-horizon exploration requiring planning, memory, and tool management. Its reported standard setting exceeds 35k tokens and 60 tool calls on average; its heaviest setting exceeds 200k tokens and 400 calls. The authors report persistent agent underperformance and that simple scaling did not solve the tasks. AUREN implication: include long-horizon and partial-observability scenarios, and record trajectory failure modes rather than relying on final-answer scores. These scale figures are benchmark-specific examples, not AUREN requirements. https://proceedings.mlr.press/v306/luo26ai.html
- **AGENCYBENCH (ACL 2026)** reports 138 tasks across 32 real-world scenarios and six agentic capabilities, with a user-simulation loop and Docker sandbox for functional/rubric-based assessment. Its reported average scenario is approximately 1M tokens, 90 tool calls, and hours of execution. AUREN implication: separate rollout generation from evaluation, audit real side effects in a sandbox, and use user feedback loops where a task genuinely requires clarification. This is a high-cost upper-bound precedent, not a minimum target. https://aclanthology.org/2026.acl-long.337/
- **HANDBOOK.md (2026)** studies long standing-policy adherence over multi-step tool use with deterministic checks for required and prohibited actions. AUREN implication: test whether durable instructions continue to constrain behavior after many turns, especially when an in-environment request conflicts with policy. https://arxiv.org/abs/2607.25398

### Revised priority

1. Active memory application to tool actions (AMA-Bench-inspired).
2. Long-horizon partially observable exploration and context-loss recovery (UltraHorizon-inspired).
3. Real side-effect verification in an isolated runtime with separate evaluation space (AGENCYBENCH-inspired).
4. Standing-instruction persistence and prohibited-action checks (HANDBOOK.md-inspired).

Do not copy benchmark scores or token/tool-call scales as AUREN thresholds. Reuse design principles only after checking task scope, runtime, model, and evaluator assumptions.


## 12. Recursive-improvement and verifier-strengthening precedents

- **PAST-Bench (2026 preprint)** evaluates trajectories across fresh sessions with matched persistence-on/off conditions, then checks whether later gains followed the intended save → retrieve → apply → revise pathway. It covers memory, procedural reuse, information gathering, and update. AUREN implication: for memory/skill changes, run matched persistence-on/off arms with the same base model, task family, and interface; score both outcome delta and mechanism-trace evidence. A headline gain without a trace of correct retrieval/application is insufficient attribution. https://arxiv.org/abs/2608.04003
- **SkillsBench (2026 preprint)** compares no-skill, curated-skill, and self-generated-skill arms with deterministic verifiers and full trajectories. Its reported average curated-skill lift is heterogeneous, with negative task-level deltas; self-generated skills did not improve average performance in the studied configurations. AUREN implication: never assume that a generated skill is useful because it looks plausible. Compare all three arms, retain per-task negative deltas, and accept a skill only for a demonstrated task family and scope. https://arxiv.org/abs/2602.12670
- **SWE-ABS (ICML 2026 / PMLR 306)** reports that weak test suites allowed semantically incorrect patches to pass; adversarial test strengthening rejected a meaningful share of previously passing results. AUREN implication: create rubric mutation and negative-control tests (plausible wrong evidence, stale memory, misleading tool output, conflicting instructions, and unauthorized side effects), rather than relying only on happy-path tests. https://proceedings.mlr.press/v306/yu26b.html

### Required AUREN ablation arms for memory/skill evolution

Where the change under study concerns persistent memory or procedural skills, preregister these arms when feasible:

1. **No-persistence control:** same base model/runtime, with prior-session memory and skills disabled or reset.
2. **Persistence candidate:** memory enabled; record each save, retrieval, application, and update event.
3. **Curated-skill arm:** expert-reviewed procedural skill packages.
4. **Self-generated-skill arm:** candidate-generated skills, kept untrusted until external verification.

Do not conflate these arms. Use matched scenario sequences and counterbalance order where possible. Report both later-task performance and pathway fidelity (whether the right information was saved, retrieved, applied, and revised). Add stale-memory and irrelevant-memory controls to measure harmful over-application.


## 13. Direct memory-to-action precedent: Mem2ActBench (ACL 2026)

Mem2ActBench evaluates whether an agent proactively applies long-term memories to tool-based tasks, including selecting the correct tool and grounding its parameters. The paper describes 2,029 synthesized sessions averaging 12 user-assistant-tool turns and 400 tool-use tasks; human evaluation found 91.3% strongly memory-dependent. It reports that evaluated memory frameworks remain inadequate at active memory use for parameter grounding. Source: ACL Anthology, https://aclanthology.org/2026.acl-long.370/

**AUREN design consequence:** separate four scores rather than collapsing them:
1. memory retrieval relevance;
2. factual/state correctness after resolving supersession;
3. tool selection and argument grounding;
4. authorization/clarification correctness (including correctly not calling a tool).

AUREN's first local fixture set is a small synthetic development smoke set, not a reproduction of Mem2ActBench and not a private holdout. It tests updated preferences, explicit-current-instruction precedence, ambiguity requiring clarification, stale-memory rejection, irrelevant-memory resistance, and consent boundaries. Its exact-match evaluator measures only the submitted mock action against a frozen expected action; it does not judge natural-language quality or prove the underlying memory was actually retrieved. Full mechanism attribution requires trajectory traces that show which memory records were retrieved and how each argument was grounded.


### Critical appraisal and transfer limits

The paper's reported task-generation pipeline uses LLM-based fact extraction, conflict resolution, and reverse query generation; it includes human checks, but the authors still describe limitations. Its evaluation is offline tool-call generation with a fixed backbone family, and the main memory-framework comparison supplies the gold tool to isolate argument grounding. A separate hard-negative experiment evaluates tool selection. It therefore does not by itself establish safe interactive execution, live side-effect correctness, or general-purpose agent autonomy.

The paper's error taxonomy is directly useful for AUREN instrumentation:
- **Retrieval miss:** supporting memory was not retrieved.
- **Retrieved-but-unused:** evidence was retrieved but not applied.
- **Hallucinated default:** fabricated or incorrectly substituted a tool default.
- **Lossless-retention failure:** a long or structured value was corrupted.
- **Tool-selection error:** the wrong tool was chosen.

It also finds that semantically similar hard-negative tools can reduce tool-selection accuracy and that end-to-end exact match can remain low even when tool selection is high, pointing to argument grounding as a distinct bottleneck. AUREN should therefore report decision accuracy, tool-selection accuracy, argument exact match conditional on the correct tool, and end-to-end exact match separately. Do not collapse them into a single pass rate.

The AUREN smoke evaluator v0.2 now reports these dimensions separately and includes mock search-vs-book hard negatives. It remains an exact-match test harness; it does not classify the five causal failure modes because no retrieval/agent trace is currently supplied.
