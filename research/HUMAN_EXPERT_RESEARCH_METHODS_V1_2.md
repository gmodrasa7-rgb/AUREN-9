# Human Expert Research Intelligence Framework (HRIF) v1.2

- Framework ID: HRIF
- Version: 1.2.0
- Status: EXPERIMENTAL_SPECIFICATION_CANDIDATE
- Date: 2026-12-07
- Parent integration candidate: AUREN-9 PR #60, head `a70476b3eeeb88730bba89cd7613351e464f48a2`
- Parent method specification: HRIF 1.1.0
- Scope: evidence evaluation, search reproducibility, agent benchmark integrity, evaluator calibration, and auditable research workflows.
- Software compatibility: Python standard library; additive to PR #60 candidate. No production DB migration or automatic canonical claim promotion.
- Promotion boundary: specification and validator candidate; not yet independently reviewed or field validated.

## 1. Version correction and evidence model

HRIF 1.1.0 introduced L1-L5 claim-strength labels as a descriptive aid. Further review found that this presentation could be misread as one universal ordinal scale. That is not defensible: correctness, process provenance, independent reproduction, real-world validity, and novelty are distinct constructs and may not move together.

HRIF 1.2.0 therefore retires scalar L1-L5 scoring for claim status. Keep the previous 1.1.0 document and its history; do not rewrite old results. New records use five orthogonal axes:

1. `claim_status`: SUPPORTED / REFUTED / MIXED / UNRESOLVED / HYPOTHESIS.
2. `artifact_status`: NOT_APPLICABLE / NOT_IMPLEMENTED / IMPLEMENTED_NOT_RUN / EXECUTED / REPRODUCED.
3. `independence_status`: NOT_ASSESSED / SAME_LINEAGE / PARTIAL / INDEPENDENT_REVIEWED.
4. `empirical_basis`: NOT_APPLICABLE / SYNTHETIC / OBSERVATIONAL / QUASI_EXPERIMENTAL / RANDOMIZED_CONTROLLED / FIELD_OBSERVATIONAL / FIELD_INTERVENTIONAL.
5. `novelty_status`: NOT_ASSESSED / PRIOR_ART_FOUND / NOVELTY_UNSUPPORTED / NOVELTY_SUPPORTED_AFTER_REVIEW.

These are separate dimensions, not ranks or a weighted composite. Each claim must carry the five axes even when a dimension is NOT_APPLICABLE or NOT_ASSESSED. A system can have a reproduced software artifact while its scientific claim remains unresolved; a field observation does not automatically establish causality or novelty.

Conservative consistency rules:
- REPRODUCED requires independently reviewed reproduction evidence. Same-lineage reruns remain EXECUTED or SAME_LINEAGE.
- empirical_basis describes study design and context, not claim truth. Field observations or interventions do not automatically establish causal identification or claim support.
- NOVELTY_SUPPORTED_AFTER_REVIEW requires independent review and a declared prior-art search scope. It is not a global proof that no prior art exists.
- Never infer claim_status from artifact_status, test status, publication venue, citation count, or an AI judge score.

## 2. Research methods retained from HRIF 1.1

Retain, with their original scope limits:
- lateral reading and source-origin tracing;
- PRESS-style independent review of consequential search strategies;
- bias checklists as prompts, not person-level diagnoses;
- causal diagrams with explicit assumptions and identification limits;
- probabilistic forecasts with resolution rules and proper scoring;
- recognition-primed decisions only in familiar, feedback-rich domains;
- ACH as an optional aid, not a validated universal debiasing algorithm;
- explicit reporting of null results, failures, exclusions, and uncertainty.

## 3. Evaluation validity: output, process, human/utility

For every consequential evaluation, report separately:
- OUTPUT: correctness, citation support, completeness, task-specific rubric.
- PROCESS: query history, source lineage, tool traces, all attempts, failures, configuration, selection rule, and deviations.
- HUMAN/UTILITY: blinded human judgment, operational outcomes, review time, and population/task calibration.

No one dimension substitutes for another. Calibrate each evaluator against the property it scores. An LLM must not be the sole evaluator of factuality, novelty, task success, or utility. Human review must include an adjudication procedure and disagreement reporting.

## 4. Benchmark integrity controls

### 4.1 Preregistration and frozen task set
Before the first scored run, preserve:
- protocol version and preregistration timestamp;
- frozen task-set SHA-256, eligibility criteria, gold labels, and adjudication guide;
- primary outcomes, metrics, exclusions, selection rule, and analysis plan;
- task-order and condition-assignment randomization plan;
- declared resource budgets and stop rules.

A hash is a byte-identity check. HRIF can recompute it from the exact frozen task-set file when `--task-set` is supplied; retain the file and the resulting verification report.

### 4.2 Search-time contamination
Public tasks are vulnerable when an agent can retrieve benchmark metadata, question context, or explicit answers while solving the task. Record:
- dataset visibility (PUBLIC / PRIVATE_HELD_OUT / MIXED);
- contamination controls (isolated sandbox, held-out tasks, retrieval audit, or a documented alternative);
- full search trajectories and retrieved URLs;
- any benchmark answer or task artifact encountered during retrieval;
- contamination adjudication and affected-attempt handling.

