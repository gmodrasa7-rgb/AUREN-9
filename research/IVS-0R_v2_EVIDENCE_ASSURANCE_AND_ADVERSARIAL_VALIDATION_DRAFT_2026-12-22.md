# IVS-0R v2.0 — Evidence Assurance and Adversarial Validation

**Status:** DRAFT SPECIFICATION / NOT IMPLEMENTED  
**Date:** 2026-12-22  
**Target:** AUREN-9; compatible with the existing nine-stage IVS-0R lifecycle  
**Compatibility rule:** Preserve v1.0 decisions, receipts, schemas, and historical outcomes. v2.0 is additive; it does not silently reinterpret old PASS/FAIL/INDETERMINATE records.

## 1. Purpose and decision

IVS-0R v2.0 strengthens evidence quality, independent reproduction, uncertainty reporting, search completeness, benchmark validity, and correction propagation. It does not replace the nine-stage lifecycle:

RECOVER → RESEARCH → VERIFY → ANALYZE → REFINE → IMPROVE → EXECUTE → VALIDATE → PERSIST.

The seven assurance controls below operate across those stages. They are controls, not seven more mandatory workflow stages.

**Core decision:** a structurally valid ledger is not proof that its assertions are true. Preserve the current fail-closed distinction:
- **FAIL:** a required invariant is contradicted, a test fails, or evidence integrity is broken.
- **INDETERMINATE:** evidence is missing, unauthenticated, correlated, inaccessible, insufficiently powered, or not independently reproduced.
- **PASS:** every declared acceptance criterion has adequate evidence, required independent checks succeeded, and the result is reproducible within the declared scope.

A PASS is always scoped to a claim, version, population, environment, and date. It is not a universal truth label.

## 2. Verified baseline and existing work to reuse

The main-branch baseline inspected for this proposal includes:
- `research/IVS-0R_INDEPENDENT_VERIFICATION_v1.md`
- `tools/ivs0r_audit.py`
- `docs/EXECUTION_AND_EVIDENCE_CONTRACT_v1.md`
- `AGENTS.md`

The existing audit already checks SQLite integrity, event sequence and legal transitions, receipt digests and references, stage requirements, criterion-level verification evidence, verifier/implementer ID inequality, commit identifiers, and persistence digest equality. It intentionally returns INDETERMINATE after structural success because it cannot authenticate a reviewer, rerun arbitrary tests, or fetch a remote object.

Do not duplicate or replace existing work:
- PR #78: receipt-chain CI verifier; structural/tamper-evident chain checks, not identity or scientific truth.
- PR #111: execution governance/evidence integration and regression fixtures; its exact current head and ancestry must be re-read before integration.
- PR #120: audit integrity guard tests; inspect its exact current head and test results before reuse.
- PR #127: conversation continuity gate; tests contract clauses, not actual runtime behavior.
- PR #60: research reliability integration candidate; includes source audit/retrieval evaluation and schema changes. Reconcile its schema/ancestry before proposing another migration.

These are open PRs, not merged main functionality. A PR description or an earlier successful CI run is not evidence that its current head is tested or merged. No PR is superseded by this document.

## 3. Evidence and claim model

Every material conclusion must be represented as one or more atomic claims. A claim record should contain:

- stable `claim_id`, normalized statement, claim type, scope, unit/population, time validity;
- epistemic status: OBSERVED, SOURCE_REPORTED, CALCULATED, INFERRED, HYPOTHESIS, UNVERIFIED, REFUTED, SUPERSEDED;
- source identifiers and immutable source snapshots/digests where lawful;
- supporting and contradicting evidence references;
- method, assumptions, transformation/code version, environment, and uncertainty;
- parent claims, derived claims, affected experiments, and supersession links;
- adjudication decision, reviewer role, review method, and timestamp.

Evidence must distinguish the source itself from an assertion about that source. A URL is not a captured source snapshot; a hash proves byte identity, not truth, authority, or completeness. Preserve the exact retrieval time, version, query, access constraints, and source owner where available.

Model provenance using W3C PROV concepts (Entity, Activity, Agent, derivation, attribution, and bundles). For executable artifacts, use SLSA/in-toto-compatible attestations where the build environment supports trustworthy generation and signing. Do not claim signed provenance if the signer or builder trust boundary is not established.

