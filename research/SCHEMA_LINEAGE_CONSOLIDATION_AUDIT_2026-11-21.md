# Schema Lineage Consolidation Audit — 2026-11-21

## Status

- Decision: HOLD for schema/code integration; do not merge PR #9 or #16 as-is.
- Scope: static comparison of the exact PR heads below.
- No production database was accessed or modified.
- No migration was executed.
- This document is a design gate, not a migration implementation.

## Exact source heads

| Source | Head | Meaning of schema version 4 |
|---|---|---|
| PR #43 | ea6b59c126995226315deacf57c7f1299694a71d | Human-reviewed candidate promotion table |
| PR #9 | e76c66ec2390be168e9681342cc6e1821805648a | Adaptive research sessions, query/result history and citation graph |
| PR #16 | 609a20ca071391981176ff0530445b52e809d3ec | Metadata-only mutation audit triggers |

These are three semantically different v4 definitions. A single `schema_migrations.version INTEGER PRIMARY KEY` cannot truthfully record all three as version 4. `INSERT OR IGNORE` hides the collision rather than resolving it.

## Proposed canonical numbering

Preserve the already integrated PR #43 candidate-promotion v4 and shift the PR #9 lineage forward by one:

| Canonical version | Content | Source |
|---:|---|---|
| 1–3 | Base knowledge schema, discovery candidates, adjudication proposals | Existing base |
| 4 | Human-reviewed candidate promotions | PR #43 |
| 5 | Adaptive research sessions, queries, results and citation links (PR #9 original v4) | PR #9 |
| 6 | Append-only query failure resolutions (PR #9 original v5) | PR #9 |
| 7 | Research-result → candidate → canonical-source lineage (PR #9 original v6) | PR #9 |
| 8 | Exact evidence membership/source-state snapshot per adjudication (PR #9 original v7) | PR #9 |
| 9 | Claim snapshot per adjudication (PR #9 original v8) | PR #9 |
| 10 | Complete adjudication manifest and seal (PR #9 original v9) | PR #9 |
| 11 | Transactional sync outbox, receiver inbox and receipts (PR #9 original v10) | PR #9 |
| 12 | Metadata-only mutation audit triggers (PR #16 original v4) | PR #16 |

This is a proposed target map only. Before coding, inspect every schema marker, migration assertion, test fixture, documentation reference, and runtime compatibility check for hard-coded versions 4–10. Do not perform a blind text replacement.

## Critical implementation findings

1. Both PR #43 and PR #9 currently use a full `schema.sql` snapshot through `executescript`; the inspected `init_db()` is not a sequential migration runner.
2. The snapshot's `CREATE TABLE IF NOT EXISTS` statements can create missing objects but do not reconcile a pre-existing table whose columns or constraints differ.
3. `INSERT OR IGNORE` can leave a stale description attached to a reused migration number. Therefore a passing `integrity_check` and `foreign_key_check` do not establish migration-history correctness.
4. PR #9 adds immutable evidence and adjudication snapshot/seal constraints. These must be reconciled with PR #43's current adjudication writer and candidate-promotion logic; schema-only integration is insufficient.
5. PR #16's triggers cover source_candidates, sources, claims and evidence. They omit candidate_promotions and the new research/sync tables. Decide whether that is intentional scope or whether additional event coverage is required. Do not silently claim whole-database auditing.
6. PR #16's audit checker expects a v4 migration marker. It must be updated to validate the canonical v12 marker and the exact expected trigger definitions after the version map is adopted.
7. PR #9's sender/receiver receipt boundary fix is valuable but does not provide authenticated transport, a scheduled worker, or production multi-device synchronization.

## Required migration design before implementation

- Introduce explicit, ordered, transactional migrations with stable unique identifiers; do not rely solely on a mutable full-schema snapshot as upgrade logic.
- Record a migration only after its SQL succeeds in the same transaction.
- Detect unknown, duplicate, conflicting, or unsupported migration histories and stop without modifying the database.
- Preserve a pre-migration backup and record its hash before any real user database upgrade.
- Test fresh install, base-v3 upgrade, PR #43-v4 upgrade, PR #9-v10 legacy upgrade, PR #16-v4 legacy upgrade, and mixed/ambiguous histories.
- For each fixture, compare pre/post row counts and stable primary-key sets for every existing domain table; verify foreign keys, FTS consistency, trigger definitions, indexes, and immutable-ledger constraints.
- Verify rollback leaves both schema and data unchanged after an injected failure at every migration boundary.
- Verify repeated initialization is idempotent and does not duplicate events or alter historical migration descriptions.
- Keep ambiguous legacy histories read-only until an explicit operator-reviewed reconciliation plan exists.

## Acceptance tests required

- Fresh database installs the canonical versions 1–12 exactly once.
- Each supported legacy history upgrades without loss, duplicate rows, or reinterpretation of historical migration records.
- Ambiguous histories are rejected with a nonzero result and no writes.
- PR #9's 17 synchronization tests and all existing tests pass on the final combined head.
- Restore/backup round-trip is demonstrated on disposable fixtures.
- Adjudication snapshots include the exact claim, evidence set, source metadata and source status; a resealed-but-tampered manifest is rejected.
- Concurrent source ingestion, candidate revision refresh, promotion and adjudication cannot produce a mixed-snapshot result.
- Audit triggers capture the explicitly declared table scope, including rollback semantics and `REPLACE` behavior with recursive triggers enabled.
- CI executes the complete integration contract; a fixture marked `PROPOSED_NOT_RUN` must not be reported as passed.

## Evidence boundary

Static source inspection supports the version-collision finding and the proposed mapping. It does not establish the state of any user's existing SQLite file, the success of a migration, or production recoverability. Until disposable legacy fixtures and restore tests pass, schema integration remains HOLD.
