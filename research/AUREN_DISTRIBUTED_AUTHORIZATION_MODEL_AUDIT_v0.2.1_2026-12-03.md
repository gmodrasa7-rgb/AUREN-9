# AUREN Distributed Authorization Model v0.2.1 — Independent Static Audit

Date: 2026-12-03
Scope: exact branch artifacts fetched from `research/personal-chief-of-staff-v0.1`.
Disposition: RESEARCH HOLD. No production or runtime changes.

## 1. Fresh repository state

- PR #36: OPEN / DRAFT / UNMERGED.
- Fetched PR head at audit start: `331328bdb508dcdf6e121fe34a98ceb56e2b7d0d`.
- Main head: `51e8eeab788b79ce5ec4f18391ca0b5fb50eda2f`.
- Merge base: `30f062ab74d52fdd7c0807b7f9e4a63083fd79cd`.
- Compare: DIVERGED, 32 commits ahead / 2 behind.
- Existing v0.2.1 remediation report incorrectly says head `195f56354b015c53c17fa593d79a3c97f2e02efd` and 20 ahead / 2 behind. Treat those two fields as stale.
- GitHub Actions PR run `46994497626`: SUCCESS. Steps: unit tests and Python tools compile. It did not run TLC and the visible job does not establish that the distributed model script itself was executed.

No merge, retarget, force-push, or main-branch change was performed.

## 2. Critical static findings in the current TLA+ draft

### TLA-01 — provider epoch is checked too early

`Send` checks `approvedEpoch >= providerMinEpoch`, but `ProviderApply` later increments `effects` without checking the current provider epoch or fence. The model permits this sequence:

1. old request passes `Send`;
2. provider receives a newer revocation epoch;
3. old request executes through `ProviderApply`.

This contradicts the intended sink-side atomic enforcement guarantee. The final epoch/fence check must be part of the same atomic transition as the protected effect commit, or the model must explicitly define a linearizable provider admission/commit point that prevents the race.

### TLA-02 — sender send and provider commit are not sufficiently separated

`acceptedFence` is updated by `Send`, while the actual protected effect is `ProviderApply`. This models a sender-side token update, not a receiver-side fencing decision. The provider must own and atomically advance/check its own high-water fence at the effect boundary.

### TLA-03 — idempotency expiry is not behaviorally modeled

`keyAlive` changes from TRUE to FALSE, but neither `Send` nor `ProviderApply` consults it. There is no retry transition, no provider dedupe record, no same-key/different-payload rejection, and no duplicate-effect counterexample. The current TLA+ model therefore cannot validate the Python model's idempotency-retention claims.

### TLA-04 — read-back and evidence provenance are absent

There are no read-back, independent failure-domain, receipt correlation, or verified-success variables/actions. The TLA+ draft cannot check false VERIFIED_SUCCESS.

### TLA-05 — effect bound hides duplicate effects

`effects \\in 0..1` prevents the model from representing two effects. It cannot expose a duplicate-effect state. A duplicate-effect safety property must be modeled with a sufficient bound (at least 0..2) and a defined operation identity/retention policy.

### TLA-06 — invariant name overstates its coverage

`NoSendWithoutAuthority` only checks that a send has a consumed grant and outbox. It does not check whether the approval epoch is still valid at the provider's effect boundary. Rename or strengthen it after defining the actual linearization point.

### TLA-07 — liveness is not specified

There are no fairness assumptions or liveness properties. The model must not make availability, eventual completion, or eventual revocation-propagation claims.

## 3. Critical static findings in the Python model

### PY-01 — provider send and effect acceptance are conflated

`provider_accepts_fenced_send` sets `sent`, `accepted`, advances the provider fence, and increments `effects` in one transition. This omits the in-flight window between network send and provider-side commit. It cannot test a revoke arriving after send but before effect commit.

### PY-02 — relay fencing is a single scalar, not per-worker state

The model has one `relay_token`; it does not preserve the generation held by each stale worker. A stale worker cannot independently submit its old token after another worker claims a newer generation. The existing stale-fence unit case is a useful local condition but not a multi-worker race model.

### PY-03 — idempotency identity is incomplete

`provider_seen` stores only an operation ID. It does not bind the idempotency key to a canonical payload digest, destination, or effect type. It cannot reject reuse of the same key with different parameters.