## 4. Seven assurance controls

### A1 — Provenance and source integrity
- Record canonical URL/identifier, publisher/author, publication/update date, retrieval timestamp, version/commit, content digest, and source type.
- Prefer primary specifications, official docs, original datasets, and peer-reviewed papers; use independent secondary sources to detect omissions and interpretation errors.
- Preserve source snapshots only where lawful. Otherwise retain metadata, quoted minimal evidence, digest, and retrieval instructions.
- Treat source authority, source integrity, and claim truth as separate dimensions.
- Record broken links, paywalls, inaccessible pages, language restrictions, and failed retrievals as explicit coverage gaps.

### A2 — Search coverage and evidence synthesis
- Predefine the research question, inclusion/exclusion criteria, date window, languages, databases, repositories, and search families before interpreting results.
- Log exact query strings, source/database, date/time, filters, result counts, pagination/cursors, deduplication rules, and unavailable sources.
- Search in at least two materially different channels for high-impact claims (for example, scholarly index + primary repository; official standard + independent implementation).
- Use citation chasing (backward and forward) for important sources.
- Report a search-flow ledger: identified, deduplicated, screened, included, excluded with reasons, inaccessible, and not searched.
- Do not claim search saturation from a fixed number of queries. Stop only under a declared stopping rule, such as repeated independent query families yielding no new eligible sources, and label residual blind spots.
- PRISMA 2020 is a reporting guide for systematic reviews, not a universal guarantee of completeness or a requirement for every routine question. Scale its reporting elements to the research risk.

### A3 — Competing hypotheses and falsification
- For each material claim, state at least one plausible competing explanation and the observation that would distinguish it.
- Define acceptance criteria, primary outcome, exclusion rules, analysis method, and stopping conditions before execution where feasible.
- Mark later changes as deviations with timestamp, rationale, and separate exploratory status; never rewrite the preregistered plan.
- Preregistration improves transparency but is not proof against p-hacking, HARKing, poor design, or bias. Preserve deviations and negative results.
- Use negative controls, ablations, counterfactuals, role reversal, boundary cases, and adversarial inputs where appropriate.

### A4 — Independence and blinding
- Independence is a property of information flow and method, not merely different usernames or model names.
- The verifier must obtain evidence directly from the target/source and independently rerun or inspect the relevant result.
- Record implementer, verifier, and adjudicator as separate roles. One person or agent may not certify its own implementation as independently verified.
- Check shared dependencies: same underlying dataset, copied analysis, shared prompt/template, same upstream source, same model family, or same test fixture can create correlated errors.
- For subjective scoring, conceal treatment/condition and author identity where practical; randomize order and preserve the blinding protocol.
- Blinding is not always possible or appropriate. If impossible, record why and add an independent method such as deterministic checks, second dataset, or external replication.
- A second agent is not independent merely because it is another model. Record model/version, tools, shared context, source overlap, and whether the reviewer saw the implementer's conclusion.

### A5 — Reproduction and benchmark validity
- Separate code/unit-test success, artifact reproduction, external-system read-back, and scientific replication. They are different evidence classes.
- Pin source commit, dependency versions, data digest, seeds, configuration, hardware/runtime, commands, outputs, and environment.
- Run multiple seeds when stochasticity matters; report per-run values, distribution, uncertainty interval, and failures, not only the mean.
- Use held-out and independently collected cases. Track benchmark exposure and possible training/test contamination.
- Test generalization with paraphrased, newly sampled, distribution-shifted, and alternate-benchmark cases where appropriate.
- A benchmark score is not equivalent to real-world task success. Record construct validity, coverage, ecological validity, and known blind spots.
- Do not invent a benchmark denominator or claim contamination-free status when training data are opaque.

### A6 — Uncertainty, calibration, and decision thresholds
- Use categorical epistemic states even when numeric confidence is unavailable.
- If probabilities are emitted, evaluate calibration on held-out, independently labelled data using proper scoring rules (for example Brier score or log loss), reliability diagrams, and sample counts.
- Report confidence intervals or credible intervals where justified; report the method and assumptions.
- Separate aleatoric variability, epistemic uncertainty, measurement error, source uncertainty, and coverage uncertainty.
- Do not turn a model's verbal confidence into a calibrated probability.
- Use abstention/INDETERMINATE when evidence is inadequate. Thresholds must reflect error costs and be fixed before outcome inspection where practical.
- Never combine heterogeneous quality dimensions into one opaque trust score. Present a vector of metrics and explicit decision rules.

