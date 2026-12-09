# IVS-0R Sync Implementation Status — 2026-12-08

## Decision
MODIFY + HOLD. Keep the current work on a draft branch. Do not merge or deploy.

## Provenance
- Main base at branch creation: `7b3ffc08c76c626629ef1056108fc763d398afef`
- Current implementation branch: `fix/sync-claim-atomic-v2-20261208`
- PR: https://github.com/gmodrasa7-rgb/AUREN-9/pull/66
- Lease-bound ACK code: `fa46e682b78a824b0afc7c1e22eed257be26f3ec`, `4581fb176e14d1bb93513b9993d433d74498e896`, UTC normalization `648068f77889cbe1ab9c4d57164e6344bebac2eb`.
- Receiver aggregate cursor/gap handling: `2e85bb205c4ac19c4ff2af67db75bd6bf035fa18`, schema v2 `5fc4ef526ca035b1bf0ddc7e05bb0cd98420cbef`, test fixture `116f5d6fc7150c6d95e41002f6970bcf3468ca98`, envelope validation `83b5a5a347763beb38b94a0cf552d2d1f7ad8816`, malformed-envelope tests `bc18d44bc71e99f72d47ee2628060ac0845f2408`, cursor audit `d51325528442a2a029be1ac75ce7dc5dccab768b`, cursor-audit tests `e264da7f0232d4ee630e4227820fc061bd78b584`.
- SYNC-29 retry implementation: capped exponential full-jitter scheduler `b9ecc39c9074cbbcc0c29e8fcefc9a41ddddaeef`, deterministic retry tests `a06b690da0f7dcad592a2855e86463afd2b537be`, corrected timing expectation `3f9bc13b9908324f4cc348b0bcf465d509663c23`.
- SYNC-31 write-path integration: transaction-bound event/version helper `de1ab0ea08d24496621f3160127cc60af07bde61`, aggregate version schema v3 `7d9c486a225361dc72ebd89581524d1a8cebb886`, helper regression tests `700cd826c9aa74de556a93451bb8d14339926ae6`, KB mutations `fed9e7e777fee3e21dc1be3d63c0ac398ca938a0` and adjudication atomicity `ac69619680697a7dbfffec84354eb0914029a6d8`, academic discovery run/candidate paths `9fb0d4476bb65d878bef5f1f2bc0b00fb77893fd` and accept/reject `74281666a9f7856f725808c7addd11d223755fc7`, community discovery `ea74a3462cf5881d7ecf899030af54e3a0dc0ac1`, integration tests `aea33cf456ac19924ebe1a29744e86db7a3a770f` and assertion correction `d6313127029817cad58c186c0719954b6daa7082`, CI compile extension `bb6da0879625bc997988e5a91b6c0dce3bfa7712`.
- Run #781: SUCCESS; 48 tests passed.
- Run #782: SUCCESS; 48 tests passed.
- Run #783 on branch head `bb6da0879625bc997988e5a91b6c0dce3bfa7712`: SUCCESS; 48 tests passed and `tools/auren_sync.py` plus all three mutation modules passed Python compilation.
- Run #785 on branch head `42089561232f52e032b27ff685a4821e2e7db3bd`: SUCCESS; 48 tests passed and the same four Python modules compiled.
- GitHub Actions maintenance: Node 20 deprecation warnings were observed in #783–#785. Both workflows now pin `actions/checkout` v7.0.1 (`3d3c42e5aac5ba805825da76410c181273ba90b1`) and `actions/setup-python` v7.0.0 (`5fda3b95a4ea91299a34e894583c3862153e4b97`), verified Node 24. The community workflow also pins `actions/upload-artifact` v7.0.2 (`cf430e030ddbb5b0abf93d22962f4752f3646cd9`), verified Node 24. Both checkout steps disable persisted credentials. CI #787–#789 passed with 48 tests and Python compilation; no Node 20 deprecation warning appeared. The manual community-discovery workflow itself has not been run after this upgrade. Run #789 on exact branch head `80359f39b99cbab6c508a1e03ddd1689d6e8f4af`: SUCCESS; 48 tests passed; all four Python modules compiled; no Node 20 deprecation warning. Run #793 on exact branch head `fee23305aec8f5e869aadbef7903af8358f8bcc0`: SUCCESS; 48 tests passed; all four Python modules compiled after both workflow updates. ACK timestamp semantics were corrected: `acknowledged_at` now records sender receipt time; receiver `committed_at` remains in immutable receipt JSON. Run #795 passed code; #796 on exact updated test head `2470815b4278b16ed42446fb33c5b109c17b8448` passed 48 tests and compilation. Run #797 on exact branch head `7219410aa9a99537900a9f12ea797e9661a02555` passed 48 tests and all four Python module compilation steps.
- Run #769: SUCCESS; implementation code passed against existing suite.
- Run #770: FAIL; deterministic defer test expected a 2-second delay but attempt 2 correctly produced 4 seconds under exponential backoff. Test expectation corrected; failure preserved.
- Run #771 on exact code/test head `3f9bc13b9908324f4cc348b0bcf465d509663c23`: SUCCESS; 43 tests passed; Python compile step passed.
- Run #755: FAIL during transitional ACK API change; two tests used the old `get_receipt()` signature without `lease_token`. Failure preserved; follow-up #756 passed.
- Run #760: FAIL because cursor code landed before its schema table; `no such table: sync_aggregate_cursors`. Preserved.
- Run #761: FAIL because schema v2 landed before the test fixture expected migration v2 and created the cursor table. Preserved.
- Run #762–#766: SUCCESS after each dependent code/schema/test correction.
- Run #766 on exact current head `e264da7f0232d4ee630e4227820fc061bd78b584`: SUCCESS; 39 tests passed; Python compile step passed.
- Main core schema remains separate; `database/schema.sql` SHA at inspection: `766cc89cabf6c55b689a02706aec8633891e6de0`.
- Main branch currently remains `7b3ffc08c76c626629ef1056108fc763d398afef`; GitHub API reports `protected=false`. No branch protection/ruleset is configured. This remains a material guardrail gap.

