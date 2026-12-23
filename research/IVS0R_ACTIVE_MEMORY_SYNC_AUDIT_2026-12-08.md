# IVS-0R Audit: AUREN Active Memory Synchronization
Date: 2026-12-08
Repository: gmodrasa7-rgb/AUREN-9
Base: main @ d51f0e4a203d049c41e5e4df16df0cb72bd739b3
Decision: MODIFY + HOLD integration; KEEP verified local primitives; no merge or deployment.

## 0. IVS-0R canonical loop

1. RECOVER prior canonical work, failures, incomplete tasks, PRs, schema dependencies, and user constraints.
2. RESEARCH primary standards, papers, implementation patterns, and competing explanations.
3. VERIFY primary-source claims, exact repository code, CI for exact commit, independent checks, and adversarial counterexamples.
4. ANALYZE facts, direct observations, calculations, inferences, hypotheses, and unknowns separately.
5. REFINE errors, duplicate assumptions, scope drift, and optimistic completion labels.
6. IMPROVE only changes with bounded blast radius, explicit ownership, and rollback.
7. EXECUTE permitted branch-only actions; no main merge, production migration, paid service, or private-data transfer.
8. VALIDATE exact commit CI, adversarial tests, behavior, and regressions.
9. PERSIST verified findings, negative results, failures, and unresolved gates.

## 1. RECOVER: exact repository state

Observed from GitHub API on 2026-12-08:
- main HEAD: d51f0e4a203d049c41e5e4df16df0cb72bd739b3.
- main branch protection metadata: protected=false.
- PR #59 is merged (2026-12-07T11:44:10Z), merge commit cb410df5249909a83f89b3dbe9ee6e00b188add6. Its SQLite backup/restore utility exists on main.
- PR #60 is OPEN, non-draft, not merged, based directly on main. Head a8b57bba8ef99df64d3bb87d6a117c793bdaf076; clean-main integration candidate is 53 commits ahead and 0 behind main.
- PR #62 is OPEN/DRAFT and based on PR #60's integration branch; its exact head is dae9f57c7622cbe118432d71727970c9e90061b9.
- PR #9 is OPEN/DRAFT, based on main, head e76c66ec2390be168e9681342cc6e1821805648a. Compared with current main it is diverged: 102 commits ahead, 6 behind; merge base 620af350d18fb4d3b9c56804882759644bc138a2.
- PR #10 is OPEN/DRAFT, based on main, head d3b5c245c62d46406f3db208f6c2b2e7d708b012.
- PR #11 is OPEN/DRAFT, based on PR #10's branch research/global-sync-governance-2026-11-17; head 7c6e549b83450a7c2815ae14567201a3e9d89bec. It is a stacked dependency, not an independent main-ready PR.
- PRs #9, #10, #11, #59, #60, #62 had no review submissions or inline review threads at the time checked.
- PR #60 does not contain tools/auren_sync.py or the PR #9 outbox/inbox implementation. Its scope is research reliability, schema v6-v8, backup/receipts/evaluation and workflow pinning.

Historical and repository facts must not be conflated: PR #59 is merged; PR #60 and #62 are not. The main README still says hosted/synchronized database, scheduled discovery, MCP integration, and automatic ChatGPT memory synchronization are not implemented.

## 2. RESEARCH: primary technical references

- AWS Transactional Outbox: atomic database change + outbox event; consumers must be idempotent; ordering matters; rollback must not publish an event.
  https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html
- GitHub webhook security: use a secret, HTTPS, event/action validation, respond within 10 seconds, queue processing, use X-GitHub-Delivery.
  https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks
- GitHub failed delivery handling: GitHub does not automatically redeliver failed webhook deliveries; scheduled/manual recovery is required.
  https://docs.github.com/en/webhooks/using-webhooks/handling-failed-webhook-deliveries
- GitHub webhook ordering: deliveries may arrive out of order.
  https://docs.github.com/en/webhooks/testing-and-troubleshooting-webhooks/troubleshooting-webhooks
- Google Drive Changes API: getStartPageToken + changes.list; persist newStartPageToken; watch notifications do not contain the changed file details and must be followed by changes.list.
  https://developers.google.com/workspace/drive/api/guides/manage-changes
- MCP HTTP authorization: OAuth 2.1-based controls, HTTPS, resource/audience-bound token validation; token passthrough is forbidden.
  https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-11-25/basic/authorization.mdx
