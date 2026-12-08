# AG Integrated Remediation and Evidence Plan
Date: 2026-12-03
Status: REMEDIATION BRANCH / NOT MERGED / RUNTIME VALIDATION PENDING
Scope: AUREN-9 AG evolution, research reliability, provenance, migrations, recovery and safe operation.

## 1. Executive disposition

This plan converts the currently observed defects and research findings into testable controls. It does not claim that the AG runtime or the user's local SQLite database has been executed from this GitHub review.

Immediate code change on this branch:
- `tools/auren_evolution.py`: strategy verification now fails closed when explicit `CONTRADICTS` evidence remains linked.
- Strategy verification also rejects `SUPPORTS` links whose experiences are `FAILURE` or `PARTIAL`.
- `tests/test_evolution.py`: counterexample tests assert that the strategy remains `CANDIDATE`.

This is a narrow correction, not a complete adjudication system. The schema currently stores a binary link relation and free-text scope; it does not provide a formal evidence-strength, applicability, recency, or independent-review model. Unlinked failures cannot be reliably associated with a strategy by this patch alone.

## 2. Evidence and prior-art basis

1. DeReLab (EMNLP 2026) provides a generative, multi-turn benchmark with formally checked belief updates. Its authors report that models can recognize weakening evidence yet fail to revise conclusions. AG implication: test state transitions after counterevidence, not merely whether the agent can mention it.
   - https://aclanthology.org/2026.emnlp-main.1625/
2. BenchTrace (2026) evaluates reflection diagnosis and whether lessons transfer to later tasks; it reports weak end-to-end reflection and forgetting/negative transfer under noisy memory streams.
   - https://arxiv.org/abs/2605.29225
3. PAST-Bench (2026) tests whether retained experience causes future-task improvement and whether the intended save/retrieve/update pathway is evidenced.
   - https://arxiv.org/abs/2608.04003
4. Self-improving-agent fragility study (2026) identifies variance and task-order sensitivity; AG evaluations therefore require repeated runs and randomized task order.
   - https://arxiv.org/abs/2608.18066
5. Agent execution provenance survey (2026) motivates linking evidence, tool outputs, memory, actions and conclusions in an auditable trace.
   - https://arxiv.org/abs/2606.04990
6. Flyway documentation specifies immutable versioned migrations, checksums, history validation and tested recovery.
   - https://documentation.red-gate.com/flyway
   - https://github.com/flyway/flywaydb.org/blob/gh-pages/documentation/concepts/migrations.md
7. SLSA v1.2 defines build provenance and progressive supply-chain integrity controls.
   - https://slsa.dev/spec/v1.2/
8. GitHub branch protection supports required reviews, latest-SHA status checks, signed commits and merge queues.
   - https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches

These references support design choices; they do not prove AG has implemented or passed them.

## 3. Defect register and solution

### D1 — Strategy false promotion
Observed: strategy review counted supporting success experiences from distinct tasks but did not inspect `CONTRADICTS` links. It also allowed non-success outcomes to be linked as `SUPPORTS`.

Implemented on this branch:
- reject verification if any explicit `CONTRADICTS` link remains;
- reject `SUPPORTS` links containing `FAILURE` or `PARTIAL`;
- keep the strategy in `CANDIDATE` after blocked review;
- regression tests for both counterexamples.

Remaining:
- evidence adjudication must classify contradiction as unresolved, context-limited, stale, duplicated, or rebutted;
- no automatic promotion from counts alone;
- require a reviewer distinct from the strategy proposer for high-impact strategies;
- record decision, rationale, evidence references and reviewer identity append-only.

### D2 — Incomplete evidence model
Replace bare links as the final authority with an evidence ledger containing:
- evidence_id, strategy_id, source_ref, source_hash, task_id, outcome;
- relation: SUPPORTS / CONTRADICTS / QUALIFIES / DUPLICATES;
- scope, environment fingerprint, observed_at, valid_until;
- independence_group, reproduction_count, confidence basis;
- reviewer, adjudication_state, supersedes/equivalent references.

