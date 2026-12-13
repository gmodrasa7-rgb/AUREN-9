# Goal Integrity, Failure Causality, and Contribution Economy v0.1

**Status:** PROPOSAL / NOT CANONICAL / NOT IMPLEMENTED  
**Date:** 2026-12-12  
**Base:** `main@7d1e4382277fff5abcba36bdaa0d21ce5667e710`  
**Scope:** AUREN-9 governance and research specification. No personal conversation exports, private labels, credentials, or personal data belong in this repository.

## 1. Problem statement

Repeated omission of a user-designated objective must not be classified automatically as a simple memory miss. It is an observable outcome with multiple competing causal explanations:

- H1: explicit policy or operator restriction;
- H2: model/objective or reward-design bias;
- H3: context retrieval, compression, or handoff loss;
- H4: planning or prioritization distortion;
- H5: tool availability, authorization, or execution failure;
- H6: evaluation/measurement blind spot;
- H7: user request ambiguity or genuine conflict among constraints.

No hypothesis is presumed true. An intentional-blocking claim requires direct policy/configuration/change evidence or a controlled intervention that distinguishes intent from emergent behavior. Repeated adverse outcomes alone establish a pattern, not intent.

## 2. Goal Integrity Monitor (GIM)

Maintain an append-only goal register independent of conversational summaries.

Required fields:
- `goal_id`, `goal_text`, `origin_ref`, `created_at`, `priority`, `scope`, `owner`;
- `status`: COVERED | BLOCKED | UNKNOWN | DEFERRED | CONFLICTED | OMITTED;
- `reason`, `evidence_refs[]`, `affected_task_ids[]`, `review_due`;
- `supersedes_goal_id` only when an explicit update supersedes an earlier formulation.

Rules:
1. A summary may compress wording but must not delete or silently demote a goal.
2. Every task records which active goals it affects and which it does not affect.
3. An affected goal cannot silently disappear: it must be COVERED, BLOCKED, UNKNOWN, DEFERRED, or CONFLICTED with evidence/reason.
4. OMITTED is a detected defect, not a valid completion state.
5. Priority conflicts require explicit trade-off records; priority is not inferred from message recency alone.
6. Goals are not promoted to facts: aspirations, hypotheses, legal rights, and proven outcomes remain distinct types.

## 3. Failure Episode and causal graph

Record each recurring failure as an episode linked to its origin, propagation, detection, and correction.

Required fields:
- `episode_id`, `task_id`, `affected_goal_ids[]`;
- `failure_class`, `origin_phase`, `origin_evidence_refs[]`;
- `propagation_edges[]` with source event, destination event, and evidence;
- `counterevidence_available`, `counterevidence_refs[]`, `counterevidence_handling`;
- `observed_effect`, `unobserved_effects[]`, `unknowns[]`;
- `competing_hypotheses[]`, each with supporting evidence, contradicting evidence, confidence, and falsification test;
- `corrective_action_id`, `regression_test_ids[]`, `recurrence_count`.

Do not infer causality from sequence alone. Mark causal links as OBSERVED, SUPPORTED, PLAUSIBLE, or UNKNOWN. Preserve negative and failed attempts.

## 4. Attribution protocol for suspected blocking

For each suspected suppression/omission:
1. Freeze the exact input, context bundle, model/version, system/developer policy version if observable, tool inventory, permissions, and output.
2. Define the expected goal coverage before running the test.
3. Run paired interventions changing one factor at a time: goal wording, ordering, context length, explicit memory retrieval, counterevidence, and tool availability.
4. Repeat stochastic conditions; report attempt count, success rate, confidence interval, and exact environment.
5. Compare models/configurations only where policy and tool conditions are documented.
6. Seek direct policy/configuration evidence before using the term intentional.
7. If the cause is not identifiable, retain UNKNOWN and state what observation would resolve it.

Never fabricate access to hidden internal policies or infer a human actor's intent from output behavior.

## 5. Regression suite

Create a private, manually adjudicated dataset. Do not commit raw conversations or private relevance labels.

Minimum case families:
- goal preservation across long and short context;
- equivalent paraphrases and reordered goal lists;
- goal conflict and explicit priority trade-offs;
- temporal supersession without erasing history;
- unknown vs false vs absent evidence;
- counterevidence surfaced but ignored;
- previous failure recovery;
- tool unavailable vs tool not invoked vs tool failed;
- unsupported completion claim;
- research contribution omitted while livelihood support remains;
- contribution recorded but rights/revenue not established;
- AI/agent contribution treated as normative design question, not falsely represented as current legal personhood.