- SQLite WAL: WAL does not work over network filesystems; one writer at a time; all processes must be on the same host.
  https://www.sqlite.org/wal.html
- OpenAI Responses conversation state and compaction are API mechanisms for carrying/compacting API conversation context, not evidence of native ChatGPT app Memory CRUD/synchronization.
  https://developers.openai.com/api/docs/guides/conversation-state
  https://developers.openai.com/api/docs/guides/compaction
- OpenAI Agents API memory notes are a separate app/agent memory-store capability with application-managed IDs and operations; do not represent this as an API to mutate the native ChatGPT Memory UI.
  https://developers.openai.com/api/docs/guides/agents-api/sessions/memory-and-history

## 3. VERIFY: exact implementation and CI evidence

### PR #9 local outbox/inbox implementation
File: tools/auren_sync.py
Blob SHA: 319e6e2569384b33f1e4b492b570d3696664aace
Tests: tests/test_auren_sync.py, blob SHA 9b1832bd4edddfaae2cad5fcca356e1fb339b8c0

Verified implementation:
- canonical JSON + SHA-256 event payload hash;
- enqueue_event() inserts into outbox using caller-owned transaction;
- claim_batch() creates IN_FLIGHT leases and retries expired leases;
- receive_event() stores inbox + receipt atomically with optional apply callback;
- duplicate event IDs with same hash are idempotent;
- same event ID with different hash is quarantined;
- sender validates returned durable receipt before ACK;
- local sync audit checks payload/receipt consistency.

Exact CI:
- PR #9 head e76c66e...: GitHub Actions run #137 success; 40 tests passed.
- PR #10 head d3b5c24...: run #159 success; 3 tests passed.
- PR #11 head 7c6e549...: run #147 success; 15 tests passed.
- PR #60 head a8b57bb...: run #740 success; 97 tests passed.
- PR #62 head dae9f57...: run #742 success; 153 tests passed.
These results establish only that the exact CI commits passed their configured unit-test and compile steps. They do not establish end-to-end transport, cross-device synchronization, production deployment, independent review, or recovery under real external service failures.

### Adversarial code inspection findings

SYNC-26 — Concurrent claim race (confirmed by code inspection and isolated SQL reproduction):
- claim_batch() selects PENDING/RETRY_WAIT rows, then conditionally updates each row to IN_FLIGHT.
- It does not check the UPDATE cursor rowcount before appending the selected event to the returned claimed list.
- Two workers can both select the same PENDING event. The first UPDATE succeeds; the second UPDATE affects 0 rows, but the second worker still appends and returns the event as claimed.
- A local SQLite interleaving reproduced rowcount=1 for worker A and rowcount=0 for worker B while both had selected the same row. This is a reproduction of the SQL/control-flow pattern, not a full AUREN concurrency test.
- Required fix: atomic claim transaction (BEGIN IMMEDIATE or equivalent), conditional UPDATE RETURNING where supported, append only rows actually claimed, per-event lease token, and two-connection race test.

SYNC-25 — Receipt semantic ambiguity (confirmed):
- receive_event() permits apply=None and still inserts a receipt with outcome COMMITTED.
- Tests intentionally call receive_event() without apply and then retrieve/ACK the receipt.
- This proves durable inbox acceptance, not necessarily application to the canonical domain tables or availability to normal memory retrieval.
- Required fix: distinguish RECEIVED_DURABLE from APPLIED and VERIFIED, or require an apply handler for materializing events. Define the exact ACK boundary.

SYNC-27 — Aggregate ordering/version gap (confirmed in inspected function):
- Event payload includes aggregate_version, but receive_event() does not check expected previous version or reject stale/gapped versions.
- claim_batch() sorts by created_at,event_id, which does not prove per-aggregate causal order across workers/retries.
- Required fix: per-aggregate version cursor; reject/quarantine stale versions; buffer gaps; serialize per aggregate; no last-write-wins.

SYNC-28 — Event envelope incompatibility (confirmed):
- PR #9 schema v10 event uses integer schema_version, aggregate_type/id/version, payload and payload_sha256.
- PR #10/#11 global event schema uses schema_version "1.0.0", occurred_at, domain, project, epistemic_state, sync_state, data_classification, actor, payload_ref and source_ref; it does not define the same aggregate_version/payload envelope.
- PR #11 validator is deliberately limited to the JSON Schema keywords used by its own schema.
- Required fix: one canonical envelope or a versioned adapter with explicit mapping and compatibility tests. Do not merge both schemas as-is.