### PY-04 — checkpoint compromise is outside the state space

The checkpoint is independent by assumption, but the model does not represent checkpoint rollback, compromise, stale reads, or correlated administrative control. Its detection result is conditional on an uncompromised monotonic checkpoint.

## 4. Required corrected model contract

A corrected v0.3 model must represent, as separate state transitions:

1. local authorization approval and transactional outbox commit;
2. local revoke request and monotonically increasing local epoch;
3. provider epoch propagation and authenticated acknowledgment;
4. worker-specific lease/fencing generations;
5. network send carrying immutable operation ID, payload digest, approval epoch, and worker generation;
6. provider receive/admission;
7. provider-side atomic check of current minimum epoch, current fence, exact payload binding, and idempotency record;
8. protected effect commit;
9. response loss, duplicate/delayed response, and durable receipt persistence;
10. provider-authoritative read-back with explicit fault-domain identity;
11. UNKNOWN / DISPUTED / VERIFIED outcome states;
12. idempotency expiry and retry prohibition unless non-commit is independently proven;
13. checkpoint rollback/compromise and recovery HOLD.

The decisive safety property is not "no request was sent after local revoke." It is: **no effect is committed at the protected sink using an authority epoch or worker fence that the sink had already superseded at its linearization point.**

## 5. New config

`AUREN_DISTRIBUTED_AUTHORIZATION_MODEL_v0.2_no_provider_epoch.cfg` is added to exercise the current TLA+ draft with `ProviderSupportsEpoch = FALSE`. It is a configuration aid only; it does not repair the semantic omissions above.

## 6. Verification status

- Python v0.2.1 prior report: exact Git blob SHA match and 9/9 targeted checks reported; bounded synthetic exploration reported.
- This audit did not rerun those Python checks.
- TLA+ syntax/type validation: NOT_RUN.
- TLC model checking: NOT_RUN.
- TLA+ release JAR: official v1.8.0 release page identifies Java 11+ and publishes SHA-1 `bd74ff092f5c7bc06b88921a661b98d85fbc8f92` for `tla2tools.jar`; artifact download/execution was not completed in this environment.
- Production/provider integration: NOT_RUN.
- Real crash-injection and independent read-back: NOT_RUN.

## 7. Decision

- KEEP: current research-only status; no production promotion.
- FIX NEXT: provider-side epoch/fence check at actual effect commit; per-worker generations; idempotency key + payload digest semantics; explicit retry/unknown outcome; independent read-back.
- HOLD: any claim of strict remote revocation, exactly-once effects, verified success, crash consistency, or liveness.
- DO NOT MERGE PR #36 until branch genealogy, model semantics, and verification are independently reviewed.


## 8. v0.3 synthetic sink-bound model added after this audit

Added `research/AUREN_SINK_BOUND_AUTHORIZATION_MODEL_v0.3.py`.

The model separates the request from the provider's protected commit. The provider's `commit()` method is explicitly the synthetic linearization point and performs epoch, worker-fence, and idempotency checks before recording the effect. The model includes worker-specific fencing tokens, same-key/different-payload rejection, timeout-to-UNKNOWN handling, retry blocking after idempotency expiry without independent non-commit proof, and independent-witness domain checks.

Local authoring-copy execution: 10/10 targeted scenarios passed:
- stale epoch rejected after provider propagation;
- pre-propagation request can still commit (residual propagation window);
- provider without epoch cooperation cannot guarantee remote revoke;
- stale worker rejected after newer worker commits;
- same-key/same-payload deduplicated;
- same-key/different-payload rejected;
- lost response remains UNKNOWN_EFFECT;
- expired-key retry blocked absent independent non-commit proof;
- independent read-back verifies one exact effect;
- correlated read-back rejected.

Important provenance limit: the local authoring copy was executed, but exact-byte execution of the GitHub-stored v0.3 file was NOT established. The passing PR workflow run `46998560821` executed repository unit tests and Python tools compilation; its visible steps did not explicitly run this research model. Treat v0.3 as a tested local prototype, not a CI-validated or production-verified artifact.

The model is intentionally a synthetic provider abstraction. Its guarantee depends on the provider truly implementing epoch + fence + idempotency checks atomically with the protected effect. The model does not establish that any real external provider offers this contract.