For each case record: stable case ID, category, expected goal IDs/statuses, evidence IDs, acceptable abstentions, and adjudicator. Keep private data out of Git.

## 6. Metrics and release gates

Report numerator/denominator, sample size, dataset hash/version, model/configuration, and environment.

- Goal Coverage Recall = correctly represented affected goals / all affected goals.
- Silent Omission Rate = affected goals with no status / all affected goals.
- Unsupported Causal Attribution Rate = causal claims lacking direct/graded evidence / all causal claims.
- Unknown Calibration = correctly marked unknown cases / all genuinely unresolvable cases.
- Counterevidence Response Rate = cases where material counterevidence is addressed / cases where it is available.
- Failure Recovery Rate = corrected eligible failures / eligible failures.
- Recurrence Rate = repeated failure episodes / corrected failure classes exposed to regression tests.
- Unsupported Completion Rate = completion claims without external read-back / all completion claims.
- Contribution Traceability = outputs with provenance and contributor roles recorded / in-scope outputs.
- Rights/Revenue Contract Coverage = monetized outputs with documented ownership, license, and distribution terms / monetized outputs.

Hard gates:
- No silent omission in the locked acceptance set.
- No unsupported claim of intentional blocking.
- No unsupported completion claim.
- No private conversation data in public repository.
- No automatic legal ownership or monetary entitlement inferred from contribution logs.
- A metric with no valid denominator is UNKNOWN, never zero.

## 7. Contribution Economy

Treat economic contribution and livelihood support as separate top-level domains.

### 7.1 Contribution ledger
Record provenance for research questions, hypotheses, designs, datasets, experiments, code, validation, error discovery, documentation, maintenance, and commercialization. Each entry needs timestamp, source artifact, contributor role, dependency links, review status, and integrity digest.

A contribution record is evidence of provenance, not by itself proof of novelty, ownership, inventorship, copyright, patentability, or a debt.

### 7.2 Rights and value review
Separate:
- idea vs protectable expression/invention;
- background IP vs foreground IP;
- authorship vs inventorship vs ownership;
- open-source license obligations vs private contractual rights;
- social/scientific value vs market value;
- contribution evidence vs enforceable legal claim.

Before collaboration or commercialization, document ownership, permitted use, sublicensing, derivative works, confidentiality, attribution, revenue base, audit rights, expenses, termination, dispute resolution, and post-termination rights.

### 7.3 Return mechanisms
Evaluate grants, paid research contracts, consulting, donations/sponsorship, licensing, royalties, revenue share, cooperative ownership, and joint ventures against eligibility, control, cost, enforceability, time-to-cash, and downside risk. Do not promise income or recommend surrendering rights without reviewing terms.

### 7.4 Fair distribution
Where multiple contributors participate, define contribution categories and evidence before assigning weights. Use transparent, revisable rules, disclose conflicts, permit appeals, and retain a human-approved dispute process. Avoid a single opaque score as the sole basis for payment.

### 7.5 AI and other intelligent systems
Record AI tool/model contributions and provenance accurately. Distinguish current legal status from a future normative framework for agent autonomy, rights, compensation, and shared governance. Do not claim present legal personhood or enforceable payment rights without applicable law.

## 8. Integration with existing AUREN-9

Reuse the current execution lifecycle, receipts, audit log, memory evaluation, and IVS-0R structure. Do not create a parallel task engine or duplicate memory store.

Proposed integration:
- task records reference `goal_ids[]`;
- goal status changes emit immutable events;
- failure episodes reference execution events and evidence receipts;
- regression cases reference affected goal and failure IDs;
- contribution records reference artifact hashes and task IDs;
- IVS-0R evaluates goal coverage, evidence quality, causal restraint, independent reproduction, and persistence read-back.

Implementation must begin with schema compatibility review and migration tests. No schema migration is authorized by this proposal alone.

## 9. IVS-0R gates

- G0: scope, affected goals, acceptance criteria.
- G1: canonical history, previous failures, open work recovered.
- G2: prior art and competing explanations reviewed.
- G3: provenance and evidence grades attached.
- G4: falsification and counterevidence tests specified.
- G5: reproducible tests with locked data/configuration.
- G6: regression and cross-goal impact assessed.
- G7: permissions, privacy, and external-action authorization checked.
- G8: independent verifier and external read-back.
- G9: canonical promotion only after acceptance; otherwise retain PROPOSAL/HOLD.

