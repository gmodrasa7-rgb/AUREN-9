# AUREN Trusted Authorization — Remediation v0.5

Date: 2026-12-03
Branch: `research/personal-chief-of-staff-v0.1`
Disposition: RESEARCH HOLD; no production promotion.

## 1. Fresh repository and CI audit

- PR #36: OPEN / DRAFT / UNMERGED.
- Head at audit start: `817a1ae206f9f666946f2fe9288ff5a6e50be474`.
- Base main: `51e8eeab788b79ce5ec4f18391ca0b5fb50eda2f`.
- Compare: DIVERGED, 50 commits ahead / 2 behind.
- Workflow run `46999554757` (#370) tested exact head `817a1ae206f9f666946f2fe9288ff5a6e50be474`; completed SUCCESS.
- Job `test`: SUCCESS. Steps `Run unit tests` and `Compile Python tools`: SUCCESS.
- This is repository CI evidence for that exact commit only. It does not prove distributed linearizability, provider behavior, TLA+ correctness, global closure, or exactly-once external effects.

## 2. Fresh prior-art revision

### Current Agent Revocation Closure draft

The current Datatracker revision is `draft-watts-oauth-agent-revocation-closure-04`, published 2026-11-16. The previous report cited -02; this is now superseded for current-state review.

Primary URL:
https://datatracker.ietf.org/doc/html/draft-watts-oauth-agent-revocation-closure-04

Important requirements added or clarified in -04:
- authority epochs and inheritance across delegated/exchanged credentials, child agents, transaction context, cached decisions and queued work;
- a declared authority graph and bounded enforcement scope;
- non-vacuity: nonempty authority roots, nonempty consequential sinks, and a normal-path witness;
- closure barriers across every declared root-to-sink path;
- pending operations must be canceled, fenced, completed before closure, or independently reauthorized under a new epoch;
- `CLOSED` requires no reachable old-epoch admission, no outstanding in-scope operations, and no relevant unknown state;
- `PARTIAL`, `FAILED`, and `UNKNOWN` are not `CLOSED`;
- a closure receipt is integrity-protected, epoch/scope-bound evidence, not a bearer credential;
- closure is prospective and scoped; it does not undo effects committed before the closure boundary.

Status caveat: this is an individual IETF Internet-Draft, not an adopted RFC or IETF standard. It must be cited as work in progress.

### Finality-bound commit

https://datatracker.ietf.org/doc/html/draft-das-finality-bound-revocation-00

The draft requires authoritative revocation state and atomic check-and-commit at the consequence-bearing sink for a prevention claim. Bounded staleness or incomplete path coverage provides mitigation, not the same prevention guarantee. It also discusses TOCTOU, partitions, rollback, replay and alternate effectuation paths. This is also an individual Internet-Draft, not a standard.

## 3. New exact-code correction in v0.4 Python model

Updated:
`research/AUREN_SINK_BOUND_AUTHORIZATION_MODEL_v0.4.py`

Commit:
`0d4dce17b66d8fa41c93c921487d9f189302b611`

Audit finding:
- `expire_idempotency_cache()` previously contained only comments and `pass`.
- Therefore the test name claimed to exercise response-cache expiry, but no response cache state existed and no cache entry was actually expired.
- The permanent operation ledger/key index did remain, but the cache-expiry branch was not represented.

Correction:
- Added a distinct disposable `response_cache`.
- `expire_idempotency_cache()` now removes only the response-cache entry.
- Durable operation tombstone and idempotency-key binding remain separate and are not erased by cache expiry.
- A retry resolves the durable operation record and repopulates the response cache without creating another effect.
- The existing 15-scenario runner now asserts that the response-cache entry is present, actually removed, the durable operation/key records remain, and the replay returns the prior receipt with one effect.

Validation:
- GitHub accepted the update and returned commit `0d4dce17b66d8fa41c93c921487d9f189302b611`.
- Post-correction GitHub Actions run #408 (`47000918684`) completed SUCCESS for exact commit `0d4dce17b66d8fa41c93c921487d9f189302b611`.
- Inspected job `test`: `Run unit tests` SUCCESS; log shows `test_committed_research_model_scenarios` PASS and the suite reports `Ran 9 tests ... OK`. That unittest imports the exact committed model file and asserts its internal runner prints `tests=15/15 PASS`. `Compile Python tools` SUCCESS.
- Therefore the updated response-cache expiry scenario is CI-executed. This validates the synthetic model/test only, not any real provider or distributed guarantee.

## 4. TLA+ status and tool acquisition

Official release page:
https://github.com/tlaplus/tlaplus/releases/tag/v1.8.0

The official GitHub release API identifies `tla2tools.jar` asset ID `819078360`, size 4,512,282 bytes, with asset digest:
`sha256:71c10e61d3ffe3b55549a9915142f5e2da106449d83119ee5418524ac719aae7`

The release page separately publishes SHA-1:
`bd74ff092f5c7bc06b88921a661b98d85fbc8f92`

The v1.8.0 release is marked prerelease. Prefer the API-provided SHA-256 asset digest for integrity checking; do not treat a copied SHA-1 as a substitute for verifying the downloaded bytes.

Attempted download from the official GitHub release in the current execution environment failed because DNS resolution returned `Temporary failure in name resolution`. No JAR was downloaded; no local checksum was computed. SANY and TLC remain NOT_RUN.

No claim of TLA+ syntax validation, model checking, or counterexample confirmation is made.

## 5. Model scope limitations and required formal tests

The existing v0.3 TLA+ model is a small single-operation/single-scope abstraction. It does not yet encode the full authority graph, multiple sinks, all derived-authority lineage, or a closure receipt with declared coverage. Its boolean `remoteClosure` cannot establish global or complete closure.

The no-tombstone configuration permits a candidate retry path after tombstone deletion and a newer worker fence is claimed. Whether the intended counterexample is actually reached, and whether all other invariants behave as intended, remains unverified until TLC runs. Do not mark the mutant as detected based only on its configuration name or comments.

Required TLC matrix:
1. Baseline: all invariants hold under explicitly stated finite bounds.
2. No provider epoch enforcement: show that strict remote closure is not asserted and stale pre-propagation work remains possible.
3. Tombstone deletion + new worker/fence + late retry: seek a duplicate-effect counterexample.
4. Correlated witness: prevent `VERIFIED_SUCCESS`.
5. Missing sink / missing delegation descendant / unknown pending operation: prohibit `CLOSED`.
6. Empty root set or empty sink set / no normal-path witness: prohibit vacuous `CLOSED`.
7. Receipt replay across epoch or scope: reject.
8. Queue dequeue/retry/timer and sink commit racing with revoke: enforce the declared linearization result.
9. Crash immediately before and after sink commit; lost acknowledgement and restart.
10. Rollback of local snapshot while an independent monotonic checkpoint has advanced.
11. Network partition / split-brain: stale partition must not be selected to authorize a protected effect unless explicitly declared as bounded-staleness mitigation.
12. Scope narrowing, multi-sink partial failure, and delegated authority lineage.

Liveness is separate from safety. Any eventual-closure claim must state fairness, availability and timeout assumptions. No liveness claim currently exists.

## 6. Durable design rules (research acceptance criteria)

A production design must not claim a stronger guarantee than its sink/provider contract:

1. **No sink atomicity, no strict external effect.** If a provider cannot atomically enforce current authority epoch/fence at its irreversible commit point, block or defer the protected external effect. A local revoke flag is not remote revocation.
2. **Complete mediation.** Every effect route (direct API, queue, retry, scheduled job, child agent, credential refresh/exchange, fallback provider) must cross an independently enforceable closure barrier or be explicitly excluded from the declared scope.
3. **Authority lineage.** Derived credentials, delegated agents, cached decisions and queued jobs inherit their originating epoch unless a genuinely independent authorization creates a new epoch.
4. **Atomic sink transaction.** The provider's final epoch check, fence consumption, idempotency binding, operation tombstone and effect commit must share a transaction/linearization point or an equivalent provider-enforced atomic primitive.
5. **Idempotency retention contract.** Separate disposable response-cache TTL from durable operation identity. Define maximum request delay, retry lifetime, resource lifetime and retention. If a tombstone is deleted, the at-most-once guarantee expires unless another durable uniqueness mechanism remains. Indefinite tombstones are safe as a model assumption but have unbounded storage cost.
6. **Unknown means hold.** Lost responses, missing sink inventory, partitioned status, stale evidence, missing witness, and unresolved pending operations remain UNKNOWN/PARTIAL; never promote them to CLOSED or VERIFIED_SUCCESS.
7. **Independent witness.** Prove independence through distinct failure and administrative domains, authenticated records, freshness, anti-replay, and a complete sink inventory. A caller-supplied domain label is not proof.
8. **Anti-rollback.** Epochs, fencing counters, consumed operation IDs and closure receipts require monotonic, authenticated state protected from snapshot restore, reset, wraparound and cross-scope reuse.
9. **Scoped closure receipt.** Bind epoch, declared scope, sink classes, issuer, monotonic sequence/time, barrier digest, evidence digest and unresolved/excluded paths. A receipt is non-bearer evidence, not permission.
10. **Independent falsification.** Test negative outcomes and alternate paths, not only happy-path success. Preserve every failed CI run and every counterexample.
11. **No unsupported global claim.** `CLOSED` means closed only for the enumerated and evidenced scope. It does not mean every external system or every future consequence is closed.
12. **No production promotion until provider proof.** Synthetic models and CI tests are not provider integration evidence.

## 7. Final disposition

- v0.4 Python response-cache model correction: COMMITTED; CI PENDING.
- Existing branch CI #370: SUCCESS for prior head `817a1ae206f9f666946f2fe9288ff5a6e50be474`.
- Latest IETF Agent Revocation Closure revision: -04 reviewed; Internet-Draft only.
- TLA+ v1.8.0 asset digest identified from official release metadata; download blocked by DNS; SANY/TLC NOT_RUN.
- Strict provider-side revocation, global closure, exactly-once external effects and production safety: NOT PROVEN.
- PR #36 remains OPEN / DRAFT / UNMERGED.
- No main, production, runtime, DB, schema, provider, credentials, permissions or automation changes.


## 8. Post-correction CI evidence addendum

The model correction commit `0d4dce17b66d8fa41c93c921487d9f189302b611` was tested by GitHub Actions run #408 (`47000918684`). The run completed SUCCESS. The `test` job's unit-test and Python compilation steps both succeeded. The log confirms the committed-model integration unittest passed and the suite completed 9 tests with OK. The integration test asserts the research model runner's 15 internal scenarios report 15/15 PASS. The earlier #370 run remains evidence for its own earlier head only.


## 9. Tombstone-retention falsification test added

Further exact-code review found that the disposable response cache had been represented as state but was not yet used as a fast-path lookup. The latest Python model now:
- checks the response cache first, binding a cache hit to both the original operation ID and payload hash;
- falls back to the durable operation ledger and key binding after cache expiry;
- explicitly models a destructive retention mutant: expire the response cache, delete both durable operation/key tombstones, then retry the old request using a newly claimed worker fencing token.

The mutant is expected to create a second effect. It is now recorded as an `EXPECTED_COUNTEREXAMPLE`, not counted as a safety pass. The runner has 16 scenarios: 15 safety/behavior assertions plus one deliberately unsafe tombstone-GC counterexample. The CI integration test asserts both `tests=16/16 PASS; expected_counterexamples=1` and the explicit counterexample label.

Latest commits:
- response-cache fast-path binding: `512036f4ed4a7cbb4b91551d773d78601b1138cb`
- tombstone-GC counterexample: `d62850ca92a09a6131a225515a7daedc41aa7a34`
- test harness assertion update: `450b6ef61bf3bcae31faead8a08168bcba298157`

CI for the latest model/test commits has not yet been observed at report time. Until the exact head's workflow completes and logs are inspected, these latest changes remain CI PENDING. The earlier run #408 validates the prior cache-expiry correction only, not this newer 16-scenario revision.


## 10. CI evidence for 16-scenario model and preserved failure

The first run after adding the expected tombstone-GC counterexample failed:
- Run #428, ID `47001175255`, head `d62850ca92a09a6131a225515a7daedc41aa7a34`: FAILURE.
- Cause confirmed in logs: the test harness still asserted the old `tests=15/15 PASS` string, while the model correctly emitted `tests=16/16 PASS; expected_counterexamples=1`. The new counterexample was reproduced; the harness expectation had not yet been updated.
- Corrective commit: `450b6ef61bf3bcae31faead8a08168bcba298157`, which now asserts both the 16/16 count and the exact `EXPECTED_COUNTEREXAMPLE` label.
- Run #430, ID `47001180228`, exact head `450b6ef61bf3bcae31faead8a08168bcba298157`: SUCCESS. Inspected job: unit tests and Python compilation both succeeded.
- Run #434, ID `47001205013`, exact head `9d300298d70ec0100aa1346d1b091d07d0ef97d1` (report-only follow-up): SUCCESS. Inspected job: unit tests and Python compilation both succeeded.

The failure #428 is preserved as a test-harness synchronization defect, not deleted or reclassified as success. The correction validates that the synthetic model detects a duplicate-effect path after both durable tombstones are removed and a replacement worker receives a newer fence. It does not prove a real provider behaves identically; that remains a provider contract/integration question.


## 11. Latest branch-head verification

After the 16-scenario model, harness and audit addenda were committed, the current branch head was `23c596e1e044ca109466fd8097b531f9c089035a`.

- GitHub Actions run #437 (`47001275263`) for that exact head: SUCCESS.
- Inspected `test` job: `Run unit tests` SUCCESS; `Compile Python tools` SUCCESS.
- Test log confirms `test_committed_research_model_scenarios` passed; the harness assertion requires the exact `tests=16/16 PASS; expected_counterexamples=1` output and expected tombstone-GC counterexample label.
- PR #36: OPEN / DRAFT / UNMERGED.
- Compare against main: DIVERGED, 58 commits ahead / 2 behind. Main SHA remains `51e8eeab788b79ce5ec4f18391ca0b5fb50eda2f`.
- No main or production changes.

This CI result closes the Python research-model validation gap for the current 16-scenario code at that exact head. TLA+ SANY/TLC remain NOT_RUN, and real provider atomicity, complete multi-sink closure, independent witness, anti-rollback and operational liveness remain unproven.
