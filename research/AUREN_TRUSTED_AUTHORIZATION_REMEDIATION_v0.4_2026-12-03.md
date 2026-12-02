# AUREN Trusted Authorization Proof — Research Remediation v0.4 / Finality-Bound Model v0.3

Date: 2026-12-03
Branch: `research/personal-chief-of-staff-v0.1`
Disposition: RESEARCH HOLD; no production promotion.

## 1. Fresh repository state before this report

- PR #36 was OPEN / DRAFT / UNMERGED.
- At the last branch comparison before this report: 44 commits ahead / 2 behind `main`; status DIVERGED.
- No merge, main-branch update, production code, runtime, DB, schema, provider, credentials, permissions, or automation configuration change was made.
- GitHub Actions for the latest commits was not yet available at report preparation time; do not claim CI pass until a completed run for the test-integration commit is fetched.

## 2. New primary and high-relevance sources

### Standards and established engineering references

- RFC 9110 §9.2.2: automatic retry of non-idempotent requests requires evidence that the original was not applied, or application-specific knowledge that the request is idempotent.
- AWS Builders' Library, "Making retries safe with idempotent APIs": bind a unique caller-provided request identifier to the original intent/parameters; same ID with different intent should produce a validation error; late-arriving requests mean retention horizon is part of the contract.
- AWS Prescriptive Guidance, Transactional Outbox: atomically persist business update and outbox row; downstream delivery can be at-least-once, so consumers must be idempotent. Outbox does not establish exactly-once external effects.
- RFC 9449 DPoP: sender-constrains tokens and helps detect replay; it does not establish that a previously authorized operation remains authorized at the later effect-commit boundary.
- Lamport, "Safety, Liveness, and Fairness": safety and liveness are separate properties; liveness claims require explicit fairness assumptions.

### Current IETF work (Internet-Drafts, NOT standards)

- `draft-das-finality-bound-revocation-00` (September 2026): final authorization state must be enforced at the consequence-bearing sink; queued work, crash recovery, network partitions, alternate paths and stale caches are within scope.
- `draft-watts-oauth-agent-revocation-closure-02`: defines closure/falsification cases, including queued operations committing after claimed closure and missing downstream sinks; missing evidence means UNKNOWN/PARTIAL, not CLOSED.
- `draft-watts-rats-attested-fence-receipt-00`: describes sink-local atomic fence application, monotonic sequence/journal evidence, power-cycle/restore considerations, and attested receipts. It is a proposal, not an adopted RFC.

## 3. New defects found in v0.3

1. Same-operation retry checked the worker fence before resolving the already-committed operation, so a legitimate replay could be rejected despite requiring no new effect.
2. The idempotency index bound only payload hash, not operation ID; same key + same payload could resolve to a different operation's receipt.
3. Operation identity did not bind all relevant fields (principal, actor, scope, resource, effect type).
4. There was no controller reconciliation path to recover a provider-committed operation after response loss.
5. The synthetic independent witness check did not itself establish real independence; the failure-domain assertion was only an input assumption.
6. The prior stale-worker test reused the same operation ID and idempotency key, so it was testing replay behavior, not a distinct stale worker attempting a new effect. This test design defect was corrected in v0.4.

## 4. v0.4 Python model changes

Added `research/AUREN_SINK_BOUND_AUTHORIZATION_MODEL_v0.4.py`.

- Distinguishes receipt replay from a new effect: committed operation lookup occurs before new-worker fence validation; replay returns the original receipt without creating another effect.
- Binds operation ID, payload hash, principal, actor, scope, resource, effect type and idempotency key.
- Uses resource/scope-specific fencing generations.
- Requires the sink's current scope epoch to match the request epoch when provider epoch enforcement is enabled.
- Separates provider-side outcome reconciliation (`COMMITTED_UNVERIFIED`) from independent witness verification (`VERIFIED_SUCCESS`).
- Preserves a durable operation tombstone and key binding across response-cache expiry.

### Explicit model assumption

The v0.4 implementation assumes the sink retains operation tombstones and key bindings indefinitely. This is intentionally conservative but has unbounded storage cost. A production design must choose and document a retention horizon tied to the maximum delayed/replayed request lifetime, resource lifetime, and legal/audit retention; after tombstone deletion, at-most-once guarantees no longer follow automatically. AWS Builders' Library explicitly treats retention as a service-specific design decision, not a universal infinite guarantee.

### Python test evidence

- A local reconstructed test harness exercised 15 scenarios and passed 15/15 after correcting the stale-worker test to use a distinct operation ID and idempotency key.
- The exact GitHub-stored Python source was not byte-for-byte executed locally; this distinction must be retained.
- Added `tests/test_research_sink_bound_authorization_v04.py` to import and execute the exact branch file under the repository's existing `python -m unittest discover -s tests -v` CI command. This is the decisive next validation. No workflow YAML was modified.
- Until the corresponding GitHub Actions run completes and its job steps are inspected, the repository-integrated execution status is PENDING.

## 5. New TLA+ model and configurations

Added:
- `research/AUREN_FINALITY_BOUND_AUTHORIZATION_MODEL_v0.3.tla`
- `research/AUREN_FINALITY_BOUND_AUTHORIZATION_MODEL_v0.3.cfg`
- `research/AUREN_FINALITY_BOUND_AUTHORIZATION_MODEL_v0.3_no_epoch.cfg`
- `research/AUREN_FINALITY_BOUND_AUTHORIZATION_MODEL_v0.3_no_tombstone.cfg`
- `research/AUREN_FINALITY_BOUND_AUTHORIZATION_MODEL_v0.3_no_independent_witness.cfg`