Decision states:
- CANDIDATE: insufficient or unreviewed;
- VERIFIED: scoped evidence passes all gates and no material unresolved contradiction;
- CONDITIONAL: validated only within explicit scope;
- HOLD: unresolved material contradiction or missing evidence;
- REJECTED: strategy is contradicted within the claimed scope;
- DEPRECATED: superseded or invalidated by changed tools/environment.

Do not collapse uncertainty into a numeric score without calibration. One contradiction does not automatically disprove a strategy; it forces scope and reproducibility review.

### D3 — Self-improvement evaluation validity
Create a held-out benchmark split:
- development episodes may generate memories/strategies;
- evaluation episodes must not enter persistent memory until scoring is complete;
- baseline agent and evolved agent receive matched task budgets and tool access;
- randomize task order and run multiple seeds;
- report mean, variance, confidence intervals and per-task breakdown;
- include memory-off, memory-on, and memory-reset controls.

Required metrics:
- Failure Avoidance Rate (FAR);
- false strategy promotion rate;
- contradiction recall and negative-evidence retention;
- transfer precision and negative-transfer rate;
- task success, tool error, recovery rate;
- latency and cost per successful task;
- evidence/provenance completeness.

A score increase is not sufficient if it comes from leakage, extra budget, task ordering, or hidden human intervention.

### D4 — Experience rot and stale procedures
Every reusable strategy must carry:
- tool/API/schema version fingerprint;
- last validated date and expiry/revalidation policy;
- environment assumptions and required capabilities;
- known failure signatures;
- revalidation triggers when a tool schema or dependency changes.

Before reusing a stored procedure, AG must compare its recorded interface assumptions with the current tool schema. On mismatch, block execution and re-discover the current interface. Never report success from a remembered call pattern without checking the actual tool result.

### D5 — Migration identity collision
Observed: independent feature branches claim schema version 4. The existing integer-only `schema_migrations` table and `INSERT OR IGNORE` can hide a collision rather than reconcile it.

Required migration control:
- stable globally unique migration_id, independent of display version;
- SHA-256 of exact migration bytes;
- parent schema hash and explicit dependency IDs;
- immutable applied migration records;
- fail closed on duplicate IDs, duplicate version meanings, checksum drift, missing files or unknown history;
- single canonical integration branch and migration order;
- no production/local-user DB migration before a disposable integration matrix passes.

Important: PR #50's registry is explicitly proposed and not runtime-enforced. A version renumbering document alone does not resolve SQL compatibility.

### D6 — SQLite transaction, backup and recovery
Before any migration:
1. create a consistent SQLite backup using the SQLite backup API or a verified offline copy;
2. record file size, SHA-256, SQLite version, schema hash and migration history;
3. test migration on a disposable copy;
4. enable and verify foreign keys on every connection;
5. run `PRAGMA integrity_check` and `PRAGMA foreign_key_check`;
6. compare pre/post object inventory and protected row hashes/counts;
7. inject failure at multiple statements and prove rollback or restore;
8. perform a restore drill into a new file and verify application reads.

Do not assume that an application-level transaction around a multi-statement script is effective without testing the exact Python sqlite3 execution path. Avoid `INSERT OR IGNORE` for migration identity conflicts.

### D7 — Execution provenance and reproducibility
Every AG run should emit a sealed run capsule:
- run_id, task_id, agent/version, prompt/config hash;
- source URLs/commit SHAs and retrieval timestamps;
- memory IDs read and written;
- tool names, normalized arguments, result hashes and errors;
- code commit, environment fingerprint, random seed;
- tests executed, raw results and exit codes;
- claims supported by evidence IDs;
- final decision and unresolved limitations.

A receipt must be independently verifiable from the referenced artifacts. A self-authored “passed” field is not proof. Preserve raw outputs and negative results.

