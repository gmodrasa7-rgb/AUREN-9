# HRIF Changelog

## 1.0.0 — 2026-12-07
Status: DOCUMENTED_PROPOSAL

- Established the human-expert research method specification.
- Adopted lateral reading, PRESS-style search review, bias diagnostics, causal reasoning, probabilistic forecasting, conditional recognition-primed decisions, and ACH evidence limits.
- Documentation only; no runtime or schema change.

## 1.1.0 — 2026-12-07
Status: DOCUMENTED_PROPOSAL

- Added automated-research evaluation dimensions, claim-strength labels L1-L5, evaluator calibration, resource budgets, attempt-selection disclosure, and reproducibility records.
- Expanded evidence ledger from 10 to 14 records.
- Added benchmark protocol v0.1.
- Documentation only; no runtime or schema change.

## 1.2.0 — 2026-12-07
Status: EXPERIMENTAL_SPECIFICATION_CANDIDATE

- Retired scalar L1-L5 claim-strength labels because they can be misread as a universal ordinal scale.
- Replaced scalar status with five orthogonal axes: claim, artifact, independence, empirical basis, and novelty status.
- Added search-time contamination, benchmark leakage, post-hoc selection, evaluator calibration, and budget-parity controls, separating human-review allocation from actual human effort.
- Added deterministic standard-library validator at tools/auren_hrif.py and adversarial tests/test_hrif.py.
- Added benchmark protocol v0.2 and extended evidence ledger to 23 records.
- Updated CI pull_request base-branch coverage for the clean-main integration candidate.
- No production database, external provider, or canonical claim was modified.
- Added evidence-ledger structural validation: unique record IDs, required authors/year/title/publication/design/decision, HTTPS locator syntax, and explicit support/limitation fields. This checks record completeness only; it does not establish source existence, peer-review status, factual accuracy, or evidentiary fit.
- Added four ledger-validation regression tests covering valid records, duplicate IDs, insecure URLs, invalid years, missing limitations, and document integration.
- Follow-up compatibility audit found legacy records without a separate publication field; the validator now accepts either publication metadata or a DOI, and missing bibliographic metadata for HRIF-S004, S006, and S008 was filled from publisher/index records. A repository-side structural cross-check of all 20 records found no remaining missing required fields; source truth and URL reachability are not implied.
- Exact-head CI for this validator extension has not yet been observed; promotion remains blocked pending green CI and independent review.
- Exact-head CI and independent review required before promotion.
- Independent audit correction: synchronized evidence-ledger status and parent integration SHA; validator now rejects undeclared/post-hoc selection-rule labels and requires explicit preregistration for every selection rule.
- Added two counter-evidence records (20 total): ACL GEM 2026 systematic review showing no universally reliable contamination detector, and an October 2026 preprint whose scorer validation failed and matched-control result remained inconclusive.
- PR #62 branch synchronized with the latest PR #60 integration head and current main history; synchronization was ancestry-only and did not alter the validated file tree.

- Added HRIF-S021 to S023: 2026 lifecycle survey, peer-reviewed EMNLP Findings study of search-time contamination, and a clearly labelled benchmark-audit preprint. Their differing publication status and scope limitations are retained.


- Added claim-to-evidence traceability: ledger ID integrity, relation/rationale fields, status-to-relation consistency, and explicit counter-evidence search scope/outcome. Structural only; no automatic truth adjudication.


## Claim-evidence traceability extension — 2026-12-07
- Added claim-to-ledger ID validation, unique-link checks, relation/rationale requirements, and status-consistent evidence relations.
- SUPPORTED/REFUTED/MIXED claims require a documented counter-evidence search scope and outcome; HYPOTHESIS/UNRESOLVED may explicitly mark the review not applicable.
- Added regression coverage for valid links, dangling IDs, mixed evidence, missing counter-evidence search, missing ledger, and malformed JSON types.
- First CI attempt exposed one missing gate: a SUPPORTED claim could declare NOT_SEARCHED. The validator was tightened to require SEARCHED for SUPPORTED/REFUTED/MIXED; the failure is preserved in Actions history.
- Latest source hardening commit: 1264afe5cd4937e546820fd3ddae3f2163072a56. Exact-head CI has not yet been observed; no promotion or merge.
- This extension validates traceability metadata only. It does not prove the source actually supports the claim or that counter-evidence searching was exhaustive.
