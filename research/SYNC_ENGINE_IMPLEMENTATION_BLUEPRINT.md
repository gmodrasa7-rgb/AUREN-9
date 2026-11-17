# AUREN Cross-Domain Sync Engine — Implementation Blueprint
Date: 2026-11-17
Status: DESIGN / NOT IMPLEMENTED
Related: `GLOBAL_RESEARCH_SYNC_STANDARD.md`, `REPOSITORY_SYNC_REGISTRY_2026-11-17.md`
Schema: `../schemas/sync_event.schema.json`

## 1. Current baseline
AUREN-9 currently has a local SQLite knowledge base with sources, claims, directional evidence, memory classes, decisions, tasks, evaluations, append-only `change_events`, ingestion audit records, source candidates, and adjudication proposals. The CLI checks SQLite integrity and foreign keys. The database is local to the machine running the CLI. There is no hosted synchronized database, scheduled discovery, MCP integration, or automatic ChatGPT Memory sync.

## 2. Evidence-backed design choices
- Use a transactional outbox so a committed local state change and its outbound event are recorded atomically. This avoids the dual-write gap described by AWS Prescriptive Guidance.
- Assume at-least-once delivery, not exactly-once delivery. Consumers must deduplicate using stable event IDs/idempotency keys and apply effects transactionally.
- Include aggregate/version sequence information before relying on event ordering; deduplication alone does not guarantee order.
- Preserve retry history and a dead-letter/blocked state. A timeout after delivery may still lead to duplicate delivery.
- Do not put SQLite WAL files on network filesystems or treat a GitHub checkout as a live multi-writer SQLite database. SQLite documents that WAL requires processes on the same host and can still return SQLITE_BUSY.
- GitHub Actions must use least-privilege permissions; third-party Actions should be pinned to full commit SHAs.

## 3. Proposed logical components
1. Domain adapters — read canonical repository records; each adapter is read-only by default.
2. Normalizer — converts approved changes to the versioned event envelope; raw sources remain untouched.
3. Local outbox — durable event rows committed in the same SQLite transaction as the originating change.
4. Transport adapter — GitHub-native event artifacts/PRs initially; other destinations are separate adapters, never assumed available.
5. Inbox/deduplicator — unique event ID + payload hash; same ID/same hash is a harmless duplicate, same ID/different hash is a hard conflict.
6. Reconciler — compares source revision, destination revision, and dependency references; detects gaps and stale updates.
7. Receipt ledger — records attempted destination, exact commit/blob, timestamp, read-back hash, result, and error.
8. Repair queue — retry transient failures with bounded backoff; quarantine permanent, permission, schema, and identity conflicts for review.
9. Dependency impact graph — traverses claims, evidence, experiments, decisions, and downstream artifacts when a source changes.

## 4. Delivery state machine
`NOT_ATTEMPTED → PENDING → SUCCEEDED_UNVERIFIED → VERIFIED`
Failure branches: `FAILED`, `BLOCKED`, `CONFLICT`.
A write response alone never sets VERIFIED. VERIFIED requires a destination read-back and exact revision/hash match. A same-ID/different-hash event is CONFLICT and must never be silently overwritten.

## 5. Initial free-tier deployment sequence
### Phase A — GitHub-only, review-gated
- Store versioned event JSON documents in a dedicated private AUREN-9 path.
- Validate schema, UUID uniqueness, repository/path references, classification rules, and append-only behavior in CI.
- Use PR-based changes and human review for changes to canonical registries.
- Run scheduled reconciliation only after permissions and workflow concurrency are explicitly configured.
- Never put sensitive personal/medical/child/financial/dialogue payloads in the global event store; only safe opaque references and hashes may be considered, and only when privacy review permits.

### Phase B — Local SQLite adapter
- Add outbox/inbox migrations only after migration and backup/restore tests.
- Record event rows in the same transaction as domain mutations.
- Make retries idempotent and preserve all attempts.
- Export events as immutable JSON; never sync SQLite DB/WAL files directly through Git.

### Phase C — Additional apps
- Add Notion, Drive, Calendar, Obsidian, or Samsung Notes only after a supported connector is available, the user authorizes the scope, and read-after-write verification is demonstrated.
- Keep each app's permissions and data-classification boundary separate.
- No broad token, secret, or personal-data replication.

## 6. Required tests before enabling writes
- Duplicate delivery: same event ID and same payload hash is a no-op.
- Identifier collision: same event ID with different payload hash is quarantined.
- Crash before commit: neither business mutation nor outbox event persists.
- Crash after commit/before delivery: pending event is retried.
- Timeout after delivery/before receipt: duplicate delivery is harmless.
- Out-of-order delivery: stale aggregate versions are rejected or held.
- Partial destination failure: successful targets remain verified; failed targets remain pending/failed.
- Permission revoked / rate limit / 404: explicit BLOCKED or FAILED, never interpreted as empty.
- Destination write followed by altered read-back: verification fails.
- Dependency update: affected downstream claims are enumerated and re-reviewed.
- Sensitive payload attempt: rejected by policy and CI.

## 7. Acceptance metrics
Do not publish a single vague 'sync success' score. Track:
- event capture coverage = captured eligible changes / eligible source changes
- delivery verification coverage = verified destinations / attempted destinations
- duplicate suppression rate and ID/hash conflict count
- oldest pending event age and retry age distribution
- unresolved conflict count and time-to-resolution
- dependency traversal coverage
- recovery success rate from injected failure tests
- precision/recall only when a labelled benchmark set exists

## 8. Non-goals / safeguards
- No automatic claim truth promotion.
- No last-write-wins for research conclusions.
- No automatic merge to main or public release.
- No cloud-hosted paid database or paid connector.
- No background access to private accounts without explicit connection and scope.
- No guarantee of perpetual storage from ChatGPT Memory or chat history.

## 9. Implementation gate
This blueprint is not an implementation. Code changes begin only after selecting the first runtime/transport boundary and validating that the current free GitHub integration can safely support it. The first practical milestone is a schema validator + event fixture + CI tests, followed by an outbox migration in a separately reviewed PR.

## References
- AWS Prescriptive Guidance, Transactional outbox pattern: https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html
- Microsoft Azure Architecture Center, Idempotent Consumer: https://learn.microsoft.com/en-us/azure/architecture/patterns/idempotent-consumer
- SQLite, Write-Ahead Logging: https://sqlite.org/wal.html
- OWASP DevSecOps Guideline, Repository hardening: https://owasp.github.io/DevSecOpsGuideline/2-Process/2-2-Develop/2-2-1-Pre-commit/2-2-1-4-Repository-Hardening/
