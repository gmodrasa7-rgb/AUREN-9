# AUREN Distributed Authorization Remediation v0.2.1
Date: 2026-12-03
Status: research-only; TLC NOT_RUN; no runtime changes.

## Fresh GitHub state
PR #36 fetched directly: OPEN, DRAFT, UNMERGED; head 195f56354b015c53c17fa593d79a3c97f2e02efd. Compare main...research/personal-chief-of-staff-v0.1: DIVERGED, 20 ahead / 2 behind; main head 51e8eeab788b79ce5ec4f18391ca0b5fb50eda2f; merge base 30f062ab74d52fdd7c0807b7f9e4a63083fd79cd. PR #36 body has not yet been updated for the 2026-12-03 remediation. No merge or retarget performed.

## Audit corrections to v0.1
- `dispatch_committed` is actually set at local grant-consumption/outbox commit, not remote send/provider commit.
- Safe transitions and deliberately unsafe mutants are combined in one successor graph; therefore the invariant counterexamples must be classified as mutant traces, not evidence that the safe-only path itself failed.
- A local pre-send check cannot guarantee remote revocation after a request crosses the network boundary.
- No explicit worker generation/high-water fence existed.
- Provider idempotency is time-bounded and same-key/different-payload must be rejected.
- Provider acceptance, effect, receipt persistence and verification must be distinct.
- Read-back independence is a stated assumption until failure-domain independence is evidenced.

## Corrected revocation semantics
AUREN's local revoke increments authEpoch. A remote provider can reject an old approved epoch only after it has learned and atomically enforces a providerMinEpoch at the side-effect acceptance boundary. The model now separates:
- approvedEpoch: epoch bound to the user's approval;
- authEpoch: current local authority epoch;
- providerMinEpoch: minimum epoch acknowledged/enforced by provider.

If revoke happens but provider epoch propagation has not completed, an old request may still be accepted. This is a real residual race, not a model defect. Strict remote revocation requires provider cooperation and a defined linearization/acknowledgment contract. Without it, revoke is local best-effort plus in-flight reconciliation; no strict remote guarantee.

## Literature crosswalk
1. RFC 9110 §9.2.2: no automatic retry of non-idempotent requests without known idempotency or proof original was not applied.
2. AWS Transactional Outbox: atomic local DB/outbox commit; duplicates still possible; consumer idempotency and ordering required.
3. AWS Builders' Library: same request ID must be bound to same parameters; reject parameter mismatch; finite retention and late requests matter.
4. RFC 9449 DPoP: sender-constrains tokens/replay but does not replace full business intent/body binding.
5. NIST SP 800-193: rollback resistance principle is an analogy for independently protected monotonic state, not a direct database protocol.
6. TLA+ TLC: finite explicit state model checking; Java 11+ documented; exact JAR and exact source/config must be pinned and hashed.

## v0.2.1 model corrections
- Python successor graph separates provider epoch propagation from local revocation.
- The stale worker can still reach the provider before epoch propagation; after providerMinEpoch advances, old approvedEpoch is rejected.
- Relay generation is monotonic and the protected sink checks it atomically.
- The correlated-readback mutant deliberately emits false VERIFIED_SUCCESS; the invariant checker must detect it. An earlier local test incorrectly asserted the mutant would not emit that state. That assertion failed; it was corrected to assert that the bad state is generated and rejected by the invariant. The failure is retained here, not erased.
- The test suite includes provider cooperation and non-cooperation boundaries, stale fencing, UNKNOWN_EFFECT, rollback, correlated evidence, same-key dedupe, and post-retention duplicate risk.

## Artifacts
- `research/AUREN_DISTRIBUTED_AUTHORIZATION_MODEL_v0.2.py`
- `research/AUREN_DISTRIBUTED_AUTHORIZATION_MODEL_v0.2.tla`
- `research/AUREN_DISTRIBUTED_AUTHORIZATION_MODEL_v0.2.cfg`
- This report.

## Verification status
The exact GitHub-stored Python source was reconstructed byte-for-byte in the local Python 3.13.5 runtime and its computed Git blob SHA-1 matched the fetched GitHub blob SHA `2c6ff0b3682d65ceb38dc610f89d3c931179eeaf`. The exact-byte check passed. The first local run failed at the correlated-readback mutant assertion; inspection showed the mutant intentionally generated a false success and the test asserted the opposite. The assertion was corrected to require generation of the unsafe state and detection by the invariant checker. The corrected exact-byte run passed 9/9 checks. Bounded exploration at depth 12: provider epoch support TRUE = 4,110 state-depth pairs / 12,770 transitions; support FALSE = 3,035 state-depth pairs / 9,192 transitions. Both runs intentionally include unsafe mutation transitions; detected mutant classes were duplicate_effect and false_verified_success. These are synthetic bounded-model results, not deployed-system proof.
TLA+/TLC has NOT been run. The TLA+ source/config are drafts pending syntax/type review and model checking. No CI run explicitly validates these artifacts.
No production code, schema, DB, provider, credentials, permissions, workflow, or automation changed.

## Required next
- Execute exact GitHub blob bytes, not reconstructed copy, once connector/runtime path supports transfer.
- Validate .tla syntax and TLC config using a pinned, checksum-verified release.
- Extend TLA+ with explicit idempotency expiry, duplicate callback, partial effects, cancellation, provider outage, checkpoint compromise and evidence correlation.
- Run local synthetic-provider crash injection.
- Reconcile main's two newer commits and stacked PR dependencies before considering any promotion.

## Decision
KEEP: exact intent binding, single-use authority, local transactional outbox, provider-side fencing/epoch, UNKNOWN_EFFECT, rollback anchor, evidence provenance.
MODIFY: model semantics and mutant isolation.
HOLD: production changes, autonomous external execution, automatic retry after ambiguity/retention expiry, merge of diverged PR.
NOT PROVEN: strict remote revoke without provider cooperation; exactly-once external effect; real crash consistency; checkpoint compromise resistance; independent read-back; liveness; production safety.