### A7 — Correction propagation, recovery, and governance
- Maintain a directed dependency graph: source → evidence → claim → hypothesis → experiment → result → decision → downstream claim/artifact.
- When a source or claim is corrected, traverse downstream dependencies and mark affected items NEEDS_REVIEW; do not silently rewrite prior snapshots.
- Preserve old values, reason for change, actor, timestamp, evidence, and affected dependents.
- Recovery must be tested from an independently stored backup, not merely inferred from a successful backup-write response.
- Keep local safety controls for emergency isolation and recovery; multi-party approval must not create an unrecoverable deadlock.
- Apply least privilege, secret redaction, private-data boundaries, retention limits, and explicit authorization for destructive, paid, or sensitive-transfer actions.

## 5. Verdict rules and state transitions

A claim-level verdict is one of:
- `PASS_SCOPED`: all mandatory criteria passed for the declared scope.
- `FAIL`: at least one mandatory criterion is contradicted or failed.
- `INDETERMINATE`: required evidence or independence is missing.
- `NOT_APPLICABLE`: criterion is genuinely irrelevant with recorded rationale and reviewer.
- `SUPERSEDED`: a newer adjudication replaces this one; historical verdict remains immutable.

Task-level PASS requires all mandatory acceptance criteria to be PASS_SCOPED. NOT_APPLICABLE requires an explicit rationale. Any mandatory FAIL makes the task FAIL. Any mandatory INDETERMINATE prevents PASS. Optional criteria must be labelled optional before testing.

Do not collapse the existing execution states (PROPOSED through PERSISTED) into scientific verdicts. PERSISTED means persistence evidence is recorded; it does not mean the research claim is true.

## 6. Metrics and reporting contract

Every metric must include numerator, denominator/sample count, benchmark/data version, evaluation window, environment, and missingness:
- retrieval: Hit@k, Precision@k, Recall@k, MRR, nDCG@k;
- claim adjudication: precision, recall, false-accept rate, false-reject rate, abstention coverage;
- evidence: primary-source coverage, contradiction retrieval rate, source independence/overlap;
- execution: acceptance-criteria recall, externally verified action precision, unsupported-success rate;
- reproducibility: independent rerun rate, result deviation, seed variance, reproduction failures;
- calibration: Brier/log loss and calibration error with bin/sample disclosure;
- reliability: regression rate, recovery success, idempotency violations, persistence digest match;
- efficiency: latency percentiles, throughput, resource use, review cost.

Metrics are UNKNOWN if no defensible denominator or labelled reference set exists. A curated qrels set must be versioned and its label provenance recorded. Retrieval quality, answer correctness, calibration, and end-to-end task success remain separate.

## 7. Required adversarial test matrix

For each material system change, choose relevant cases from:
1. normal/expected input;
2. boundary and malformed input;
3. contradictory sources;
4. source removed or updated;
5. stale and superseded evidence;
6. reviewer sees no implementer summary;
7. reviewer shares upstream source/model/data (independence failure);
8. benchmark paraphrase/holdout/distribution shift;
9. repeated stochastic runs and seed variation;
10. missing/partial pagination or provider failure;
11. corrupted receipt/hash/event sequence;
12. failed write followed by successful retry;
13. external read-back mismatch;
14. backup restore on a clean environment;
15. downstream claim invalidation after upstream correction;
16. privacy/secret leakage and unauthorized action attempt.

Record expected result and actual result for every case. A skipped case is NOT_RUN, not PASS. Preserve failures and rerun only after documenting a changed remediation hypothesis.

## 8. Integration plan: smallest safe sequence