## Implemented in the draft branch
1. ACK now requires the exact active lease token, IN_FLIGHT state, and unexpired lease; stale-token and expired-lease regression tests were added.
2. `claim_batch()` begins with `BEGIN IMMEDIATE` before selecting eligible events.
3. The conditional lease UPDATE is checked; only rowcount=1 events are returned.
4. Every event receives a unique lease token.
5. A later known aggregate version is not claimed while a lower version is not ACKNOWLEDGED.
6. Receiver enforces contiguous aggregate versions, quarantines gaps/stale events without issuing receipts, and accepts a retry after its predecessor is applied.
7. Receiver validates envelope field types and maintains an auditable per-aggregate cursor.
8. A new received event requires an apply callback before the receiver records an `APPLIED` receipt.
9. Sender ACK validation accepts `APPLIED`, not the former ambiguous `COMMITTED` label.
10. Retry scheduling uses capped exponential full jitter; supports RFC 9110 Retry-After delta-seconds and HTTP-date as a minimum delay; stale/expired workers cannot defer a newer lease; max-attempt exhaustion quarantines.
11. All mutation paths identified in the main write-path audit are now connected: KB source/claim/evidence/adjudication/review; academic ingestion run/candidate creation/accept/reject/source creation; community ingestion run/candidate creation. Domain writes, aggregate version increments and Outbox insertion share one SQLite transaction.
12. The new `sync_aggregate_versions` table and `enqueue_domain_event()` helper generate per-aggregate versions and full-state event payloads; all three CLI modules initialize the isolated sync schema before writes.
13. Regression tests cover two SQLite connections, aggregate dispatch order, receiver gap/replay, stale versions, malformed envelopes, cursor integrity, capped jitter, Retry-After, stale defer rejection, domain/outbox rollback, KB mutation coverage, academic discovery accept/reject, community discovery, missing apply callback, idempotency, quarantine, schema initialization, stale-lease rejection, and expired-lease rejection.

## Baseline write-path audit and branch remediation
Exact main source blobs inspected:
- `tools/auren_kb.py`: `9badaab56fb5e3a42d006e04c6dc383672725e70`
- `tools/auren_discovery.py`: `668dc69914ccbdd290e63a897320e393be537c47`
- `tools/auren_community_discovery.py`: `acb2fb9559274ad8c25b52c9dd3fb68e34aa84ec`

At the main baseline, the following paths had no Outbox insertion:
- KB CLI: `add_source`, `add_claim`, `add_evidence`, `adjudicate`, `review_adjudication`.
- Academic discovery: ingestion-run creation/update, source-candidate insertion, candidate accept/reject, canonical source insertion.
- Community discovery: ingestion-run creation/update and source-candidate insertion.

The PR branch connects all of these audited paths. The three CLI connection factories apply the isolated sync schema, and each domain mutation plus its versioned full-state Outbox event is committed in one SQLite transaction. Integration tests cover KB mutations, academic discovery accept/reject, and community discovery. Core `database/schema.sql` is unchanged.
SYNC-31 is IMPLEMENTED for these three audited modules. A repository-wide inventory of the complete tracked tree at main `7b3ffc08c76c626629ef1056108fc763d398afef` found 10 Python/SQL files: the three mutation modules, the read/backup-only `auren_backup.py`, and test-only fixtures. The community workflow invokes the already-instrumented community discovery CLI. No other independent production domain writer was found in the tracked tree. Repository-wide writer inventory: PASS within this inspected tree; untracked/local scripts are outside scope.