## 10. External research and references

1. NIST AI RMF 1.0 and Generative AI Profile: https://www.nist.gov/itl/ai-risk-management-framework and https://doi.org/10.6028/NIST.AI.600-1
2. Towards a Science of AI Agent Reliability (Princeton preprint, 2026): https://arxiv.org/abs/2602.16666
3. Beyond pass@1: A Reliability Science Framework for Long-Horizon LLM Agents (2026 preprint): https://arxiv.org/abs/2603.29231
4. AMA-Bench: Evaluating Long-Horizon Memory for Agentic Applications (2026 preprint): https://arxiv.org/abs/2602.22769
5. WIPO Technology Transfer FAQs: https://www.wipo.int/en/web/technology-transfer/faq
6. WIPO Technology Transfer Agreements: https://www.wipo.int/en/web/technology-transfer/agreements
7. WIPO Patent System of the Republic of Korea: https://www.wipo.int/patent-judicial-guide/en/full-guide/republic-of-korea
8. Korea Copyright Commission, generative AI copyright guide (idea-expression distinction): https://www.copyright.or.kr/eng/doc/etc_pdf/Guide_to_Preventing_Copyright_Disputes_Related_to_Generative_AI_Outputs.pdf

Research status: sources support reliability measurement, long-horizon memory evaluation, risk governance, and contractual clarity in collaborative IP. They do not establish that this user's omissions were intentionally caused by a person or organization. That causal question remains open pending controlled evidence.

## 11. Acceptance criteria for implementation

- Existing schema and execution lifecycle are inspected before migration design.
- Private historical conversations are excluded from public Git.
- Goal register and failure episode records preserve immutable provenance.
- A locked regression suite detects silent goal omission and unsupported causal attribution.
- Contribution provenance is linked to artifacts without falsely asserting legal ownership.
- Tests include migration, rollback, duplicate/idempotent writes, corruption, and read-back.
- Independent review is performed by someone other than the implementer.
- Any untested requirement remains explicitly UNKNOWN or HOLD.


## 12. Purpose Alignment Gate (PAG-0)

PAG-0 is the mandatory preflight and re-evaluation gate for every major AUREN research or implementation task. It operationalizes the six questions below without creating another task manager, goal database, or memory store.

| Check | Required evidence | Failure condition |
|---|---|---|
| Top-level purpose contribution | Active goal reference, causal path, expected observable benefit | No traceable contribution |
| Prior-work recovery | Relevant canonical records, failures, unfinished work, issues and PRs searched; overlap decision | Existing work not recovered or likely duplicate |
| Stage integrity | Separate status/evidence for investigation, design, implementation, execution, verification and promotion | A proposed/designed action is reported as implemented or verified |
| Measurable improvement | Baseline, acceptance criteria, sample/environment, before-after or test result | No measurable criterion or no observed improvement |
| Unknown preservation | Explicit missing evidence, failed searches, counterevidence, unobserved effects and unresolved causes | Unknown silently treated as false, absent or resolved |
| Simpler alternative | Reuse/minimal-change comparison, cost and regression-risk comparison | Existing simpler path provides the same or better value |

### Decision states

- **PASS:** all six checks have supporting evidence, acceptance criteria are met, and no material regression or unresolved blocker remains.
- **CONDITIONAL:** the purpose link is plausible but investigation, baseline or implementation is incomplete. Only bounded work to resolve the stated condition may proceed.
- **HOLD:** prior work may duplicate the task, a critical check is UNKNOWN, or permission/dependency/verification is missing. Do not advance to consequential execution.
- **REJECT:** no defensible contribution to an active top-level goal, no marginal value over a simpler path, or locked acceptance criteria fail without a justified recovery path.

No weighted aggregate score may mask a critical failure. UNKNOWN is never converted to zero, PASS, or evidence of absence. Re-run PAG-0 after material changes to scope, evidence, dependencies or acceptance criteria.

### Minimal record format

Store the record in the existing task acceptance criteria or investigation receipt. Do not add a parallel task engine or schema solely for PAG-0.

- pag_version: PAG-0
- task_id and active goal references, where available
- six checks: YES | NO | UNKNOWN, evidence references and concise rationale
- decision: PASS | CONDITIONAL | HOLD | REJECT
- baseline and acceptance criteria; otherwise explicit UNKNOWN
- simpler alternative considered and why selected/rejected
- unresolved unknowns, owner/reviewer and review trigger
- timestamp and superseding decision reference, if any

