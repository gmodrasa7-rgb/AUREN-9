# AUREN Distributed Authorization: Corrected Model and Remediation v0.2
Date: 2026-12-03
Status: research-only; no runtime changes; TLC execution pending.

## Fresh repository audit
PR #36 was fetched directly. It remains OPEN, DRAFT, UNMERGED. Its current head is 195f56354b015c53c17fa593d79a3c97f2e02efd. GitHub compare reports branch status DIVERGED: 20 commits ahead, 2 behind main; main base commit 51e8eeab788b79ce5ec4f18391ca0b5fb50eda2f; merge base 30f062ab74d52fdd7c0807b7f9e4a63083fd79cd. The PR body does not yet mention the 2026-12-03 remediation artifact. Do not merge or retarget without reconciling the two main commits and stacked PR dependencies.

## Defects found in v0.1 model/report boundary
1. `dispatch_committed` is set during atomic authorization + outbox creation. It is not a remote send or provider commit. Rename semantics; do not reinterpret historical output.
2. Safe transitions and deliberately unsafe mutant transitions coexist in one successor relation; the invariant checker explores both. Thus reported counterexamples are mutant traces, not failures of the safe-only protocol. Keep mutants in separate runs/configurations.
3. The v0.1 model does not encode a provider-enforced revocation epoch. A local pre-send check cannot close the network race after the check but before provider acceptance.
4. The model does not implement worker lease generation/high-water fencing. It only labels a stale relay path as unsafe.
5. Idempotency retention is modeled, but the report must not infer a universal duplicate-prevention guarantee. After expiry, the provider may treat a retry as new.
6. The model does not adequately distinguish send attempt, provider acceptance, effect, durable receipt, and verification.
7. The report's use of "independent readback" is an assumption in the model, not evidence that an actual read path is independent.

## Literature-to-remediation
- RFC 9110 §9.2.2: do not automatically retry a non-idempotent request unless semantics are known idempotent or non-application is detectable. This mandates UNKNOWN_EFFECT and no blind retry.
- AWS Transactional Outbox: local DB update and outbox row share a transaction; relay may duplicate delivery; consumers must be idempotent and ordering must be preserved.
- AWS Builders' Library: bind request ID to the original parameters; reject same ID with changed parameters; late arrivals and finite retention must be explicit.
- RFC 9449 DPoP: sender-constrains tokens and helps detect replay; does not by itself provide complete business-intent/body integrity.
- NIST SP 800-193: anti-rollback is a platform-resilience precedent, not a database protocol specification. AUREN must independently design and test its monotonic anchor.
- TLA+ TLC: finite-state explicit model checking is suitable; Java 11+; run the exact pinned artifact against exact stored .tla/.cfg.

## Corrected protocol
A. Canonical Intent Envelope (CIE) binds principal, actor, executor, provider/audience, target, full parameters, policy version, auth epoch, expiry, operation ID, idempotency key, and success predicate. The human approval must display the exact semantic intent represented by the digest.
B. One local serializable transaction consumes the one-use grant and writes immutable CIE + outbox + audit sequence. This closes only the local dual-write gap.
C. Relay claims use monotonically increasing lease/fencing generations. A lease alone is not safety. The protected sink must atomically reject stale generations.
D. For remote revocation linearizability, provider must participate: it must atomically compare an authorization/revocation epoch at effect acceptance, or offer an equivalent conditional operation/cancellation contract. A local check cannot guarantee this. Without provider support, guarantee is explicitly best-effort; after ambiguous in-flight request, preserve UNKNOWN_EFFECT.
E. Provider idempotency is scoped and time-bounded. Same key + same payload must map to same logical operation; same key + changed payload must be rejected. Retention expiry disables automatic retry absent authoritative no-effect evidence.
F. DB restore compares a separately protected monotonic checkpoint before any dispatch. Checkpoint outage/mismatch means fail-closed. A hash chain only inside the rolled-back DB is insufficient.
G. Read-back provenance records shared backend, API gateway, cache, identity, tenant, operator, and region. Same-path evidence is provider-confirmation, not independent verification.
H. Separate provider acceptance, effect observation, durable receipt, and final verification.

## v0.2 artifacts
- Python model separates safe transitions from intentionally weakened capability profiles; deterministic checks cover provider fencing, stale relay fencing, non-cooperative provider revoke limitation, UNKNOWN_EFFECT, rollback, correlated evidence, idempotency dedupe and expiry.
- TLA+ model and config specify a bounded actor protocol for TLC. They are research drafts and have NOT been TLC-checked.
- No production code, schema, DB, provider, credentials, permissions, workflow, or automation changed.

## Test result and limits
Python checks are executed separately against the exact saved source file. Results are recorded by stdout in the accompanying run receipt. TLC remains NOT_RUN unless the exact JAR is obtained and checksum-verified. No production implementation proof is claimed. The TLA+ draft is a finite abstraction and must be reviewed for syntax, type correctness, state-space bounds, missing transitions, and property adequacy before treating TLC output as meaningful.

## Required next experiments
1. Run TLC on the exact .tla/.cfg with ProviderEnforcesRevoke=TRUE and FALSE; expect provider-side fencing to block post-revoke acceptance, and non-cooperative profile to expose the limitation.
2. Add explicit two-worker stale lease trace and enforce fencing at provider/resource boundary.
3. Model idempotency key retention and same-key/different-payload rejection in TLA+.
4. Model callback duplication, partial effect, cancellation race, checkpoint outage/compromise, and read-back failure-domain correlation.
5. Run fault-injection against a local synthetic provider harness, never real accounts, before any integration.
6. Reconcile PR #36 with main's two newer commits and stacked PR #22/#21/#20/#19 dependency graph.

## Decision
KEEP: exact-intent binding, one-use grant, transactional outbox, UNKNOWN_EFFECT, explicit provider contract, rollback checkpoint, evidence provenance.
MODIFY: v0.1 model semantics; split mutants; add provider-enforced revocation/fencing and multi-worker model.
HOLD: autonomous external effects, production DB/schema/runtime changes, automatic retry after ambiguous outcome or key expiry, merge of diverged PR.
NOT PROVEN: remote revocation without provider cooperation; exactly-once external effects; deployed crash consistency; checkpoint compromise resistance; true read-back independence; liveness; production safety.
