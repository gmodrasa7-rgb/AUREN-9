# AUREN Authorization Finality Remediation v0.6

Date: 2026-12-09
Branch: `research/authorization-finality-v0.4-20261209`
Base: `main` at `fcf9d52f9e6bfc6a97db80fc43dc39945e719f27`
Disposition: research-only; no production promotion.

## 1. Current-state recovery

The previous report was stale. The original PR #36 branch `research/personal-chief-of-staff-v0.1` had not advanced since 2026-12-03 and was now 59 commits ahead / 15 behind current `main`. Its merge base remained `30f062ab74d52fdd7c0807b7f9e4a63083fd79cd`; current `main` was `fcf9d52f9e6bfc6a97db80fc43dc39945e719f27`.

PR #36 remains OPEN / DRAFT / UNMERGED. No rebase, merge, close, or main write was performed. A fresh research branch was created directly from the current main SHA to avoid layering new work on the stale base.

Current main's intervening changes include the evidence-gated execution ledger v4/v5, Colab/Drive persistence bridge, and fail-closed empty-database initialization. These were preserved by branching from the current main commit; this research change does not edit those files.

## 2. Fresh source review

### IETF Agent Revocation Closure -04

https://datatracker.ietf.org/doc/html/draft-watts-oauth-agent-revocation-closure-04

The current Datatracker page lists -04, published 2026-11-16, as an active individual Internet-Draft. It is not an adopted RFC or IETF standard. It distinguishes revocation request, token/grant invalidation, and delegated-authority closure. Its closure model requires a declared scope, nonempty authority roots and consequential sinks, a normal-path witness, coverage of every declared authority-to-sink path, no outstanding in-scope pending operations, and no relevant unknown state. PARTIAL, FAILED and UNKNOWN are not CLOSED. Closure is prospective and does not undo effects already committed.

### IETF Finality-Bound Revocation -00

https://datatracker.ietf.org/doc/html/draft-das-finality-bound-revocation-00

This active individual Internet-Draft (published 2026-09-16; not an RFC) formalizes the finality-sink requirement: for a strict prevention claim, the current revocation state must be authoritative at the consequence boundary and its check must be atomic with, or protected by an equivalent serialization rule around, the effect commit. Cached bounded-staleness state and incomplete path mediation are mitigation, not the same prevention guarantee. It also identifies crash recovery, rollback, event loss/reordering, alternate paths, multi-hop delegation and pending queued acts as required test areas.

### Existing standards and implementation references

- OAuth Token Revocation, RFC 7009: https://www.rfc-editor.org/rfc/rfc7009
- OAuth Token Exchange, RFC 8693: https://www.rfc-editor.org/rfc/rfc8693
- OAuth Token Introspection, RFC 7662: https://www.rfc-editor.org/rfc/rfc7662
- DPoP, RFC 9449: https://www.rfc-editor.org/rfc/rfc9449
- OAuth 2.0 Security Best Current Practice, RFC 9700: https://www.rfc-editor.org/rfc/rfc9700
- AWS idempotent API design: https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/
- AWS transactional outbox: https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html

Interpretation: these mechanisms address token invalidation, delegation, proof-of-possession, durable message publication and duplicate handling. They do not automatically prove the full end-to-end property unless the actual sink, current revocation basis, operation identity and all effectuation paths are covered.

## 3. TLA+ toolchain correction

The previous report's TLA+ v1.8.0 digest was stale. The official GitHub release API currently identifies the v1.8.0 `tla2tools.jar` asset as:
- asset ID: `839645666`
- size: `4,515,616` bytes
- current SHA-256: `28db9aefb82351b746c3d87cfab58a9c82ae704ebcc9ee7544b79e68462d6f1b`
- release published: 2026-12-06
- release tag: `v1.8.0`, described as a rolling release.

GitHub issue #1399 documents that the v1.8.0 release artifact was replaced after publication and its SHA-256 changed:
https://github.com/tlaplus/tlaplus/issues/1399

The CI job now pins the current SHA-256 and fails closed if the downloaded bytes differ. This prevents silently trusting a changed artifact, but the upstream release is not immutable; digest changes require independent review and a deliberate pin update. The current execution container still cannot resolve external DNS, so the JAR could not be downloaded locally. The new GitHub Actions job is the controlled execution route and remains pending until its run is inspected.

## 4. TLA+ model v0.4

Added:
- `research/AUREN_FINALITY_BOUND_AUTHORIZATION_MODEL_v0.4.tla`
- baseline configuration and five negative configurations.