1. **No new competing database migration yet.** Reconcile open PRs #60, #78, #111, #120, and #127 by exact head SHA, ancestry, changed paths, and current CI before schema work.
2. Reuse the existing receipt-chain, execution trace, source audit, and continuity tests rather than creating duplicate evaluators.
3. Add a versioned claim/evidence adjudication contract and dependency edges only after inspecting current schema v5+ and all open schema PRs.
4. Implement source/search coverage receipts and typed independence metadata.
5. Add a separate deterministic verifier that fetches evidence itself where supported; do not let a caller-supplied `independent=true` boolean satisfy independence.
6. Add held-out benchmark fixtures and calibration evaluation only after obtaining an independently labelled dataset. Keep private conversation data local.
7. Add downstream invalidation and recovery tests.
8. Run full CI on the exact final branch head; fetch changed files and Actions result again. No merge until ancestry, migrations, tests, and independent review are reconciled.

## 9. Acceptance criteria for v2 implementation

- [ ] No v1 record or schema history is overwritten.
- [ ] Claim/evidence/source identifiers and provenance links are stable and queryable.
- [ ] Search logs preserve exact queries, dates, pagination, failures, and coverage gaps.
- [ ] Independence metadata captures shared dependencies and evidence acquisition method.
- [ ] Caller-supplied identity or boolean flags cannot alone establish independent verification.
- [ ] Claim-level verdicts are distinct from task execution states.
- [ ] A mandatory INDETERMINATE criterion blocks task PASS.
- [ ] Corrections mark downstream dependents for review without deleting history.
- [ ] Benchmarks expose leakage/holdout limitations and do not use invented labels.
- [ ] Calibration is reported only with a suitable labelled evaluation set.
- [ ] Adversarial and regression tests cover all implemented controls.
- [ ] Exact-head CI and external read-back are recorded.
- [ ] No secrets, private conversations, family, health, or financial data enter public artifacts.

## 10. Known limits and non-goals

- No process can prove universal truth from finite evidence. IVS-0R reports bounded support and explicit uncertainty.
- Independent reviewers can share correlated blind spots; independence must be assessed, not assumed.
- PRISMA, NIST AI RMF, W3C PROV, SLSA, preregistration, and calibration methods are complementary references, not certifications of IVS-0R.
- Hashes establish integrity relative to a known digest, not authenticity or correctness.
- A second model's agreement is not scientific replication.
- Search saturation is not mathematically guaranteed for open-ended knowledge spaces.
- This specification does not assert that v2 controls are implemented or that any new benchmark score has been measured.

## 11. Research references

1. NIST, *Artificial Intelligence Risk Management Framework (AI RMF 1.0)* (2023): https://doi.org/10.6028/NIST.AI.100-1
2. W3C, *PROV-DM: The PROV Data Model* (2013): https://www.w3.org/TR/prov-dm/
3. SLSA, *Provenance v1.2* (approved): https://slsa.dev/spec/v1.2/provenance
4. SLSA, *Build Requirements v1.2*: https://slsa.dev/spec/v1.2/build-requirements
5. PRISMA, *PRISMA 2020 Statement and Checklists*: https://www.prisma-statement.org/
6. van den Akker et al., *Preregistration in practice* (2024): https://doi.org/10.3758/s13428-023-02277-0
7. Dekoninck et al., *ConStat: Performance-Based Contamination Detection in Large Language Models*, NeurIPS 2024: https://proceedings.neurips.cc/paper_files/paper/2024/hash/a7f89793b9e6f8c6568dbbb6ff727b9b-Abstract-Conference.html
8. Silva Filho et al., *Classifier calibration: a survey* (2023): https://doi.org/10.1007/s10994-023-06336-7

## 12. Search record for this proposal

Search date: 2026-12-22.
Search channels: official NIST publication and AI RMF resource pages; W3C Recommendation; SLSA v1.2 specification; PRISMA official site and BMJ/EQUATOR reporting guidance; PubMed/Springer preregistration study; NeurIPS proceedings on benchmark contamination; Springer calibration survey.
Queries covered: AI RMF independent TEVV and uncertainty; provenance standards; SLSA provenance authenticity; systematic review search reporting; preregistration effects and limits; LLM benchmark contamination; classifier calibration and proper scoring rules.
Known coverage limits: this is a focused standards/methods search, not a full systematic review. No exhaustive ACM/IEEE/arXiv/GitHub implementation survey was completed. Access, indexing, and language coverage may be incomplete. Search saturation is therefore UNKNOWN.
