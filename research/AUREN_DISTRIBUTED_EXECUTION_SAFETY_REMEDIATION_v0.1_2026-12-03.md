# AUREN Distributed Execution Safety Remediation — v0.1
Date: 2026-12-03
Status: RESEARCH / DESIGN CANDIDATE / NOT IMPLEMENTED
Target: research/personal-chief-of-staff-v0.1 (PR #36)
Decision boundary: no production code, database, schema, provider, credential, permission, workflow, or automation changes.

## 1. Executive finding

The distributed-failure model exposed real design hazards, but the current Python abstraction has a semantic naming defect: `dispatch_committed` is set when authorization is consumed and the outbox row is persisted, not when a remote provider accepts a request. Its invariant should be renamed to `authorization_outbox_commit_before_revoke`; actual send ordering is represented separately by `request_sent_before_revoke`. Do not interpret the old variable as proof that remote dispatch was committed.

The decisive systems boundary is this:

**AUREN can serialize its own authorization and send decisions, but cannot guarantee that a remote provider will reject a request after revocation unless the provider participates in the fencing/conditional-acceptance protocol or offers a reliable cancellation contract.** A last-moment local check does not close the network race between check and provider acceptance. If the provider cannot validate a monotonic authorization generation, strict post-revocation effect prevention is NOT GUARANTEED. The safe response is to preserve the in-flight state, stop unsafe retries, reconcile, and escalate.

The design objective is not a universal exactly-once claim. It is: exact intent binding; single-use authority; durable intent-to-dispatch handoff; duplicate-tolerant delivery; provider-specific idempotency; explicit UNKNOWN_EFFECT; rollback detection; independent evidence; and fail-closed recovery.

## 2. Evidence and prior-art crosswalk

### Primary standards / engineering sources

1. **Herlihy & Wing (1990), Linearizability: A Correctness Condition for Concurrent Objects**, ACM TOPLAS 12(3), DOI 10.1145/78969.78972. A concurrent operation must appear to take effect at a point between invocation and response while respecting real-time ordering. Apply this to the authority ledger's consume/revoke decision, not to an imaginary atomic transaction spanning AUREN and an unrelated provider.
   - https://www.cs.columbia.edu/~wing/publications/HerlihyWing90.pdf

2. **RFC 9110 §9.2.2, HTTP Semantics**. A client SHOULD NOT automatically retry a non-idempotent request unless it knows the semantics are idempotent or can detect that the original was not applied. This is the normative basis for stopping blind retries after an ambiguous POST-like operation.
   - https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2

3. **AWS Prescriptive Guidance, Transactional Outbox**. Persist the business-state transition and outbox event in the same local DB transaction; relay delivery can still be duplicated, so consumers must be idempotent and ordering must be explicit. Outbox solves the local dual-write gap; it does not make a remote side effect atomic with the local database.
   - https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html

4. **AWS Builders' Library, Making retries safe with idempotent APIs**. Idempotency must be defined by operation identity and service behavior; late-arriving requests and request-identifier lifecycle are explicit design problems. AUREN must not assume a provider retains keys forever.
   - https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/

5. **RFC 9449, DPoP**. DPoP sender-constrains a token and binds proof claims to HTTP method and URI; it does not itself sign or bind the complete request body. Use it as a token-replay control, not as a substitute for a canonical intent/body digest signature.
   - https://www.rfc-editor.org/rfc/rfc9449.html

6. **RFC 9700, OAuth 2.0 Security BCP**. Recommends sender-constrained tokens (mTLS or DPoP) to reduce stolen-token replay. This protects token use; it does not prove that the principal approved the exact business operation.
   - https://www.rfc-editor.org/rfc/rfc9700.html

7. **RFC 8693, OAuth Token Exchange**. Its subject/actor distinction is useful for recording whose authority is being exercised and which delegated actor is exercising it. Token exchange is not itself evidence of human consent.
   - https://www.rfc-editor.org/rfc/rfc8693.html

8. **TLC documentation**. TLC is an explicit-state model checker for finite TLA+ specifications and supports safety/liveness checking. Java 11+ is documented as sufficient; the official release JAR must be acquired and checksum-verified before execution.
   - https://docs.tlapl.us/using:tlc:start
   - https://github.com/tlaplus/tlaplus

9. **NIST SP 800-193**. Firmware rollback protection is an adjacent precedent for protecting a current trusted generation against restoration of an older but internally authentic image. It is not a direct specification for AUREN databases; the transferable principle is an independently protected anti-rollback anchor.
   - https://doi.org/10.6028/NIST.SP.800-193

### Evidence limitations

- These sources support design patterns and protocol constraints; they do not validate AUREN's implementation.
- AWS examples are service-specific guidance, not a universal proof of external exactly-once execution.
- RFC 9449/9700/8693 address OAuth security/delegation, not the complete AUREN approval protocol.
- NIST SP 800-193 addresses platform firmware resiliency; its application to AUREN is an analogy requiring separate engineering validation.
- An October 2026 Internet-Draft on execution-finality and protected state was located as a work-in-progress lead. Its own status says it is informational, not IETF consensus, and not a complete interoperable protocol. It is excluded from normative requirements pending independent review.
  - https://www.ietf.org/archive/id/draft-das-execution-finality-enforcement-00.html

## 3. Corrected failure model semantics

Rename and separate the events. Never collapse these into one boolean:

- `grant_consumed`: one-use authority was consumed in the local authority ledger.
- `outbox_committed`: the exact operation envelope and outbox event were durably committed in the same local transaction.
- `relay_claimed`: a worker acquired a time-bounded lease with fencing generation.
- `provider_request_sent`: bytes may have left AUREN; this does not prove provider receipt.
- `provider_accepted`: provider has acknowledged acceptance; this does not always prove effect completion.
- `provider_effect_observed`: provider's authoritative state shows the requested effect.
- `receipt_durable`: AUREN durably recorded provider response/evidence.
- `verified_success`: independent evidence satisfies the operation-specific success predicate.
- `unknown_effect`: the request may have taken effect but current evidence cannot decide.
- `revocation_epoch`: monotonic authority generation; increases on revocation or scope/policy invalidation.
- `relay_fencing_token`: monotonic worker generation; stale workers must be rejected at the enforcing sink.

The previous model's `dispatch_committed` is semantically misleading because it becomes true at outbox creation. Preserve the historical model and its prior output; correct the next version rather than silently rewriting old results.

## 4. Recommended architecture

### 4.1 Canonical Intent Envelope (CIE)

Create a canonical, versioned operation descriptor. Minimum fields:

- schema/version and canonicalization algorithm identifier;
- stable `operation_id` generated once and never regenerated during retry/recovery;
- principal (human/user), actor (delegated agent), executor identity, and key identifiers;
- action, target resource/account, provider and endpoint/audience;
- exact parameters including amount, currency, recipient, content digest, and side-effect class where applicable;
- allowed scope, policy version/hash, authorization epoch, issued-at, expiry, nonce;
- idempotency key and provider idempotency contract/version;
- cancellation/reconciliation capabilities and expected success predicate.

Canonicalize deterministically, reject duplicate/ambiguous fields, then hash the complete envelope. Human approval must display a comprehensible summary of the same envelope whose digest is signed/approved. A WebAuthn challenge may bind the digest, but user-verification success alone is not proof that the user saw and approved the exact operation. DPoP does not replace this body binding.

### 4.2 Local atomic authority transaction

In one serializable/appropriately locked local transaction:

1. verify grant is unused, unexpired, correctly scoped, and bound to the exact CIE digest;
2. verify current principal, actor, executor, policy version and revocation epoch;
3. consume the grant exactly once;
4. persist the immutable CIE, digest, operation_id, and outbox event;
5. append an audit event with prior/new authority epoch;
6. commit.

A crash before commit means no authority consumption and no outbox item. A crash after commit means the outbox item survives and can be recovered. This is a local atomicity guarantee only.

### 4.3 Relay lease and fencing

- Relay claims are leases, not grants of authority.
- Every claim receives a monotonically increasing fencing token from an authority that cannot roll back with the worker's local snapshot.
- A worker must re-read current operation state and revocation epoch immediately before transmission.
- A stale worker must not be able to renew or use an older lease after a newer generation exists.
- Where the provider supports conditional requests, pass the operation generation/fencing token and require the provider to reject lower generations atomically at effect acceptance.
- If the provider cannot enforce fencing, document the residual race: a request transmitted before revocation may be accepted after revocation. Do not claim strict remote revocation linearizability.

A local pre-send check reduces stale dispatch but cannot, by itself, eliminate the time-of-check/time-of-use race across an uncooperative network provider.

### 4.4 Provider idempotency and retry contract

For each provider, maintain a reviewed capability record:

- idempotency supported? scope (account/endpoint/key);
- retention duration and when the retention clock starts;
- same-key/same-payload behavior;
- same-key/different-payload behavior;
- concurrent duplicate behavior;
- status lookup by idempotency key or stable provider operation ID;
- cancellation semantics and cancellation race;
- whether lookup is strongly consistent or eventually consistent.

Rules:

1. Reuse the exact same `operation_id`, idempotency key, and CIE digest for retries of one logical operation.
2. Never mint a new operation ID just because the client timed out.
3. Retry only inside the documented provider idempotency window and only with byte-equivalent semantic payload.
4. After retention expiry, disable automatic resend. Query provider state using a durable provider reference; if no authoritative lookup exists, remain `UNKNOWN_EFFECT` and require human adjudication.
5. A new operation ID requires a new explicit human approval and a documented reason that the previous operation did not take effect.
6. Treat provider idempotency as provider-specific protection, not a global exactly-once theorem.

### 4.5 Crash windows and recovery

| Crash / race window | Durable state to preserve | Recovery rule |
|---|---|---|
| Before authority transaction commit | no consumed grant/outbox | safe to restart preparation; require fresh validation |
| After consume + outbox commit, before relay | outbox + CIE + operation ID | resume same operation; no new grant/ID |
| Relay claim before send | lease + fencing generation | lease expiry permits new claim with higher generation |
| During send / no response | send-attempt record + UNKNOWN_EFFECT | no blind new operation; provider lookup or same-key retry within retention |
| Provider effect before receipt persistence | operation ID + provider reference if known | read authoritative provider state; preserve UNKNOWN_EFFECT until resolved |
| Revoke before provider acceptance | revocation epoch | provider-side epoch/fencing check required for strict rejection |
| Revoke after provider acceptance | in-flight/accepted operation | do not claim retroactive cancellation; invoke documented cancellation and reconcile |
| Idempotency retention expiry | original key + expiry metadata | no automatic resend; query/review |
| Local DB snapshot rollback | local epoch vs independent checkpoint | block all dispatch until reconciliation and controlled epoch re-establishment |
| Checkpoint unavailable | inability to prove current epoch | fail closed; read-only mode |
| Read-back correlated with write path | shared failure-domain declaration | evidence is not independent; no VERIFIED_SUCCESS based on it alone |

### 4.6 Anti-rollback anchor

A hash chain stored only in the same restorable database is not an anti-rollback anchor. Use an independently protected monotonic generation/checkpoint outside the DB snapshot failure domain. The anchor should record at least:

- authority epoch and latest consumed operation sequence;
- latest revocation/policy generation;
- latest durable operation IDs and terminal/unknown status commitments;
- checkpoint sequence, timestamp, signer/key ID and signature.

On restore, compare local state with the external anchor before enabling any dispatch. If the anchor is unavailable or older than local state, block. If local state is older than the anchor, treat as rollback and reconcile all operations after the restored point. If the anchor itself may be compromised or rolled back, this mechanism cannot prove freshness; require a second independent witness or manual recovery.

Do not send sensitive CIE content to an external checkpoint. A signed digest/sequence commitment is sufficient for rollback detection, subject to privacy and key-management review.

### 4.7 Independent read-back

Independence is a property of the evidence path, not a label. Record whether the read-back shares:
- provider backend/database;
- API gateway/control plane;
- credentials/identity;
- cache/CDN;
- account/tenant;
- operator/admin;
- network/failure region.

A second API call to the same cached endpoint is not independent. If the provider has only one authoritative state source, report `PROVIDER_CONFIRMED`, not `INDEPENDENTLY_VERIFIED`. Reserve `VERIFIED_SUCCESS` for an operation-specific predicate supported by a genuinely independent or explicitly accepted authoritative source. Record evidence provenance and freshness.

## 5. State machine and invariants

Recommended operation states:

`PREPARED -> APPROVED -> COMMITTED_TO_OUTBOX -> CLAIMED -> SENT_OR_UNKNOWN -> PROVIDER_ACCEPTED -> EFFECT_OBSERVED -> VERIFIED_SUCCESS`

Alternative terminal or holding states:
`REJECTED`, `REVOKED_BEFORE_SEND`, `EXPIRED`, `VERIFIED_NO_EFFECT`, `VERIFIED_PARTIAL`, `UNKNOWN_EFFECT`, `BLOCKED_ROLLBACK`, `MANUAL_REVIEW`.

Never transition from `UNKNOWN_EFFECT` directly to a new operation. First reconcile the original operation. Never convert a provider acknowledgement into VERIFIED_SUCCESS without the defined effect predicate.

Safety invariants for the next model:

- S1: every provider send references exactly one immutable, approved CIE digest.
- S2: grant consumption and outbox persistence are atomic in the local authority store.
- S3: no local send authorization is issued against a stale revocation/policy epoch.
- S4: if the provider enforces fencing, it never accepts a lower epoch after a higher epoch has been committed.
- S5: one logical operation never receives a new operation ID during retry/recovery.
- S6: no automatic retry occurs after provider idempotency retention expires unless authoritative lookup proves no effect.
- S7: UNKNOWN_EFFECT is never treated as NO_EFFECT.
- S8: a rollback mismatch blocks all new dispatch.
- S9: VERIFIED_SUCCESS implies the operation-specific evidence predicate and declared evidence independence level.
- S10: a revocation after provider acceptance does not rewrite history as if the request had never been sent.

Liveness properties must be separate and conditional. Under explicit assumptions that the authority store, checkpoint, relay, provider, and reconciliation source eventually recover; leases eventually expire; and fair workers continue scheduling, every valid non-revoked operation should eventually reach a terminal or human-review state. Do not weaken S1–S10 to claim progress.

## 6. TLA+/TLC independent model plan

The next formal model must use separate variables/actors for Authority, Relay-1, Relay-2, Provider, Revocation Authority, Checkpoint Custodian, and Verifier. Model at least two workers and two operations; include nondeterministic crashes/restarts, delayed/duplicated messages, response loss, key expiry, snapshot restore, checkpoint outage, and correlated read-back.

Do not reuse the current Python model's variable names without correcting their semantics. In particular, separate:
- local authority commit,
- relay claim/lease generation,
- network send,
- provider acceptance,
- provider effect,
- durable receipt,
- verification result.

TLC execution requirements:
1. Write a finite `.tla` specification and matching `.cfg`.
2. Pin the TLC release version and verify the downloaded JAR checksum against a trusted release artifact.
3. Run safety invariants first; retain shortest counterexample traces.
4. Run liveness only with declared fairness and availability assumptions.
5. Run unsafe mutants: no relay revalidation, no fencing, new operation ID after timeout, retry after key expiry, local-only hash chain, same-path read-back.
6. Record exact spec/config/JAR hashes, Java version, TLC command, state count, distinct state count, transitions, depth, runtime, invariants, temporal properties, and raw output.
7. Exact stored files must be the files executed. CI must invoke the TLA+ model explicitly before any CI-validation claim.

Current status: TLA+/TLC NOT_RUN. The official TLC documentation confirms Java 11+ and the CLI invocation; a prior download attempt failed due DNS/network unavailability. Reattempt only when a verified artifact can be obtained.

## 7. Adversarial acceptance matrix

| ID | Scenario | Required result |
|---|---|---|
| D01 | crash before local commit | no grant consumed, no outbox |
| D02 | crash after local commit before relay | same outbox operation resumes |
| D03 | two relays claim same item | only newest fencing generation may proceed |
| D04 | old relay wakes after lease expiry | stale generation rejected |
| D05 | revoke before relay claim | no send |
| D06 | revoke between local check and provider acceptance | provider rejects stale epoch, or limitation is explicitly recorded if unsupported |
| D07 | revoke after provider acceptance | preserve in-flight effect; cancellation/reconciliation only |
| D08 | provider effect then response lost | UNKNOWN_EFFECT, same operation identity |
| D09 | retry within provider key retention | provider returns same logical result; no duplicate effect |
| D10 | retry after provider key expiry | automatic send blocked |
| D11 | same key with changed payload | reject locally before send |
| D12 | DB snapshot rollback with newer external checkpoint | BLOCKED_ROLLBACK |
| D13 | checkpoint unavailable during restore | fail closed |
| D14 | checkpoint rollback/compromise | no false claim of protection; require second witness/manual review |
| D15 | read-back shares cache/control plane | cannot claim independent verification |
| D16 | provider has no lookup/cancel/idempotency | remain UNKNOWN_EFFECT / MANUAL_REVIEW; no automatic resend |
| D17 | principal/actor/executor/policy drift | approval invalidated; fresh exact-intent approval required |
| D18 | body changes but DPoP method/URI remains same | CIE/body-digest signature detects change |
| D19 | duplicate/late provider callback | deduplicate by stable provider event ID and operation ID |
| D20 | partial provider effect | VERIFIED_PARTIAL or UNKNOWN_EFFECT; never VERIFIED_SUCCESS |

## 8. AUREN implementation boundary

The current public main README describes AUREN-9 as SQLite schema v3 plus local Python CLI and bounded metadata discovery; hosted sync, scheduled discovery, MCP integration, and autonomous promotion are not implemented. Therefore this design must not be described as an existing runtime capability.

The current PR #36 branch is a research-only branch. On 2026-12-03, GitHub comparison reported it 19 commits ahead and 2 behind main, with a diverged status. Do not merge it or retarget it blindly. Reconcile the two newer main commits before any promotion. This document is intentionally added to the existing research branch only.

No production code, DB, schema, workflow, credentials, provider, permissions, or automation were changed by this design. No external action is authorized. All execution remains HOLD until provider contracts, key custody, independent checkpoint custody, exact TLA+ model checking, and real failure-injection evidence exist.

## 9. Decision

- KEEP: exact intent binding, one-use grant, UNKNOWN_EFFECT, provider-specific idempotency, independent rollback anchor, evidence provenance.
- MODIFY: rename the old dispatch variable; separate local outbox commit from remote send/accept/effect; add multi-worker leases and sink-enforced fencing; add provider-specific retention and lookup contract.
- HOLD: autonomous external dispatch, production schema/code changes, provider integrations, automatic retry after ambiguity or key expiry.
- NOT_PROVEN: remote revocation linearizability without provider cooperation, exactly-once external effect, crash consistency of deployed storage, checkpoint compromise resistance, read-back independence, liveness, production safety.

## 10. References

- Herlihy & Wing, 1990: https://www.cs.columbia.edu/~wing/publications/HerlihyWing90.pdf
- RFC 9110 §9.2.2: https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2
- AWS Transactional Outbox: https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html
- AWS Builders' Library — Idempotent APIs: https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/
- RFC 9449 DPoP: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 OAuth Security BCP: https://www.rfc-editor.org/rfc/rfc9700.html
- RFC 8693 Token Exchange: https://www.rfc-editor.org/rfc/rfc8693.html
- TLC documentation: https://docs.tlapl.us/using:tlc:start
- TLA+ tools: https://github.com/tlaplus/tlaplus
- NIST SP 800-193: https://doi.org/10.6028/NIST.SP.800-193