The model now separates:
- local authority epoch from the sink's propagated epoch;
- provider epoch support from an atomic current-authority check at finality;
- response-cache expiry from operation tombstone and idempotency-key binding deletion;
- pending work from committed effects;
- cancellation/fencing before closure;
- witness presence from the external independence assumption;
- database rollback from the independent checkpoint and fail-closed gate;
- non-vacuous closure requirements (authority root, sink, and observed normal path).

Safety invariants include:
- `AtMostOneEffect`
- `EffectWasCurrentAtSink`
- `StrictRevocationPrevention`
- `NoFalseVerified`
- `NoUnblockedRollback`
- `ClosureHasNoPending`
- `ClosureNonVacuous`
- `ClosureRequiresProviderSupport`
- `NoEffectAfterSinkFence`

Expected mutant counterexamples:
1. no provider epoch and no atomic finality check -> stale effect after revocation;
2. provider epoch mirror without atomic current-authority check -> propagation-window stale effect;
3. deletion of both durable operation tombstone and key binding -> late retry duplicate effect;
4. correlated witness -> false VERIFIED_SUCCESS;
5. missing rollback gate -> operation may proceed from restored stale state;
6. non-vacuous closure check disabled -> CLOSED without a valid authority root.

Scope limitation: this is a bounded, single-root/single-sink abstraction. It is not yet a multi-sink authority graph, provider implementation, proof of all effectuation paths, or liveness model. The model deliberately distinguishes a local revocation event from sink-observed propagation and from an atomic finality check.

## 5. CI integration

Updated `.github/workflows/tests.yml` on this research branch:
- preserves the main-branch Python test job and pinned action revisions inherited from current main;
- adds a Java 21 / TLA+ v1.8.0 job;
- downloads the official JAR and verifies the pinned SHA-256 before execution;
- runs SANY syntax/semantic parsing;
- runs TLC baseline invariants;
- runs each negative configuration and requires the named invariant violation, so an unexpected failure is not accepted as an expected counterexample.

CI is the execution gate. No TLA+ success or expected counterexample is claimed until the exact branch-head run and logs have been read back.

## 6. Python model v0.5

Added `research/AUREN_SINK_BOUND_AUTHORIZATION_MODEL_v0.5.py` and its integration test.

Corrections:
- an expected destructive tombstone-GC counterexample is no longer counted as a passing safety test;
- output distinguishes `checks=15/15 PASS` from `expected_counterexamples=1 reproduced`;
- witness independence checks four separate dimensions: infrastructure, administration, storage, and signing authority;
- the trust-domain identity inventory remains an external trust assumption. String inequality alone is not cryptographic proof of independence.

The Python model remains synthetic and sequential. It does not simulate real concurrent transactions, authenticate approvals, verify signed provider receipts, or prove an actual provider's atomicity.

## 7. Execution status and evidence

- Fresh branch created from current main: `fcf9d52f9e6bfc6a97db80fc43dc39945e719f27`.
- New TLA+ v0.4 model and configurations committed.
- New Python v0.5 model and test committed.
- TLA+ CI job added with current release digest pin.
- Local JAR download: NOT AVAILABLE because DNS resolution failed.
- SANY/TLC execution: PENDING GitHub Actions.
- Python test: PENDING GitHub Actions.
- Provider integration: NOT RUN.
- Main/production/database/schema/provider/credentials/permissions/automation: unchanged by this research branch.

## 8. Acceptance gates before any production claim

1. Exact current branch-head Python tests pass.
2. SANY parses the v0.4 model.
3. Baseline TLC run completes with every invariant holding.
4. Every mutant fails for the specifically expected invariant, not for syntax, configuration, or infrastructure errors.
5. TLC counterexample traces are preserved as artifacts or in the report.
6. Expand from single sink to finite multi-sink authority graph, delegated descendants, queue/retry/timer paths, partial failure, and closure receipt scope.
7. Verify provider transaction/linearization semantics against primary vendor documentation and an isolated integration test.
8. Test crash before/after commit, lost acknowledgement, replay, event reordering, stale cache, split-brain, rollback and tombstone retention boundaries.
9. Independent witness trust roots must be authenticated and operationally separate; a model field is not evidence.
10. Only after the above, assess a separately reviewed production design. No automatic merge or deployment is implied.

## 9. Final disposition

Research implementation has been advanced on a fresh branch based on current main. The previous PR #36 remains untouched and stale; it is not a suitable current merge candidate. The new work is not production-ready. Strict revocation prevention, global closure, exactly-once external effects, and real provider safety remain unproven until formal model checking and provider-level evidence are complete.
