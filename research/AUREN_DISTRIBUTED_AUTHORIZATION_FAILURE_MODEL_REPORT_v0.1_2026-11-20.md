# AUREN Distributed Authorization Failure Model v0.1
Date: 2026-11-20
Status: research-only; NOT_CANONICAL; no implementation authorization.

## 1. Purpose and boundary

This bounded model attacks abstractions left open by
\`AUREN_AUTHORIZATION_REFERENCE_MODEL_v0.1.py\`. It adds provider idempotency
retention, at-least-once outbox relay, durable receipt gaps, revocation ordering,
local snapshot rollback, independent checkpoints, and read-back independence.

It is synthetic. It does not model real cryptography, provider APIs, SQL
isolation, network timing, key custody, or a deployed AUREN runtime. It is not
a TLA+ model and is not a production-safety proof.

## 2. Prior-art basis

- Herlihy and Wing, *Linearizability: A Correctness Condition for Concurrent
  Objects* (1990), define the requirement that concurrent histories be
  equivalent to legal sequential histories while preserving real-time order.
  https://www.cs.columbia.edu/~wing/publications/HerlihyWing90.pdf
- AWS Prescriptive Guidance, *Transactional outbox pattern*, explains atomic
  persistence of a DB change and its event, while warning that relay delivery
  can duplicate and consumers need idempotency.
  https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html
- AWS Builders' Library, *Making retries safe with idempotent APIs*, discusses
  late-arriving retries and why idempotency-key retention is finite and
  service-specific.
  https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/
- Apache Kafka design documentation distinguishes at-most-once, at-least-once,
  and exactly-once semantics and cautions that guarantees must be read within
  their system boundary.
  https://kafka.apache.org/40/design/design/

## 3. Model structure

The Python file explores bounded action interleavings to depth 12. The state
tracks:

- one-time grant consumption and outbox persistence;
- revocation and whether dispatch was committed before revocation;
- operation identity and the next operation identity;
- provider effects, in-flight request, provider idempotency-key memory and
  retention;
- durable receipt persistence;
- local DB epoch and independent external checkpoint;
- rollback blocking;
- read-back value and whether the read-back source is independent.

The safe candidate transition combines authorization consumption, outbox
creation, and dispatch commitment at one abstract linearization/transaction
boundary. The unsafe split-check path is retained as a deliberate mutant.

## 4. Bounded exploration

The stored script is intended to report:
- state-depth pairs (not a count of unique abstract states);
- transitions examined;
- shortest counterexample traces for violated invariants;
- explicit traces for rollback replay, checkpoint detection, and an effect
  whose receipt was not durably persisted.

The bounded search is not exhaustive over unbounded time, arbitrary provider
behavior, all database isolation levels, or all message schedules.

## 5. Counterexamples and interpretation

### C01 — revoke/check/dispatch race

Trace:
\`unsafe_precheck -> revoke -> unsafe_dispatch_after_revoke\`

Interpretation: a check performed before revocation does not authorize a later
dispatch. A linearizable consume/dispatch operation or an equivalent fencing
protocol is required. If dispatch linearizes before revoke, the already
committed/in-flight request may still take effect; revocation must then prevent
new dispatches and trigger explicit cancellation/reconciliation semantics.
It cannot truthfully promise cancellation of an external request already sent.

### C02 — provider effect before durable receipt

Trace:
\`atomic_authorize_outbox_dispatch_commit -> relay_send -> provider_apply\`

Interpretation: the provider may have applied the effect while AUREN has no
durable receipt. This is an UNKNOWN_EFFECT interval. A crash or lost response
must not be interpreted as failure or permission to mint a new operation ID.

### C03 — idempotency retention expiry

Representative trace:
\`atomic_authorize_outbox_dispatch_commit -> relay_send -> provider_apply
-> relay_send -> expire_provider_idempotency_key -> provider_apply\`

Interpretation: after the provider forgets the idempotency key, a late retry
may create a second effect. AUREN cannot assume that reusing a key is
indefinitely safe. It must know provider retention semantics and stop
automatic retries before that boundary, or require independently verified
reconciliation / human intervention.

### C04 — DB snapshot rollback

Representative trace:
\`atomic_authorize_outbox_dispatch_commit -> relay_send -> provider_apply
-> relay_send -> restore_old_db_snapshot -> provider_apply\`

Interpretation: restoring a locally consistent old DB snapshot can erase
consumption/outbox/receipt records while the provider effect remains. A newly
minted operation identity can then cause a duplicate effect. A hash chain
stored only inside the rolled-back DB is not an independent rollback anchor.

### C05 — independent checkpoint

Trace:
\`atomic_authorize_outbox_dispatch_commit -> write_independent_checkpoint
-> restore_old_db_snapshot -> detect_checkpoint_mismatch\`

Interpretation: a checkpoint held outside the restored failure domain can
detect the stale local epoch and block dispatch. Detection is not recovery:
the system must preserve evidence, reconcile provider state, and require
controlled recovery before resuming.

### C06 — correlated read-back

Trace:
\`atomic_authorize_outbox_dispatch_commit -> relay_send -> provider_apply
-> correlated_readback_mutant\`

Interpretation: a second query is not independent merely because it is called
“read-back”. If it shares the same provider, account, cache, credentials,
control plane, or failure domain as the original receipt, it may repeat the
same false claim. Independence must be defined per provider and threat model.

## 6. Safety and liveness

Safety properties:
- no dispatch linearized after revocation;
- no duplicate external effect for one approved operation;
- no VERIFIED_SUCCESS without a correct independent read-back;
- stale DB epoch blocks further dispatch when it conflicts with an independent
  checkpoint.

Liveness is not established by this bounded model. A valid operation can
remain blocked forever if the provider, relay, checkpoint service, or
reconciliation source remains unavailable. Any liveness claim must state
fairness assumptions, provider availability assumptions, retry bounds, and
human escalation paths. Safety must not be weakened to force progress.

## 7. Required next tests

1. Exact stored-file execution and checksum/reproducibility verification.
2. TLA+ re-expression with separate processes for grant authority, outbox
   relay, provider, checkpoint custodian, and verifier.
3. Crash injection at every persistence boundary.
4. Provider-specific idempotency-key scope and retention tests.
5. Revocation fencing/linearizability test with two concurrent workers.
6. Snapshot rollback plus external checkpoint outage/compromise.
7. Read-back independence matrix: separate credentials, data plane, cache,
   control plane, account, and operator custody.
8. Safety/liveness split under explicit weak-fairness and provider-recovery
   assumptions.

## 8. Decision

- KEEP: single-use authorization, exact intent binding, UNKNOWN_EFFECT,
  provider idempotency, independent checkpoint, independent read-back.
- MODIFY: replace the abstract atomic dispatch assumption with a documented
  transactional outbox / fencing protocol; explicitly model late retries and
  retention expiry.
- HOLD: all production code, DB/schema changes, provider integration,
  automation activation, and autonomous external dispatch.
- NOT_PROVEN: distributed linearizability, crash consistency, cryptographic
  authenticity, real provider behavior, and liveness.

No production code, database, schema, provider, permission, or automation was
changed. No external action was executed. PR #36 remains draft and unmerged.