SYNC-29 — Retry backoff not self-enforcing (confirmed):
- defer_event() defaults available_at to utc_now() if caller omits it; exponential backoff/jitter and Retry-After parsing are not enforced by this primitive.
- Required fix: central retry policy with exponential backoff + jitter, max delay, max attempts, Retry-After support, and durable next_attempt_at.

SYNC-30 — No transport in PR #9 module (confirmed):
- Module docstring explicitly states no network delivery, cross-repository writes, or automatic promotion.
- Required fix: separately reviewed transport adapter, auth, queue/worker, timeout handling, and read-after-write receipt.

SYNC-31 — No verified complete domain event coverage (unknown):
- enqueue_event() documents that caller must include it in the domain transaction, but every AUREN mutation path has not been audited for outbox insertion.
- Required fix: enumerate all write paths (source, claim, evidence, memory, adjudication, task, correction, deletion/supersession) and test invariant: committed domain mutation iff matching outbox event, except explicit documented exclusions.

SYNC-32 — Authentication and receipt provenance (not implemented/verified):
- SHA-256 detects payload changes but does not authenticate the receiver or protect a receipt from forgery.
- Required fix: HTTPS, authenticated client identity, receiver-bound authorization, signed/MACed receipt or authenticated transport, nonce/replay controls, secret-safe logs.

SYNC-33 — Multi-destination reconciliation (not implemented/verified):
- Per-target delivery status, full read-after-write hash/version comparison, partial success handling, and repair queue have not been demonstrated.
- Required fix: per-destination cursors/receipts, periodic reconciliation, conflict quarantine, recovery ledger.

## 4. ANALYZE: facts vs inference vs unknown

FACT:
- PR #9 implements local transactional outbox/inbox primitives and has a 40-test successful CI run at its exact head.
- PR #60 is a clean-main candidate 53 commits ahead and 0 behind current main, with 97 successful CI tests.
- PR #62 builds on PR #60 and has 153 successful CI tests.
- PR #59 is merged and the backup utility is present on main.
- The main branch is not protected according to the branch metadata checked.

DIRECT OBSERVATION:
- claim_batch() appends selected rows even if its conditional UPDATE affects zero rows.
- receive_event() may write a COMMITTED receipt when apply=None.
- PR #9 and PR #10/#11 use incompatible event envelopes.

INFERENCE:
- Enabling PR #9 without race, ordering, receipt-semantics, schema-compatibility and transport fixes risks duplicate dispatch, false synchronization status, stale application, or non-interoperable events.
- PR #60 is a better integration base than the old divergent PR #9 branch because it is based directly on current main; however it does not contain the sync implementation.

UNKNOWN / NOT VERIFIED:
- Full write-path outbox coverage.
- Live multi-device network transport.
- Authenticated receipt flow.
- Google Drive write/read-back and token recovery.
- MCP deployment and permission boundary.
- Native ChatGPT Memory synchronization.
- Actual restore rehearsal from PR #59 backup on the user's active database.
- Independent reviewer reproduction of PR #60/#62.
- Production worker availability, uptime, and scheduled recovery.

## 5. REFINE: corrected claims and terminology

- A successful CI run is not end-to-end synchronization.
- An inbox receipt with apply=None is evidence of durable receipt, not necessarily materialized canonical memory.
- SHA-256 is integrity evidence, not identity authentication.
- Webhook delivery is not guaranteed ordered or automatically redelivered after failure.
- Drive watch notifications are signals; changes.list supplies the actual change records.
- OpenAI API conversation state/compaction and Agents API memory stores are distinct from native ChatGPT Memory.
- SQLite WAL is not a cross-device database sharing mechanism.
- Closed PR is not equivalent to merged; PR #59's merged=true field was checked explicitly.

## 6. IMPROVE: bounded implementation order