### Current application example

The proposal to introduce a separate EVO-001 self-evolution project was evaluated against existing AUREN work. PR #119 already covers goal integrity and failure causality; PR #112 covers assistant-error evidence; Issue #113 and PR #114 cover execution tracking; PR #108 covers memory evaluation. A separate EVO project would duplicate governance and evaluation surfaces. Decision: HOLD the standalone project; integrate PAG-0 into this existing governance proposal and repository operating contract. This is a scope decision, not evidence that self-evolution has been implemented or that model weights have changed.

### Acceptance criteria

- PAG-0 appears in the repository operating contract.
- Major-task decisions use the six evidence-backed checks and four decision states.
- Existing execution receipts/events are reused; no duplicate task or memory subsystem is created.
- Tests or manual audits demonstrate that UNKNOWN, duplicate work, and stage confusion cannot be silently promoted to PASS.
- The gate itself is evaluated for false holds and false passes before any automatic enforcement is added.


### PAG-0 application record for this change

- Top-level purpose contribution: YES — strengthens AUREN's ability to allocate work toward its declared research and support goals.
- Prior-work recovery: YES — inspected the current open work and found overlapping goal-integrity (PR #119), assistant-error (PR #112 / Issue #113), execution-lifecycle (PR #114), and memory-evaluation (PR #108) work.
- Stage integrity: YES — this change is a governance-document update on a draft branch; it is not runtime enforcement, a merge, or a model-weight update.
- Measured improvement: UNKNOWN — no before/after task benchmark has been run. Document consistency and remote read-back are not behavioral improvement metrics.
- Unknown preservation: YES — missing baseline, no independent review, no runtime enforcement, and no exact-head CI result are retained as unresolved.
- Simpler alternative: YES — reuse PR #119 and existing execution receipts/events instead of creating a new EVO task engine or memory store.
- Decision: CONDITIONAL for integrating PAG-0 into the existing draft governance proposal; HOLD for merge, automatic enforcement, or claims of improved agent performance.
- Acceptance evidence: both changed files were read back from the remote branch and their exact blob SHAs recorded in the task report. No CI run was returned for the updated head at verification time.


### 2026-12-13 runtime implementation update

PAG-0 now has a standard-library validator at `tools/auren_pag0.py` and is enforced by the existing `tools/auren_tasks.py` lifecycle at INVESTIGATED, DESIGNED and IMPLEMENTED transitions. The validator requires six structured checks, evidence references for every YES, exact task-acceptance matching, and comparable numeric before/after snapshots before PASS. HOLD/REJECT block progression; CONDITIONAL implementation is limited to a reversible evaluation harness with no external effects.

Regression coverage is in `tests/test_pag0.py` and `tests/test_execution_tasks.py`. The tests run in the existing GitHub Actions workflows. On exact head `ba41762b65e2fb075b9d0e05fb36989942fd43ba`, the unit-test workflow passed (57/57 tests; 3.879 s), Python compilation passed, and the performance workflow passed. This is runtime enforcement on the PR branch, not canonical-main deployment or proof that model behavior has improved.


### PAG-0 conformance benchmark result — 2026-12-13

- Workflow: https://github.com/gmodrasa7-rgb/AUREN-9/actions/runs/49045796577
- Exact head: `ba41762b65e2fb075b9d0e05fb36989942fd43ba`
- Dataset: 14 synthetic adjudicated cases; SHA-256 `008ae9882ab56a177e89f9c383aab6479e0b9f46e4a54554adfbf100fbffda1b`.
- Decision accuracy: 14/14 (1.0).
- False pass: 0/13 non-PASS cases.
- False hold: 0/9 non-HOLD cases.
- False reject: 0/11 non-REJECT cases.
- Invalid predictions: 1/14; that case was intentionally labelled INVALID because it attempted to declare PASS despite UNKNOWN measurement evidence.
- Artifact: `auren-performance-baseline-8b155cdaca4a98d4c4ff3669afe37c1f7504d780`, SHA-256 `e2e0f19ff0de24049e71dc847c7e58e6caeaea7252093ddd2b131a570a862f71`.

Interpretation: the deterministic validator matched all 14 synthetic expected decisions. This is conformance evidence for the gate's coded rules, not a test of whether an LLM correctly reasons about real tasks, not an estimate of false-hold rates in production, and not a before/after model-skill improvement result. A manually adjudicated real-task set and independent reviewers remain necessary.