The model separates local revoke from provider fence propagation, send from sink commit, durable operation tombstone from response-cache expiry, provider reconciliation from independent witness, and DB rollback from detection/HOLD.

Safety properties declared:
- `AtMostOneEffect`
- `NoFalseVerified`
- `EffectWasCurrentAtSink`
- `NoEffectAfterSinkFence`
- `NoSendWithoutApproval`
- `NoFalseRollbackBlock`
- `ClosureRequiresProviderSupport`

The no-tombstone configuration is a deliberate mutant expected to violate `AtMostOneEffect` after expiry and retry. The no-epoch configuration demonstrates that remote closure is not asserted without provider support. The no-independent-witness configuration prevents the model's verified-success action from being enabled.

### TLA+ execution status

- SANY syntax/type validation: NOT_RUN.
- TLC model checking: NOT_RUN.
- Liveness: NOT_SPECIFIED; no liveness or eventual-closure claims.
- Java 21 is installed in the execution environment.
- Network DNS resolution failed when attempting to download the official `tla2tools.jar`; therefore no artifact was downloaded and no checksum was verified locally.
- The official TLA+ v1.8.0 release page currently displays SHA-1 `bd74ff092f5c7bc06b88921a661b98d85fbc8f92` for `tla2tools.jar`. GitHub issue #1399 documents a v1.8.0 asset hash change, so the JAR must be downloaded from the official release and checked against the checksum observed at download time; a previously copied checksum must not be trusted blindly.

## 6. Remaining limits / required next tests

1. Run CI for the commit that adds the unittest integration; inspect exact job steps and test result.
2. Obtain official TLC JAR, verify checksum, run SANY and TLC for all four configurations.
3. Preserve counterexamples from no-tombstone mutant and no-epoch profile; do not call mutant failure a successful proof.
4. Extend model to multi-sink closure graphs, per-sink receipt collection, delegation lineage, scope narrowing, provider partition, sink restart before/after commit, and concurrent revoke/commit linearization.
5. Test durable tombstone garbage collection boundaries and late-arriving retries. Retention must be explicit and bounded; no generic infinite-retention assumption in production.
6. Implement real sink integration only after provider documents and enforces an atomic contract for epoch, fence, operation identity, and effect commit.
7. Verify witness independence operationally (separate administrative and failure domains, authenticated records, freshness, anti-replay, and complete sink inventory). A string label naming a separate domain is not proof.

## 7. Decision

- Research model advancement: ACCEPT as a research artifact.
- Python exact-branch execution: PENDING CI.
- TLA+ syntax and TLC: NOT_RUN.
- Production integration: HOLD.
- Strict remote revocation / exactly-once external effects / global closure / verified success: NOT CLAIMED.
- PR #36 remains Draft and unmerged.


## 8. CI failure and correction (preserved)

The first workflow run for the new unittest integration failed:
- Run: `46999309262` (run number 359), conclusion FAILURE.
- Failure: `IndentationError` in `AUREN_SINK_BOUND_AUTHORIZATION_MODEL_v0.4.py` because `expire_idempotency_cache()` contained comments but no executable body.
- Root cause: the edit that removed the unused response-cache set also removed the function's only executable statement, leaving an invalid Python function body.
- Correction: added an explicit `pass` body while retaining the durable key/operation tombstone semantics.
- Corrective commit: `b43060e764a856880a03e581a96a085333b0df17`.
- This failure remains part of the audit history; it is not counted as a successful test.

The next PR workflow run for the corrected head must complete before the Python model can be marked CI-validated. At report update time, a successful post-fix run had not yet been observed.


## 9. Corrected CI result

The post-fix PR workflow completed successfully:
- Run: `46999424833` (run number 361).
- Checked source head: `b43060e764a856880a03e581a96a085333b0df17` (the corrected v0.4 model commit).
- Job: `test` — SUCCESS.
- `Run unit tests` — SUCCESS; this includes `test_committed_research_model_scenarios`, which imports the committed research model file and asserts that its internal runner prints `tests=15/15 PASS`.
- `Compile Python tools` — SUCCESS.
- The later branch-head change `a82019b81c3b468f3d202bbc659e6702833ff03a` only appends this verification record; it does not modify the tested model or test harness.

Therefore the exact branch-stored v0.4 Python model has now been executed by the repository CI test harness and its 15 internal scenarios passed. The earlier CI failure (run 46999309262) remains recorded as a real defect and is superseded only by this successful corrected run.


## 10. Final repository state at this report revision

- PR #36: OPEN / DRAFT / UNMERGED.
- Branch head: `8aaab44ea11b08ceb0f64a3bd3cf06a69e6b7afb`.
- `main`: `51e8eeab788b79ce5ec4f18391ca0b5fb50eda2f`.
- Compare: DIVERGED, 49 commits ahead / 2 behind.
- Corrected v0.4 CI run 361: SUCCESS; exact research source test and repository Python compilation passed.
- TLA+ v0.3 source and four configurations are committed, but SANY/TLC remain NOT_RUN.
- No production or main-branch changes.