## Remaining blockers
- SYNC-27 PARTIAL: receiver-side contiguous aggregate cursor, stale/gap quarantine and manual redelivery after predecessor application are implemented. Automatic retry scheduling, gap replay worker, and snapshot/bootstrap for aggregates beginning above version 1 are not implemented. Sender gating only orders known earlier rows.
- SYNC-25: `APPLIED` proves the supplied callback completed in the same transaction; no independent normal-read-path `VERIFIED` stage exists.
- Lease-bound ACK is now implemented in the draft branch: the receipt envelope echoes the token from the current delivery attempt; sender ACK requires exact token equality, IN_FLIGHT state, and an unexpired lease in the conditional UPDATE. Expired or reclaimed-lease receipts are rejected. Duplicate ACK with the same receipt remains idempotent.
- The receiver's durable APPLIED receipt remains immutable and is not rewritten on redelivery; the current delivery token is attached only to the response envelope. This prevents a stale attempt from ACKing a newer lease without coupling durable apply state to sender lease lifecycle.
- This token check is a concurrency/fencing guard, not cryptographic authentication. SYNC-32 still requires authenticated transport, receiver identity binding, signed/MACed receipt, and replay defense.
- SYNC-29 PARTIAL: deterministic capped exponential full-jitter scheduling and Retry-After parsing are implemented; automatic transport worker integration and retry quota/circuit-breaker policy remain absent.
- SYNC-31: IMPLEMENTED for all production write paths found in the complete tracked Python/SQL tree; test-only SQL and backup/restore utilities are not domain writers.
- SYNC-32: no authenticated transport, receiver-bound identity, signed receipt, or replay defense.
- SYNC-33: no per-destination cursor, read-after-write reconciliation, partial-success repair, or restore drill.
- PR #9/#10/#11 use a different event contract from this local Outbox envelope and are not interchangeable:
  - PR #9 local outbox uses integer `schema_version` and `aggregate_version`, inline `payload`, string `source_ref`, and `payload_sha256`.
  - PR #10 global governance schema uses string `schema_version="1.0.0"`, `occurred_at`, `domain`, `project`, repository/path/commit metadata, enum-governed epistemic/sync/classification states, an array `source_ref`, and `payload_ref`.
  - PR #11 validates the PR #10 schema subset; it does not convert or validate the local PR #66 envelope.
  - Event type vocabularies and ID formats also differ. A mapping/adapter and cross-schema contract tests are required; no silent coercion is allowed.
  - PR #9/#10 are based on old main `620af350d18fb4d3b9c56804882759644bc138a2`; PR #11 is stacked on PR #10. All three remain open drafts and need rebase/revalidation against current main before merge.
- No live network transport, Drive integration, MCP deployment, or native ChatGPT Memory synchronization exists.
- Existing pre-instrumentation database records have not been backfilled into the Outbox.
- One event can currently be assigned to only one destination. Multi-destination delivery is not supported.

## Preserved negative results / operational correction
- Run #746: aggregate-order fixture failed because the predecessor status change was not committed.
- Run #755: lease-bound ACK implementation commit was tested before test callers were updated to pass `lease_token`; two transitional TypeErrors occurred. Follow-up #756 passed.
- Run #760: receiver cursor code was tested before its schema table existed; `no such table: sync_aggregate_cursors`. Follow-up schema/test updates were made; #762–#766 passed.
- Run #761: schema v2 was tested against the old fixture migration expectation (expected 1, actual 2); corrected in the next fixture commit. Both failures are retained as sequencing defects.
- Run #747: a test-file update reached main without its module and caused import failure. The file was deleted from main.
- Run #749: the first clean-base copy retained the same missing fixture commit.
- Current main tree comparison against pre-incident main commit `d51f0e4a203d049c41e5e4df16df0cb72bd739b3` reports zero changed files. Two corrective commits remain in history; no force rewrite was performed.
- PR #65 was closed as superseded. PR #66 remains OPEN / DRAFT / UNMERGED.
- No production migration, merge, external private-data transfer, Drive write, or MCP deployment occurred.

## Research basis
- SQLite transaction semantics: https://www.sqlite.org/lang_transaction.html
- AWS Transactional Outbox: https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html
- MCP authorization specification: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-11-25/basic/authorization.mdx