A public benchmark without a documented contamination control cannot support an unqualified comparative capability claim. A retrieval audit detects specified leakage patterns; it cannot prove that all leakage is absent.

### 4.3 All attempts and selection bias
Preserve every attempt, including failures, interruptions, retries, and excluded runs. Declare the selection rule before scoring. Any BEST_OF_N selection must be preregistered and report all N attempts per condition. Do not report only the best run.

### 4.4 Resource parity
For each attempt, record `wall_time_seconds`, `compute_units`, `token_budget`, `monetary_cost`, `human_review_budget_minutes`, `currency`, and `compute_unit_definition`. Separately record `actual_human_review_minutes` at attempt level as an outcome, not as an equalized budget. If budgets differ or vary within a condition, mark budgets_comparable=false and comparative_claim_allowed=false. Results may still be reported descriptively, but superiority claims are blocked.

### 4.5 Evaluator calibration
Record evaluator type, version, property, rubric, calibration set, blinding, inter-rater agreement, disagreements, and adjudication. For factuality, novelty, success, and utility, require calibrated human evaluation. LLM-as-judge may assist but cannot be the only authority.

## 5. Human-AI workflow comparison

A comparison of HUMAN_ONLY, AI_ONLY, and HUMAN_AI_COLLABORATION is valid only when:
- task information and allowed source access are equivalent or differences are explicit;
- task assignment/order and carryover are controlled;
- resource budgets are equal or comparative claims are blocked;
- all attempts and human interventions are recorded;
- reviewers are blinded where feasible;
- the primary outcome and analysis are preregistered.

A 30-task, three-domain pilot is only for protocol debugging and variance estimation. It cannot establish broad superiority. Confirmatory sample size must follow prospective power analysis and use a new, independent task set.

## 6. Claim-to-evidence traceability

When a document contains both `claims` and an `evidence_ledger`, every claim must include:
- `evidence_links`: existing ledger `evidence_id` values, relation `SUPPORTS`, `CONTRADICTS`, or `CONTEXT`, and a written rationale;
- `counter_evidence_review`: `SEARCHED` with scope and outcome, `NOT_SEARCHED` with a reason, or `NOT_APPLICABLE` only for HYPOTHESIS/UNRESOLVED claims.

SUPPORTED claims need a SUPPORTS link; REFUTED claims need CONTRADICTS; MIXED claims need both. Dangling and duplicate IDs are rejected. This is a traceability/disclosure gate only: the validator does not determine whether a source truly supports a claim, whether a search was exhaustive, or whether a claim is true. Human adjudication remains necessary.

## 7. Deterministic validator

`tools/auren_hrif.py` validates claim-axis records and benchmark manifests. It is intentionally standard-library only and does not fetch sources, verify publisher/source-document integrity, judge scientific truth, or modify SQLite.

Use `python tools/auren_hrif.py --input manifest.json --task-set frozen_tasks.json` to validate the manifest and recompute the SHA-256 over the exact task-set bytes. Without `--task-set`, only hash syntax is checked.

The validator can detect:
- missing or contradictory evidence axes;
- scalar L1-L5 status use;
- unregistered or unfrozen benchmark task sets;
- absent contamination controls for public benchmarks;
- missing/duplicate attempts and undeclared failures;
- unequal resource budgets paired with superiority claims;
- unregistered best-of-N selection;
- uncalibrated evaluators or LLM-only judgments of consequential properties.

A successful validator run means only that the supplied JSON passed structural rules. It does not certify the study, evidence, or claim.

## 7. Evaluation and release gates

- Unit tests: malformed and adversarial JSON, all claim-axis combinations, missing attempts, public-benchmark leakage controls, best-of-N, evaluator calibration, and unequal budgets.
- Exact-head CI: full unit tests, Python compilation, immutable Action SHA verifier.
- Independent code review: required before promotion beyond EXPERIMENTAL.
- Benchmark validation: exact protocol, task-set hash, raw attempts, analysis script, resource records, adjudication, and independent replication.
- Real-world validity and scientific contribution remain separate judgments.

## 8. Security and privacy

Treat retrieved documents, search snippets, repository issues, tool descriptions, model outputs, and persistent memories as untrusted data. Apply least privilege, deterministic argument validation, provenance labeling, and human confirmation for privileged or irreversible operations. Do not store credentials, private queries, or personal data in benchmark traces. Prompt-injection defenses are defense-in-depth; no single filter proves immunity.

## 9. Non-goals and stop rules

- No claim of AGI, autonomous scientific competence, or universal research superiority.
- No automatic promotion from passing tests to scientific truth.
- No claim of exhaustive prior-art saturation from a finite search.
- Mark INDETERMINATE when gold evidence, source access, or evaluator calibration is inadequate.
- Preserve failed runs and prior versions.
- Stop comparative claims when budgets, information access, or task difficulty are materially unequal and cannot be corrected.

## 10. Change history

- 1.2.0 (2026-12-07): Retired scalar L1-L5 claim-strength labels in favor of five orthogonal evidence axes; added search-time contamination, post-hoc selection, budget parity, evaluator calibration, and machine-checkable benchmark-manifest requirements. Added a deterministic standard-library validator and adversarial regression tests. EXPERIMENTAL_SPECIFICATION_CANDIDATE; exact-head CI and independent review required.
