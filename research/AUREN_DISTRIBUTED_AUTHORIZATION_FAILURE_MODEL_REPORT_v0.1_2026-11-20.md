# AUREN Distributed Authorization Failure Model v0.1
Date: 2026-11-20
Status: research-only; NOT_CANONICAL; no implementation authorization.

## 1. Purpose and boundary

This bounded model attacks abstractions left open by
\`AUREN_AUTHORIZATION_REFERENCE_MODEL_v0.1.py\`. It adds provider idempotency
retention, at-least-once outbox relay, durable receipt gaps, revocation ordering
at the relay boundary, local snapshot rollback, independent checkpoints, and
read-back independence.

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

- one-time grant consumption and durable outbox persistence;
- revocation and whether authorization/dispatch commitment preceded it;
- relay request send ordering relative to revocation (fencing);
- operation identity and the next operation identity;
- provider effects, in-flight request, provider idempotency-key memory and
  retention;
- durable receipt persistence;
- local DB epoch and independent external checkpoint;
- rollback blocking;
- read-back value and whether the read-back source is independent.

The safe candidate transition combines grant consumption and outbox persistence.
The relay separately revalidates revocation/fencing immediately before sending.
The model includes unsafe split-check and stale-relay mutants.

## 4. Bounded exploration

The stored script reports:
- state-depth pairs (not a count of unique abstract states);
- transitions examined;
- shortest counterexample traces for violated invariants;
- explicit traces for revocation, rollback replay, checkpoint detection, and
  an effect whose receipt was not durably persisted.

The bounded search is not exhaustive over unbounded time, arbitrary provider
behavior, all database isolation levels, or all message schedules.

## 5. Counterexamples and interpretation

### C01 — check/revoke/dispatch race

Trace:
\`unsafe_precheck -> revoke -> unsafe_dispatch_after_revoke\`

Interpretation: a check performed before revocation does not authorize a later
dispatch. A linearizable consume/dispatch operation or an equivalent fencing
protocol is required.

### C02 — revoke after outbox commit but before relay send

Safe trace:
\`atomic_authorize_and_persist_outbox -> revoke\`

The safe relay refuses to send the pending outbox item after observing the
revocation. Unsafe mutant:
\`atomic_authorize_and_persist_outbox -> revoke
-> unsafe_stale_relay_send_after_revoke\`

Interpretation: outbox durability alone is insufficient. A worker must verify
the current revocation epoch/fencing token at the send boundary. A stale
worker's cached precheck is not authorization.

### C03 — revoke after provider request was sent

Trace:
\`atomic_authorize_and_persist_outbox -> fenced_relay_send -> revoke\`

The request was sent before revocation. The provider may still apply it. The
system must not claim revocation retroactively cancels an external request.
It must preserve the in-flight state, attempt provider cancellation only when
supported, and reconcile the resulting effect.

### C04 — provider effect before durable receipt

Trace:
\`atomic_authorize_and_persist_outbox -> fenced_relay_send -> provider_apply\`

The provider may have applied the effect while AUREN has no durable receipt.
This is an UNKNOWN_EFFECT interval. A crash or lost response must not be
interpreted as failure or permission to mint a new operation ID.

### C05 — idempotency retention expiry

Representative trace:
\`atomic_authorize_and_persist_outbox -> fenced_relay_send -> provider_apply
-> fenced_relay_send -> expire_provider_idempotency_key -> provider_apply\`

Interpretation: after the provider forgets the idempotency key, a late retry
may create a second effect. AUREN cannot assume reusing a key is indefinitely
safe. It must know provider retention semantics and stop automatic retries
before that boundary, or require independently verified reconciliation /
human intervention.

### C06 — DB snapshot rollback

Representative trace:
\`atomic_authorize_and_persist_outbox -> fenced_relay_send -> provider_apply
-> fenced_relay_send -> restore_old_db_snapshot -> provider_apply\`

Interpretation: restoring a locally consistent old DB snapshot can erase
consumption/outbox/receipt records and reset the local operation identity while
provider state and pending requests remain outside the snapshot. Reauthorizing
after restore can create a new operation identity for the same intended effect;
the provider may then treat it as a distinct request and apply a duplicate. A
hash chain stored only inside the rolled-back DB is not an independent rollback
anchor.

### C07 — independent checkpoint

Trace:
\`atomic_authorize_and_persist_outbox -> write_independent_checkpoint
-> restore_old_db_snapshot -> detect_checkpoint_mismatch\`

Interpretation: a checkpoint held outside the restored failure domain can
detect the stale local epoch and block dispatch. Detection is not recovery:
the system must preserve evidence, reconcile provider state, and require
controlled recovery before resuming.

### C08 — correlated read-back

Trace:
\`atomic_authorize_and_persist_outbox -> fenced_relay_send -> provider_apply
-> correlated_readback_mutant\`

Interpretation: a second query is not independent merely because it is called
“read-back”. If it shares the same provider, account, cache, credentials,
control plane, or failure domain as the original receipt, it may repeat the
same false claim. Independence must be defined per provider and threat model.

## 6. Safety and liveness

Safety properties:
- no authorization/dispatch commitment after revocation;
- no provider request sent after revocation has linearized;
- no duplicate external effect for one approved operation;
- no VERIFIED_SUCCESS without a correct independent read-back;
- stale DB epoch blocks further dispatch when it conflicts with an independent
  checkpoint.

A request sent before revocation may still take effect afterward. That is not
a violation of the send-order property; it is an in-flight external operation
requiring cancellation/reconciliation semantics.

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

## 8. Exact execution and reproducibility record

The exact Python file fetched from the feature branch was executed with Python
3.13.5. Its retrieved content length was 8,789 UTF-8 characters. The computed
Git blob SHA-1 (including the canonical Git blob header) matched the fetched
GitHub blob SHA:
16870915314b20461c827a2396cdd4fbf457500a

Observed output:
- bounded depth: 12
- state-depth pairs: 23,750 (not unique abstract states)
- transitions examined: 71,662
- counterexample classes: authorization/dispatch commit after revoke,
  provider request sent after revoke by a stale relay, duplicate provider
  effect after idempotency expiry, and false VERIFIED_SUCCESS from correlated
  read-back.
- explicit traces: revoke before relay blocks; revoke after send leaves an
  in-flight request; snapshot rollback followed by reauthorization can produce
  a duplicate; an independent checkpoint detects rollback; provider effect
  can exist before durable receipt.

This confirms exact stored-file execution for this bounded Python model only.
It does not establish production behavior.

A GitHub Actions run associated with the latest PR head completed successfully:
run ID 44745714679 (workflow “AUREN-9 tests”), job ID 136320358310 (“test”).
The visible completed steps include “Run unit tests” and “Compile Python tools”.
The job summary does not show an explicit invocation of this research-only model
file. Therefore this is repository unit-test/tool-compile CI success, not CI
validation of the distributed failure model.

## 9. Decision

- KEEP: single-use authorization, exact intent binding, UNKNOWN_EFFECT,
  provider idempotency, independent checkpoint, independent read-back.
- MODIFY: require relay-side revocation fencing, not only pre-dispatch checks;
  model late retries and provider retention expiry explicitly.
- HOLD: all production code, DB/schema changes, provider integration,
  automation activation, and autonomous external dispatch.
- NOT_PROVEN: distributed linearizability, crash consistency, cryptographic
  authenticity, real provider behavior, and liveness.

No production code, database, schema, provider, permission, or automation was
changed. No external action was executed. PR #36 remains draft and unmerged.