## Gate
- G1 Provenance: PASS for cited GitHub blobs/commits.
- G2 Local implementation: PARTIAL; exact-head CI and CLI integration tests pass; live transport, large-scale concurrency, and full recovery behavior remain untested.
- G3 Ordering: PARTIAL; sender-side known-version gate plus receiver contiguous cursor/gap quarantine; automatic replay/bootstrap still absent.
- G4 Transport/authentication: NOT_IMPLEMENTED; no transport, authenticated peer identity, MAC/signature, or replay protection.
- G5 Destination reconciliation: NOT_IMPLEMENTED; no destination read-back verification, per-destination cursor, or repair workflow.
- G8 Multi-destination delivery: NOT_IMPLEMENTED; current outbox is single-target.
- G6 Privacy/permissions: PARTIAL design; no live enforcement.
- G7 Recovery/independent review: NOT_RUN.

Overall: MODIFY + HOLD. No automatic promotion.


## SYNC-34 bounded implementation update — 2026-12-08

### Implemented in draft branch; not yet promoted
- Added additive schema table `sync_outbox_deliveries(event_id,target_id,...)` with independent status, attempts, availability, lease token/expiry, ACK time, receipt JSON/hash and error fields.
- Added `register_event_targets()`: explicitly registers the target set inside the caller's event transaction; repeated registration is idempotent.
- Added `claim_target_batch()`: target-scoped lease expiry, claim token, attempts and aggregate ordering. One target's state is not consulted as another target's delivery state.
- Added `acknowledge_target()`: target identity, payload hash, APPLIED receipt, current lease token and unexpired lease required; duplicate identical ACK is idempotent.
- Added `defer_target_event()`: target-scoped retry/quarantine using the existing capped exponential full-jitter and Retry-After scheduler.
- Added `verify_target_deliveries()`: checks event references, lease-state consistency and receipt hashes/identity.
- Added four regression tests for independent ACK, independent retry, per-target aggregate ordering and stale-lease ACK rejection.
- Core `database/schema.sql` remains unchanged. Existing single-target APIs and columns remain for compatibility.

### Validation boundary
- Commits: source `4a6172ae3d55d06d7fa4373a08ddbc9629fae87a`; additive schema `d45bb406d234a2c908b85deb0f1c04fdab5a6f19`; tests `5ea06559b70acfd8edbf973d53071fb28c2ba7a8`.
- Current compare: branch is 60 commits ahead of main, 0 behind; base remains `7b3ffc08c76c626629ef1056108fc763d398afef`.
- GitHub Actions lookup for the exact test commit `5ea06559b70acfd8edbf973d53071fb28c2ba7a8` returned no workflow run at inspection time. Therefore the four new tests are NOT_RUN by CI; syntax/runtime correctness is not yet established.
- The tests use an in-memory fixture table matching the new schema shape; the migration runner applying schema version 4 has not yet been independently exercised.
- The new per-target API is not yet wired into a live dispatcher or all production mutation paths. Target registration must be performed atomically when the destination set is known. Legacy `claim_batch()/acknowledge()/defer_event()` still operate on the old event-global delivery fields.
- No real network delivery, multi-device run, authenticated transport, signed receipt, snapshot/bootstrap, or production DB migration occurred.

### Decision
SYNC-34 = PARTIAL / HOLD. The per-target ledger primitives and test cases are committed to the draft branch, but do not claim multi-target synchronization is operational until exact-head CI passes, migration upgrade/rollback is tested, event fan-out registration is integrated, and end-to-end two-target fault-injection passes.

### Audit correction
A preliminary concern that `receive_event()` might accept a first aggregate event above version 1 was rechecked against the actual source. The code sets an absent cursor to version 0 and rejects any incoming version other than 1 as a gap. The concern is withdrawn; no defect is recorded for that path.


### Exact-head CI outcome after SYNC-34
- Run #802 on the prior branch head failed: all four new target-ledger tests passed, but the pre-existing schema migration test still expected version 3 after schema version 4 was added. Failure preserved as a migration-fixture synchronization defect.
- Corrected the migration test to expect version 4 and require `sync_outbox_deliveries` in the migrated table set.
- Run #803 (GitHub Actions run ID `48044569522`) on exact corrected test commit `f990640a87ecbb50befd1c818a12b6bba901d84f`: SUCCESS; 52 tests passed; Python compile step passed.
- This validates the isolated unit/integration test suite and syntax at that exact commit. It does not validate an actual production dispatcher, remote transport, snapshot/bootstrap, schema rollback, or multi-device recovery.


## Current exact-head status — supersedes earlier stale status statements

Inspection timestamp: 2026-12-08. This section is authoritative over earlier status paragraphs in this document where they conflict.