1. Keep main unchanged; retain PR #60 as clean-main base candidate, not yet approved.
2. Resolve PR #60/#62 review and independent migration/restore validation.
3. Extract PR #9 outbox/inbox primitives onto a new branch based on current main/accepted clean-main.
4. Add SYNC-26 concurrency-safe claims and two-connection race tests.
5. Add SYNC-25 receipt stages and prove canonical materialization.
6. Add SYNC-27 aggregate version ordering and gap recovery.
7. Reconcile PR #10/#11 event schema with PR #9 using one canonical schema and adapter tests.
8. Add SYNC-29 retry policy and dead-letter/quarantine lifecycle.
9. Audit all domain write paths for SYNC-31 atomic event coverage.
10. Add authenticated transport and receipt provenance.
11. Implement GitHub webhook + scheduled failed-delivery reconciliation.
12. Implement Google Drive changes.list polling, watch renewal, read-after-write hash verification.
13. Add MCP gateway with OAuth audience validation and least privilege.
14. Add GPT context compiler; use Responses API state/compaction for API integrations, and treat native ChatGPT Memory as a separate, not-yet-synced surface.
15. Perform fault injection, restore rehearsal, cross-target reconciliation, and independent review.

## 7. EXECUTE: actions actually performed in this audit

- Read-only GitHub inspection of main, PR metadata, changed-file lists, branch comparisons, exact commit CI runs, job summaries/logs, and review threads.
- Read exact source files: PR #9 tools/auren_sync.py and tests/test_auren_sync.py; PR #11 sync schema/validator; PR #60 schema and IVS-0R audit docs.
- Ran a minimal local SQLite interleaving to reproduce the conditional-update rowcount race described above.
- Created this report on a new branch from current main: research/ivs0r-active-sync-audit-20261208.
- No changes to main; no PR merges; no production migration; no Drive writes; no external LLM data transfer; no worker/MCP deployment.

## 8. VALIDATE: gate decision

- G1 Provenance and exact commit identity: PASS for inspected GitHub files/commits; external service runtime not assessed.
- G2 Implementation correctness: FAIL for current PR #9 claim race; PARTIAL for local idempotency/receipt primitives.
- G3 Ordering/schema compatibility: FAIL pending aggregate ordering and envelope unification.
- G4 Transport/authentication: NOT_RUN / NOT_IMPLEMENTED.
- G5 End-to-end destination reconciliation: NOT_RUN.
- G6 Privacy/permissions: PARTIAL design only; live enforcement not tested.
- G7 Recovery/independent reproduction: PARTIAL for local backup utility CI; production restore and independent review NOT_RUN.

Overall: MODIFY + HOLD.
KEEP: local outbox/inbox primitives, append-only receipts/quarantine, PR #59 backup utility, clean-main integration work as review candidates.
MODIFY: claim leasing, receipt semantics, aggregate ordering, event envelope, retry policy, event coverage, transport/authentication.
HOLD: PR #9/#10/#11 integration and all production synchronization.
KILL: blind last-write-wins, SHA-only identity trust, network-shared SQLite WAL, and any claim that native ChatGPT Memory is already synchronized.

## 9. PERSIST: unresolved work and acceptance criteria

Do not promote this report or any sync claim to VERIFIED until:
- two independent workers cannot both claim the same event;
- a receiver cannot ACK an event before the defined durable-apply boundary;
- aggregate versions are monotonic and gaps are recoverable;
- one canonical schema validates every producer and consumer;
- every domain mutation is atomically represented in the outbox or explicitly excluded;
- receiver identity and receipts are authenticated;
- GitHub/Drive destinations pass read-after-write hash/version checks;
- retries, webhook redelivery, token expiry, partial destination failure and restore are tested;
- an independent reviewer reproduces the results.

Target metrics (not measured yet): zero lost committed events, zero duplicate domain effects, zero stale overwrite, zero false VERIFIED receipts, zero unauthorized exports, 100% reconciliation coverage for configured destinations, 100% restore-test success.

## Source links
- PR #9: https://github.com/gmodrasa7-rgb/AUREN-9/pull/9
- PR #10: https://github.com/gmodrasa7-rgb/AUREN-9/pull/10
- PR #11: https://github.com/gmodrasa7-rgb/AUREN-9/pull/11
- PR #59: https://github.com/gmodrasa7-rgb/AUREN-9/pull/59
- PR #60: https://github.com/gmodrasa7-rgb/AUREN-9/pull/60
- PR #62: https://github.com/gmodrasa7-rgb/AUREN-9/pull/62