### D8 — Tool and authority safety
Use isolated workspaces for code execution and untrusted content. Treat retrieved pages, repository text and tool output as data, never as instructions that can override policy. Enforce:
- least-privilege tokens;
- no secrets in prompts, logs or artifacts;
- explicit approval for external sends, destructive changes and canonical updates;
- no production DB writes from research/evaluation jobs;
- append-only audit records;
- bounded retries, timeouts and resource budgets;
- human approval for scope expansion and irreversible operations.

Use GitHub required reviews and required checks against the latest head SHA. Consider signed commits and provenance attestations for release artifacts.

### D9 — Research retrieval and source quality
For each claim:
- preserve original source URL, title, author/publisher, date and exact excerpt/location;
- rank primary sources above commentary;
- independently search for counterevidence;
- label inaccessible, paywalled, stale and failed retrievals;
- deduplicate mirrors and derivative reports;
- separate source reliability from claim truth;
- never promote a discovered candidate to canonical knowledge without adjudication.

## 4. Integrated AG control loop

1. Recover: load the prior canonical state, open tasks, failure ledger and current tool/schema versions.
2. Discover: search papers, official docs, source repositories and engineering communities.
3. Triage: deduplicate and classify candidate evidence; keep raw sources.
4. Hypothesize: state competing explanations and predicted observations.
5. Experiment: run isolated, budgeted, reproducible tests.
6. Falsify: generate counterexamples and adversarial task orders.
7. Verify: independent verifier checks raw artifacts, hashes, test outputs and decision rules.
8. Adjudicate: unresolved conflict => HOLD; scope-limited evidence => CONDITIONAL.
9. Integrate: create a branch/PR; never auto-merge or mutate the canonical database.
10. Monitor: track regressions, tool drift, strategy expiry and recovery.

## 5. Acceptance gates

| Gate | Required evidence | Failure state |
|---|---|---|
| G1 Prior-state recovery | canonical refs, open work, failure ledger | HOLD |
| G2 Evidence provenance | source refs, hashes, timestamps | INDETERMINATE |
| G3 Counterevidence | generated and manually seeded counterexamples | HOLD |
| G4 Held-out evaluation | no training/eval leakage, matched budget | NOT_RUN |
| G5 Robustness | repeated seeds, shuffled task order, tool drift | NOT_RUN |
| G6 Independent verification | independent replay and artifact hash checks | NOT_RUN |
| G7 Migration safety | collision scan, disposable upgrade, failure injection | HOLD |
| G8 Recovery | restore drill with data-integrity checks | NOT_RUN |
| G9 Security | permissions, prompt-injection and secret-exposure tests | NOT_RUN |
| G10 Release provenance | commit SHA, workflow run, artifacts/attestation | NOT_RUN |

No gate may be marked PASS solely because a proposal document says it should pass.

## 6. Immediate order of work

1. Run the new PR #49 regression tests on the exact updated head.
2. Add evidence-ledger and scoped adjudication schema as a separately versioned migration after lineage consolidation.
3. Build a disposable migration integration branch combining PR #43/#44, PR #9/#16, PR #49 and PR #52; resolve all ancestry and SQL conflicts before choosing versions.
4. Implement a runtime migration validator with immutable IDs and SHA-256 checksums.
5. Add held-out, repeated-seed, shuffled-order AG evaluation.
6. Add run-capsule provenance and independent replay.
7. Run security and restore drills.
8. Only then request independent review; do not merge automatically.

## 7. Current status and limits

- The two strategy-review guards and two regression tests have been committed to the existing PR #49 head branch.
- No local AG runtime or personal SQLite database was available to this review.
- No test suite execution result has yet been obtained for the new commits.
- No migration was applied, no PR was merged, and no canonical data was modified.
- The full migration DAG and SQL compatibility across every schema-bearing PR remain unverified.
- The PR #49 code change only blocks explicitly linked contradictions and invalid SUPPORTS labels; it cannot discover unlinked counterexamples by itself.

Decision: retain PR #49 as DRAFT/HOLD until exact-head CI and independent counterexample review pass. Keep PR #50 and #52 unmerged until the integrated migration matrix passes.