- PR #66 head: `9aa1f454588689e9bb09149bb8f03761b06e45e8`.
- Compare against main: 63 commits ahead, 0 behind; main base remains `7b3ffc08c76c626629ef1056108fc763d398afef`.
- Exact-head GitHub Actions run ID `48044674666`: SUCCESS. The workflow result corresponds to the PR #66 head inspected in this audit. The status record reports 52 tests passing; retain the workflow run as the authoritative CI evidence.
- SYNC-34 per-target delivery ledger primitives are present in the draft branch: target-scoped registration, claiming, ACK, defer/retry and verification functions, plus four regression tests. Therefore older statements that the branch has only single-target delivery or that the per-target ledger is wholly NOT_IMPLEMENTED are superseded.
- SYNC-34 remains PARTIAL / HOLD: target registration is not yet wired into a live dispatcher and all production fan-out paths; no real network delivery or two-device end-to-end run was evidenced.
- Still NOT_IMPLEMENTED / NOT_RUN: snapshot/bootstrap, automatic gap replay worker, read-after-write VERIFIED stage, authenticated transport, receiver identity binding, signed/MACed receipts, replay defense, destination read-back reconciliation, partial-success repair and production restore drill.
- Schema version 4 is present in the draft branch and the migration test was corrected to expect v4 and the `sync_outbox_deliveries` table. The test suite passing does not establish production upgrade/rollback safety; a copied-database migration and rollback drill remains NOT_RUN.
- PR #9/#10/#11 event-contract incompatibility remains unresolved; explicit adapter and cross-schema contract tests are required.
- No production database migration, merge, deployment, Drive write, MCP deployment or external private-data transfer occurred.

### Status correction ledger
- Superseded: “One event can currently be assigned to only one destination” — per-target ledger primitives now exist; live fan-out remains incomplete.
- Superseded: “G8 Multi-destination delivery: NOT_IMPLEMENTED” — change to PARTIAL / HOLD.
- Superseded: “Current compare: 60 commits ahead” — exact current compare is 63 ahead / 0 behind.
- Retained: “No real network delivery, multi-device run, authenticated transport, signed receipt, snapshot/bootstrap, or production DB migration occurred.”
- Retained: all historical failed runs and sequencing defects; no failure is deleted or reclassified as success.


## Follow-up implementation and CI — 2026-12-08

- Added `research/COMMUNITY_REMEDIATION_IMPLEMENTATION_PLAN_2026-12-08.md` (commit `1ab780d9662d5ec96b25bb2009d13511086885df`). It records new benchmark/security evidence and maps it to AUREN gates without adding paid runtime dependencies.
- Corrected the misleading `database/sync_schema.sql` header from “Schema v10” to “Sync schema v4” (commit `663d9985b6622dc411c0a43ed7265a0f60ac7343`). Migration records and existing tests already identify the isolated extension as v4; no migration number or schema object was changed by this correction.
- Added `test_sync_schema_is_additive_and_idempotent_over_core_v3` to `tests/test_auren_sync.py` (commit `27eb4b58460f5145dae1f824fc2aba1e35db5c2d`). It applies core schema v3, applies isolated sync schema v4 twice, and checks that core migration version/tables remain unchanged, sync migration remains v4, and SQLite integrity/FK checks pass.
- GitHub Actions run `48046221359` on exact commit `27eb4b58460f5145dae1f824fc2aba1e35db5c2d`: SUCCESS. The run executed 53 tests in 2.027 seconds; Python compilation passed. Job log is available at https://github.com/gmodrasa7-rgb/AUREN-9/actions/runs/48046221359/job/147407967777.
- This test proves fresh in-memory additive/idempotent schema application only. It does NOT prove upgrade/rollback against a real user database, backup restoration, dispatcher fan-out, snapshot/bootstrap, network delivery, or multi-device recovery.
- PR #66 remains DRAFT / OPEN / UNMERGED. Branch comparison at the time of this follow-up: 67 commits ahead, 0 behind main. No merge, deployment, Drive write, MCP deployment, or private-data transfer occurred.
- Branch-protection API read returned 403 `Resource not accessible by integration`; current branch protection cannot be independently reverified through this connection. The PR body records a prior `protected=false` observation; treat it as a prior report, not a fresh check.

### Updated decision
- Schema comment correction: IMPLEMENTED.
- Additive/idempotent schema regression test: TESTED at exact SHA above.
- Per-target dispatcher, snapshot/bootstrap, automatic gap replay, authenticated transport, destination reconciliation, real-database migration/rollback, independent review and restore drill: NOT_IMPLEMENTED / NOT_RUN.
- Overall: MODIFY + HOLD. Do not merge or deploy.


## Follow-up: fan-out isolation and snapshot bootstrap — 2026-12-08

