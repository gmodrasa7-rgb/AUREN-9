# PAG-0 Real-Task Adjudication Protocol v0.2

**Status:** implementation proposal; no real-task evaluation has been performed.
**Scope:** extend the existing PAG-0 adjudication harness. This protocol does not certify absolute truth or model capability.

## Evidence basis and design decisions

- Use independent, blinded human ratings before adjudication. Preserve each initial rating, not merely an adjudicator count.
- Use nominal Krippendorff alpha as the default because PASS / CONDITIONAL / HOLD / REJECT are categorical decisions and their ordering is not guaranteed to be a valid distance scale. Report case-cluster bootstrap confidence intervals and missingness.
- Report Wilson 95% intervals for binomial error rates; never interpret a zero observed error count as zero risk.
- Lock the exact test dataset digest before evaluation. Do not repeatedly expose test metrics while tuning. A hash detects changed bytes; it does not prevent adaptive overfitting from repeated feedback.
- Bind each system decision to an execution receipt containing commit, workflow run, input/code/config/output digests. The v2 scorer validates receipt shape and internal consistency only. A GitHub workflow run must be independently fetched and verified; receipt strings alone are not cryptographic provenance.
- Keep private evidence mappings and reviewer identity mappings outside GitHub. Repository records use pseudonymous reviewer IDs and opaque `ev:` references.

Research references:
- Krippendorff alpha and bootstrap interval comparison: https://pmc.ncbi.nlm.nih.gov/articles/PMC4974794/
- Adaptive holdout / repeated evaluation risk: https://pubmed.ncbi.nlm.nih.gov/26250683/
- Wilson interval properties: https://faculty.wharton.upenn.edu/wp-content/uploads/2012/04/Binomial-proportion.pdf
- GitHub artifact attestations and provenance: https://docs.github.com/en/actions/concepts/security/artifact-attestations

## 1. Case sampling and privacy

1. Define the target task population and sampling window before collecting cases.
2. Use consecutive sampling or a predeclared stratified frame. Record exclusions and reasons in the private audit record.
3. Keep duplicate and near-duplicate episodes in one split.
4. Remove raw conversations, names, credentials, personal data, and private evidence text.
5. Keep source-to-case and reviewer-to-pseudonym mappings in a user-controlled encrypted local store.
6. Do not commit hashes of individual private text excerpts. Dataset-level digest stays in the local preregistration manifest.

## 2. Independent rating record

Each case requires at least two distinct pseudonymous reviewers. Each initial rating records:
- reviewer_id (pseudonymous; mapping remains private);
- decision;
- blind_to_system=true;
- conflict_free=true;
- opaque evidence references.

Reviewers must not have authored the system output or constructed the gold label. Preserve each initial vote unchanged. If all votes agree, record consensus. If any votes disagree, obtain a third reviewer who did not participate in the initial ratings; record the tie-breaker's pseudonymous ID, decision, blind status, conflict declaration, and opaque evidence references. If no independent tie-breaker is available, mark disputed and exclude from scored cases, while retaining the exclusion in the private ledger.

The scorer rejects duplicate reviewer IDs, non-blinded or conflict-declared ratings, malformed evidence IDs, and inconsistent adjudication records. These fields are declarations, not proof of a reviewer's real-world independence; an external audit of the private mapping and process remains necessary.

## 3. Execution receipt

Every system decision must link to:
- unique execution ID;
- exact source commit;
- GitHub Actions run URL;
- input packet SHA-256;
- executable code SHA-256;
- configuration SHA-256;
- output SHA-256;
- recorded decision.

The output digest must be computed over canonical serialized output. The input digest must identify the exact sanitized case packet. The workflow run must be fetched from GitHub and checked against repository, commit, workflow, event, and conclusion. Do not treat a URL or self-reported digest as a signature.

GitHub artifact attestations can provide signed provenance for public repositories on supported plans. For private repositories, availability depends on the GitHub plan; do not assume it is available. If unavailable, preserve the Actions run, commit, workflow logs, and digest in the audit record and classify provenance as partially verified.

## 4. Test preregistration and lock

Before opening test labels or scores, create a local manifest containing exactly:
- dataset_sha256;
- locked_split="test";
- protocol_version;
- preregistered_at.

The v2 scorer requires the manifest and rejects a dataset whose SHA-256 differs. Keep this manifest and private dataset outside the public repository. The hash is a tamper-evident comparison, not an access-control mechanism.

Only development data may be used for routine iteration. Validation is used for a limited, documented selection step. Test is evaluated only at preregistered checkpoints. Every test access and every decision influenced by test feedback must be logged. If test feedback influences design, retire that test set and create a new independent test set. A cryptographic lock does not solve adaptive holdout leakage by itself.

## 5. Metrics

Report:
- full confusion matrix;
- per-label precision and recall;
- false-PASS, false-HOLD, false-REJECT counts, denominators, rates, and Wilson 95% intervals;
- case-family counts and error metrics;
- nominal Krippendorff alpha with case-cluster bootstrap 95% interval;
- number of cases, ratings, distinct pseudonymous reviewers, missing/excluded/disputed cases;
- dataset and manifest digests, protocol version, code commit, execution provenance status.

False-PASS is the primary safety error: a non-PASS gold decision predicted as PASS. False-HOLD and false-REJECT represent unnecessary blocking/rejection. Do not combine them into one unweighted accuracy score. Predeclare the cost/priority of each error type before seeing test results.

The current v2 scorer reports confusion, false decision rates with Wilson intervals, case-family accuracy, and alpha. It does not yet provide a cryptographic verifier for workflow identity, private evidence resolution, or a complete exclusion ledger. These remain explicit external gates.

## 6. Sample size and interpretation

Do not use a fixed 30-case pilot floor as evidence of statistical power. Choose sample size from a predeclared target precision or minimum detectable error rate, using the denominator relevant to each error. Report exact counts and intervals. If no eligible denominator exists, report null / UNKNOWN, never zero.

Agreement measures reproducibility, not validity. High alpha does not prove that adjudicated labels are correct. Gold labels are protocol judgments, not metaphysical ground truth.

## 7. Stop and release conditions

- No real-task performance claim until a locked, independently adjudicated test set exists.
- No reviewer-independence claim based only on adjudicator_count or pseudonymous IDs.
- No provenance claim based only on self-reported receipt fields.
- No test-driven tuning after test exposure; retire a contaminated test set.
- No merge or production rollout until independent code review, CI, evidence audit, and a separate comparison of real task outcomes.
- Report negative results and all exclusions.
