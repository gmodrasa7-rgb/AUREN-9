# IVS-0R Sync Implementation Status — 2026-12-08

## Decision
MODIFY + HOLD. Keep the current work on a draft branch. Do not merge or deploy.

## Provenance
- Main base at branch creation: `7b3ffc08c76c626629ef1056108fc763d398afef`
- Current implementation branch: `fix/sync-claim-atomic-v2-20261208`
- PR: https://github.com/gmodrasa7-rgb/AUREN-9/pull/66
- Implementation head at this status record: `19db1ada9fe7f4e62930e5a223e8df26b0814f2d`
- Exact-head GitHub Actions run #753: SUCCESS; 33 tests passed; compile step passed.
- Main core schema remains separate; `database/schema.sql` SHA at inspection: `766cc89cabf6c55b689a02706aec8633891e6de0`.

## Implemented in the draft branch
1. `claim_batch()` begins with `BEGIN IMMEDIATE` before selecting eligible events.
2. The conditional lease UPDATE is checked; only rowcount=1 events are returned.
3. Every event receives a unique lease token.
4. A later known aggregate version is not claimed while a lower version is not ACKNOWLEDGED.
5. A new received event requires an apply callback before the receiver records an `APPLIED` receipt.
6. Sender ACK validation accepts `APPLIED`, not the former ambiguous `COMMITTED` label.
7. Regression tests cover two SQLite connections, aggregate dispatch order, missing apply callback, idempotency, quarantine, rollback, and schema initialization.

## Current main write-path audit
Exact main source blobs inspected:
- `tools/auren_kb.py`: `9badaab56fb5e3a42d006e04c6dc383672725e70`
- `tools/auren_discovery.py`: `668dc69914ccbdd290e63a897320e393be537c47`
- `tools/auren_community_discovery.py`: `acb2fb9559274ad8c25b52c9dd3fb68e34aa84ec`

Observed mutation paths without Outbox insertion:
- KB CLI: `add_source`, `add_claim`, `add_evidence`, `adjudicate`, `review_adjudication`.
- Discovery CLI: ingestion-run creation/update, source-candidate insertion, candidate accept/reject, canonical source insertion.
- Community discovery: ingestion-run creation/update and source-candidate insertion.
- `init_db()` applies only the core `database/schema.sql`; it does not execute `database/sync_schema.sql`.
Therefore the sync module is an isolated pilot, not yet wired into normal AUREN writes. SYNC-31 remains NOT_IMPLEMENTED.

## Remaining blockers
- SYNC-27: receiver-side aggregate cursor, stale/gap handling, and replay are not implemented. Sender gating only orders known earlier rows.
- SYNC-25: `APPLIED` proves the supplied callback completed in the same transaction; no independent normal-read-path `VERIFIED` stage exists.
- ACK is not bound to the current lease token; stale receipt after lease expiry/reclaim remains possible.
- SYNC-29: centralized exponential backoff, jitter, Retry-After, and max-delay policy remain incomplete.
- SYNC-31: all mutation paths need atomic outbox insertion or explicit documented exclusion.
- SYNC-32: no authenticated transport, receiver-bound identity, signed receipt, or replay defense.
- SYNC-33: no per-destination cursor, read-after-write reconciliation, partial-success repair, or restore drill.
- PR #9/#10/#11 event envelope compatibility remains unresolved.
- No live network transport, Drive integration, MCP deployment, or native ChatGPT Memory synchronization exists.

## Preserved negative results / operational correction
- Run #746: aggregate-order fixture failed because the predecessor status change was not committed.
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
- G2 Local implementation: PARTIAL; exact-head CI passed, but broader behavior remains untested.
- G3 Ordering: PARTIAL; sender-side known-version gate only.
- G4 Transport/authentication: NOT_IMPLEMENTED.
- G5 Destination reconciliation: NOT_IMPLEMENTED.
- G6 Privacy/permissions: PARTIAL design; no live enforcement.
- G7 Recovery/independent review: NOT_RUN.

Overall: MODIFY + HOLD. No automatic promotion.