### Changes
- `tools/auren_sync.py` commit `9fe2ce25998f3c1e650ab1595c2c943ca414ceaf`: legacy single-target `claim_batch()` now excludes any event already registered in `sync_outbox_deliveries`. This prevents the legacy queue from stealing a fan-out event and bypassing independent per-target state.
- `tools/auren_sync.py` also accepts optional `target_ids` in `enqueue_domain_event()`; when supplied, domain event creation and per-target registration occur in the caller's same active SQLite transaction.
- `tests/test_auren_sync.py` commits `f15d07c0df77c10f6c526a8699bbf59073354545` and `d9422716caba97ea08700d6a8f8977a36998e244`: test legacy-queue exclusion, sibling-target isolation, and atomic domain-event + target registration. The first test attempt failed because a sqlite3 connection context manager does not start a transaction without a write; the fixture was corrected to issue explicit `BEGIN IMMEDIATE`. The failed run remains preserved.
- Added `tools/auren_snapshot.py` (commit `02799ae9424fef3d9da70aa669055f1e8f6e1ca7`) and `tests/test_auren_snapshot.py` (commit `e65e1abd3497b8506d045c08db753b0261261ad3`). It creates a consistent local SQLite backup and manifest containing source DB ID, SHA-256, schema versions, row counts, aggregate version map and receiver cursors; verifies byte hash plus SQLite integrity/FK checks; imports atomically into a new receiver path and refuses to overwrite an existing receiver.
- Exact latest code/test commit `d9422716caba97ea08700d6a8f8977a36998e244`: GitHub Actions run `48046783175` SUCCESS; 59 tests passed in 1.176 seconds; Python compilation passed. Log: https://github.com/gmodrasa7-rgb/AUREN-9/actions/runs/48046783175 (canonical run: https://github.com/gmodrasa7-rgb/AUREN-9/actions/runs/48046783175).
- Latest code/test head `d9422716caba97ea08700d6a8f8977a36998e244`: run `48046783175` SUCCESS, 59 tests passed in 1.176 seconds; Python compilation passed.
- Status ledger commit `b8437db6d2fa1bfa894e73895b261f102a6956a2`: exact-head run `48046914813` SUCCESS, 59 tests passed in 1.937 seconds; Python compilation passed.
- Branch comparison at the time of this status update: 74 commits ahead, 0 behind main.

### Exact scope limits
- Snapshot/bootstrap is now IMPLEMENTED + TESTED for local SQLite file creation, manifest verification, and atomic import to a new receiver DB. It does not provide authenticated remote transfer, manifest signatures, active-database replacement, automatic post-bootstrap gap replay, or multi-device verification.
- Multi-target dispatch is PARTIAL: atomic registration and legacy queue isolation are tested; no network sender/worker loop, live transport, authenticated receiver identity, destination read-back verification, or partial-success repair exists.
- Receiver APPLIED transaction and duplicate handling are covered by unit tests; hard process-kill crash-window testing and independent recovery reproduction remain NOT_RUN.
- Migration/rollback against a copied real user DB remains NOT_RUN. The existing schema test is in-memory; do not run migration against user production data.
- PR #9/#10/#11 were inspected. PR #9 distinguishes sender-stored receipt evidence from receiver-local receipt state; PR #10 defines the global lifecycle/event envelope; PR #11 implements a limited dependency-free validator. An explicit adapter plus cross-schema compatibility tests remain required.
- Community collector still leaves Discourse disabled; Discord is not integrated. No private channel access or bot credentials were used.

### Current status supersedes older statements above
- Snapshot/bootstrap local primitive: IMPLEMENTED + TESTED.
- Multi-target registration/queue isolation: IMPLEMENTED + TESTED (local SQLite only).
- End-to-end multi-target dispatch/network: NOT_IMPLEMENTED.
- Authenticated transport and destination verification: NOT_IMPLEMENTED.
- Overall decision: MODIFY + HOLD; PR remains DRAFT / UNMERGED; no merge or deployment.


### Snapshot publication hardening follow-up
- Commit `6381c0544e952559729d6919954ae0c8fec0819b` changes snapshot and receiver publication to same-directory hard-link creation, which fails rather than overwriting a destination created in a race; it then removes the temporary name and fsyncs the parent directory on non-Windows systems.
- Exact code SHA `6381c0544e952559729d6919954ae0c8fec0819b`: Actions run `48047137319` SUCCESS; 59 tests passed in 1.105 seconds; Python compilation passed.
- This improves local file publication durability and no-overwrite behavior; it does not prove crash consistency under power loss, filesystem corruption, or network filesystems.


## Follow-up audit — 2026-12-08 (latest branch work)

Latest branch head at this audit: `92d0e4eb388c892142c5771e226325bd2cf3ed71`.

### New local recovery primitive
- `tools/auren_sync.py`: `replay_quarantined_gaps()` reads immutable receiver GAP quarantine rows, checks the stored event digest, fetches missing predecessors through a caller-supplied callback, validates aggregate identity and version, then calls `receive_event()` for each predecessor and the quarantined event.
- Each event application retains the existing receiver transaction boundary: inbox row, domain effect, APPLIED receipt, and aggregate cursor advance.
- The replay loop is bounded by `max_events`. Missing predecessors return BLOCKED; a reached bound returns LIMIT_REACHED and can be resumed in a later call. Quarantine evidence is not deleted.
- Regression cases added: ordered replay, missing predecessor, wrong aggregate rejection, tampered predecessor digest rejection, and resumable event limit.
- This is a local orchestration primitive only. It is not a scheduler/worker, sender-side history API, network transport, or post-bootstrap automatic repair service.

### CI workflow correction
- `.github/workflows/tests.yml` now includes `fix/**` in push branch filters, in addition to `main`.
- Python compilation list now includes `tools/auren_snapshot.py`.
- The latest commits currently have no Actions run returned by the GitHub Actions run lookup and no combined commit status. Do NOT infer that tests passed. The latest new tests remain NOT_VERIFIED_BY_CI.
- The last known successful exact-head CI remains commit `8abd1c9a61e3d7f2f1a748312d36e6fe0e64bf4f`, run `48047212597`, 59 tests, 1.245 seconds. This does not validate commits after it.

### Exact new commits
- Replay implementation: `27a87696255dc296453844b22f08d715ff93dd3a`.
- Initial replay tests: `ebd260aea5cfadc41693c2c6883e3a7bcb63230f`.
- Plan update: `fcdf90072dbe675c7b3b377c300a80d860e30ee7`.
- CI workflow update: `0fbc2824bc06b8e4b1bb91c841f355a925d11247`.
- Adversarial/recovery tests: `92d0e4eb388c892142c5771e226325bd2cf3ed71`.

### Decision
C03 = PARTIAL (local bounded primitive implemented; worker, sender integration, bootstrap cursor repair, crash-window tests and exact-head CI absent).
Overall = MODIFY + HOLD. PR #66 remains DRAFT / OPEN / UNMERGED. No main merge, deployment, production DB change, external transfer, or paid service.


## Exact-head CI result — 2026-12-08 11:50 UTC

- Tested commit: `42036619e904489e7fd4d812af30762cd8f9b336`.
- GitHub Actions run: [#48053667100](https://github.com/gmodrasa7-rgb/AUREN-9/actions/runs/48053667100).
- Conclusion: SUCCESS.
- Unit tests: **64 passed**, 1.435 seconds.
- Python compilation: SUCCESS for `auren_sync.py`, `auren_snapshot.py`, `auren_kb.py`, `auren_discovery.py`, and `auren_community_discovery.py`.
- New replay regression tests all passed: ordered predecessor replay, missing predecessor blocking, wrong aggregate rejection, tampered digest rejection, and bounded resumable replay.
- CI scope remains unit tests and compilation. It does not prove network delivery, worker scheduling, real database migration/restore, two-device crash recovery, authentication, or independent review.


## Global event contract adapter — 2026-12-08

- Added the PR #10 global event JSON Schema and PR #11 dependency-free validator to this isolated remediation branch.
- Added `tools/auren_sync_contract.py`: explicit conversion from the local AUREN envelope to global schema v1.0.0. It verifies the local payload digest, canonicalizes the local `evt_<32 hex>` identifier to UUID, requires explicit domain/project/actor/classification/epistemic/sync-state/payload-location inputs, requires an explicit event-type map, and requires explicit source-reference kind when a source reference exists.
- No event semantics, timestamps, classifications, repository payload paths, or source kinds are silently inferred. Missing/ambiguous inputs fail closed. Global schema validation runs before returning an envelope.
- Added five contract-adapter regression tests covering valid conversion, unknown event mapping, missing occurrence time, missing source-reference kind, and VERIFIED-without-PASS rejection.
- Exact code/test commit: `c3631ab7a4281c108a6d9fe5a34a86cc89b4cdf3`; GitHub Actions run #835 / ID `48054631512`: SUCCESS; 69 tests passed in 1.296s.
- Follow-up CI configuration commit: `1f7f4eebbe24989ab2b0ae00dc9e180fdacf7d77` adds both new Python modules to the compile step. Exact-head CI run #837 / ID `48054795087` was IN_PROGRESS at the time of this update.
- Scope: adapter is an opt-in conversion function; no automatic cross-repository dispatch, no network transport, no external writes, and no global event promotion. Mapping coverage remains caller-supplied and must be reviewed for each domain.
- PR #66 remains DRAFT / OPEN / UNMERGED. Main remains unchanged.


## Authorization guard primitive — 2026-12-08

- Added `tools/auren_authorization.py` with a closed capability allowlist; unknown actions fail closed.
- Privileged actions require an opaque one-use approval token bound to exact actor, action, resource, canonical parameter digest and expiry (maximum 10 minutes).
- Token hashes only are stored. Issuance and consumption audit events are append-only. Consumption uses `BEGIN IMMEDIATE` and a conditional ACTIVE-to-CONSUMED transition to prevent replay/concurrent reuse.
- Added eight tests: allowlist denial, approval required, exact-scope success, actor/action/resource/parameter mismatch, expiry, one-time replay rejection, append-only audit, and route-independent guard behavior.
- A test review caught that approval issuance needed its own transaction boundary; corrected to atomically write approval + audit and reject an already-active caller transaction. The corrected exact-head run passed.
- Exact head: `c3dd3b344b974e6a0b18b44ec0b63d49a132aa12`; Actions run #844 / ID `48055386368`: SUCCESS; **77 tests passed** in 2.807s; Python compile step passed for the adapter, validator and authorization guard.
- C05 remains PARTIAL / NOT DEPLOYED: no CLI/API/worker/MCP handlers are wired to this guard. The module does not authenticate the human approver; token issuance must remain behind a trusted authenticated approval interface. No actual privileged route is claimed protected.
- Global event adapter remains opt-in; no live sender/worker or external propagation.
- PR #66 remains DRAFT / OPEN / UNMERGED; main unchanged.


## Bounded local target dispatcher — 2026-12-08

- Added `dispatch_target_once()` to run a bounded local sender/receiver pass for one destination: target-scoped claim, receiver transactional apply, durable receipt retrieval, sender target ACK, and retry scheduling on receiver error or non-APPLIED result.
- Lost-ACK recovery is supported by re-delivery through receiver deduplication and the current attempt's lease token. Partial fan-out destinations advance independently.
- Added three tests: successful apply/receipt/ACK, receiver apply failure→RETRY_WAIT without receipt, and independent two-target progress.
- Exact head `10bdf9f3fe041240431fed8b27d14a011aeca40e`; Actions run #849 / ID `48055815217`: SUCCESS; **80 tests passed** in 0.487s; Python compile step passed.
- Scope boundary: injected SQLite connections and callback only. This is not network transport, background scheduling, remote identity authentication, sender-side history service, or automated bootstrap repair. C01 remains PARTIAL.
- Main unchanged; PR #66 remains DRAFT / OPEN / UNMERGED.


## Hard process-crash recovery tests — 2026-12-08

- Added subprocess crash tests using separate on-disk SQLite sender/receiver files.
- Crash during the receiver apply callback (after effect statement but before transaction commit) exits the process abruptly; reopening confirms inbox, domain effect, APPLIED receipt and aggregate cursor all rolled back, and SQLite integrity remains OK.
- Crash after receiver commit but before sender ACK leaves the sender lease IN_FLIGHT while receiver effect + receipt are durable. After lease expiry, the local dispatcher redelivers; receiver deduplication returns DUPLICATE and the sender ACKs with the new lease token. Domain effect count remains exactly one.
- Exact code/test SHA `fc56ccccc5ddcfb035db7266bc84bb0b5edc9237`; Actions run #853 / ID `48056150671`: SUCCESS; **82 tests passed** in 1.348s.
- This validates two explicit local SQLite process-death windows. It does not prove power-loss durability, filesystem/network-FS behavior, real user DB migration/rollback, or remote transport recovery.


## Backup-first migration and rollback harness — 2026-12-08

- Added `tools/auren_migrate.py`: explicit local migration command, refuses missing DB / same source-backup path / existing backup, takes a SQLite online backup before applying idempotent core+sync schema scripts, validates integrity and foreign keys, retains backup on success.
- On any migration or validation exception, closes the target and restores the pre-migration SQLite backup. No implicit migration at import or startup.
- Three isolated tests cover: v3 core DB → sync schema v4 with existing claim data preserved; injected post-migration failure restores the pre-migration schema/data; existing backup is never overwritten.
- Exact code/test/workflow head `87812101abf566841981c692d47a3d0c6dfbe1ed`; Actions run #860 / ID `48056841231`: SUCCESS; **85 tests passed** in 1.679s; `py_compile` passed including migration tool.
- This is a disposable test DB harness only. No user data directory, actual device DB, cloud Drive, or production DB was opened or migrated. WAL sidecar/power-loss and cross-filesystem recovery remain outside this test.

## Execution posture update

- Development status: ACTIVE. Do not globally freeze research or implementation.
- Safety gates apply only to live irreversible/high-impact effects: production DB writes/migrations, external publication/export, connector writes, privileged process execution, merge/deployment.
- Continue local implementation, isolated tests, evidence collection, review, and documentation without waiting for those production gates.
