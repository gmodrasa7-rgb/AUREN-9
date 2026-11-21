# Sequential SQLite Migration Engine — Research and Design Gate
Date: 2026-11-21

## Status

- Classification: INVESTIGATION_COMPLETE / DESIGN_ONLY / IMPLEMENTATION_HOLD
- Scope: PR #43 integration head `96e5af2b071b06daff024ffc842d89052920e28b`, PR #9 head `e76c66ec2390be168e9681342cc6e1821805648a`, PR #16 head `609a20ca071391981176ff0530445b52e809d3ec`.
- PR #43 is OPEN / DRAFT / UNMERGED. Its latest inspected head has a successful Actions run (run ID `44897779879`, run #276).
- No live user database was accessed. No migration, backup, restore, or production write was performed.
- This document supersedes the earlier proposed migration numbering in the application ledger where the two conflict. It does not implement a migration engine.

## 1. Verified schema-lineage facts

The exact inspected schema files define three different changes under integer version 4:

| Source | Exact inspected head | Meaning of original v4 |
|---|---|---|
| PR #43 integration branch | `96e5af2b071b06daff024ffc842d89052920e28b` | Human-reviewed candidate-to-source promotion with revision tracking |
| PR #9 | `e76c66ec2390be168e9681342cc6e1821805648a` | Adaptive research sessions, query/result history and citation links |
| PR #16 | `609a20ca071391981176ff0530445b52e809d3ec` | Metadata-only audit triggers for core evidence tables |

PR #9's schema records:
- v4: adaptive research sessions, queries, results and citation links
- v5: append-only query-failure resolutions
- v6: research-result → candidate → canonical-source lineage
- v7: exact evidence membership/direction/source-state snapshots for adjudications
- v8: claim snapshots for adjudications
- v9: adjudication manifest/seal and mutation guards
- v10: sync outbox, inbox, receipts and quarantine

PR #43 already contains candidate promotion as v4. Therefore the compatible *proposed* canonical sequence, if all PR #9 and #16 functionality is accepted after full dependency review, is:

| Canonical version | Proposed content |
|---:|---|
| 1–3 | Existing base knowledge/discovery/adjudication schema |
| 4 | PR #43 candidate promotion |
| 5–11 | PR #9 original v4–v10, shifted forward by one |
| 12 | PR #16 original v4 audit-trigger feature |

This map is a candidate only. It is not permission to import either PR, and not proof that every SQL object or runtime behavior is compatible. The earlier application-ledger proposal that placed PR #9 at v4–v10 and candidate promotion at v11 conflicts with the actual PR #43 integrated branch and is superseded by this correction. Preserve the earlier text as historical decision history; do not silently erase it.

## 2. Critical transaction finding: current initializer is not proven atomic

At the inspected PR #43 head:

- `init_db()` calls `con.executescript(SCHEMA.read_text(...))`.
- The checked-in `database/schema.sql` does not open and close one explicit transaction around the full script.
- Python 3.11's official `sqlite3.Connection.executescript()` documentation says a pending transaction is implicitly committed before the script and that no other implicit transaction control is performed; transaction control must be included in the script.
- Consequently, the current full-snapshot initializer must not be described as an all-or-nothing migration. A statement failure can leave earlier schema/data statements committed when no explicit transaction encloses the script.

A local failure-injection reproduction was run against Python 3.13.5:
- Without an explicit transaction, a script that created two tables and inserted a row before an intentionally invalid statement raised `OperationalError`, but both tables and the inserted row remained.
- With an explicit `BEGIN IMMEDIATE` inside the script, the same error left the transaction open and the changes visible on that connection until the caller explicitly rolled back.
- This is a focused runtime reproduction, not a run against the user's DB and not a Python 3.11 CI reproduction. Python 3.11's official documentation independently confirms the relevant `executescript()` transaction behavior.

References:
- Python 3.11 sqlite3 transaction / executescript behavior: https://docs.python.org/3.11/library/sqlite3.html
- SQLite transaction and rollback behavior: https://www.sqlite.org/lang_transaction.html
- SQLite transactional guarantees and crash atomicity: https://www.sqlite.org/transactional.html

## 3. Additional implementation gaps

### 3.1 Migration preflight checks labels, not the full schema contract

PR #43's `_preflight_schema_history()` checks:
- presence of `schema_migrations`
- non-empty history
- supported integer versions
- contiguous version numbers
- exact known descriptions for v1–v4

It does not prove that the actual tables, columns, constraints, indexes, triggers, views, FTS5 virtual table, or migration-specific data invariants match the claimed version. A database with a matching description but missing or altered objects may pass the history check. `CREATE TABLE IF NOT EXISTS` will not repair a pre-existing table with a different definition.

### 3.2 Foreign-key mode is connection state and has transaction ordering constraints

SQLite documents that `PRAGMA foreign_keys=ON/OFF` is a no-op inside an active transaction or savepoint. It must be configured and verified before beginning a migration transaction. Any table-rebuild migration that needs foreign-key enforcement disabled must follow SQLite's documented order: capture original setting; disable outside the transaction; verify it is off; begin transaction; create replacement table; copy data; drop old table; rename replacement; recreate dependent indexes/triggers/views; run `foreign_key_check`; commit; restore and verify the original enforcement setting. Failure handling must roll back and restore the connection setting in a `finally` path.

References:
- https://www.sqlite.org/pragma.html
- https://www.sqlite.org/lang_altertable.html

### 3.3 SQLite table rebuilds need full object preservation

SQLite supports a limited set of direct `ALTER TABLE` operations. For other changes, its documented safe pattern creates a new table, copies data, drops the old table, and renames the new table. Renaming the old table first can damage references in views, triggers and foreign keys.

Alembic's SQLite batch-migration documentation independently describes the move-and-copy approach and warns about constraint edge cases, including unnamed CHECK constraints and foreign-key handling. A dependency-free AUREN migration engine must explicitly preserve and test all relevant constraints, indexes, triggers and views rather than assume a generic table copy is sufficient.

References:
- https://www.sqlite.org/lang_altertable.html
- https://alembic.sqlalchemy.org/en/latest/batch.html

### 3.4 Backup must use a SQLite-consistent mechanism

Do not rely on a raw file copy while the DB may be live or in WAL mode. SQLite's Online Backup API is designed to create a consistent database copy while handling concurrent access more safely than an uncoordinated file copy. Python's sqlite3 connection exposes the SQLite backup facility. A migration backup is not accepted until the backup itself can be reopened, checked, and restored into a disposable target.

References:
- https://sqlite.org/backup.html
- https://docs.python.org/3.11/library/sqlite3.html

### 3.5 PR #16 audit scope remains partial

PR #16's 12 mutation-capture triggers cover INSERT/UPDATE/DELETE for:
- source_candidates
- sources
- claims
- evidence

It does not automatically cover candidate_promotions, memory_items, decisions, tasks, evaluations, ingestion_runs, PR #9 research tables, or PR #9 sync tables. Its own notes also identify the connection-local `recursive_triggers` requirement for REPLACE delete capture. If integrated, the capability must be described as an explicitly bounded audit scope, not a whole-database or tamper-proof audit log.

## 4. Recommended migration-engine contract

Do not implement until the exact SQL and runtime dependency review is complete. The eventual engine should satisfy all of these:

1. **Immutable migration manifest:** each migration has a stable string ID, unique sequence, description, source lineage, checksum of canonical migration content, declared prerequisites, and explicit pre/postconditions. Integer sequence alone is not identity.
2. **Strict ledger:** record a migration only after its SQL and postconditions succeed, in the same transaction. Use strict INSERT semantics; never use `INSERT OR IGNORE` to conceal a collision. Existing applied IDs with a different checksum must stop execution.
3. **Read-only classification first:** classify a DB as fresh, supported legacy lineage, already canonical, mixed/ambiguous, corrupt/unreadable, or unknown. Unknown/mixed histories fail closed without writes.
4. **One migration per transaction:** acquire the writer reservation with `BEGIN IMMEDIATE`; apply one migration; verify its postconditions; insert its ledger row; commit. On any exception, explicitly roll back if `in_transaction` remains true. Never assume a Python context manager or `executescript()` alone supplies the desired transaction boundary.
5. **Explicit connection state:** configure and verify foreign keys before the transaction. If a migration needs a temporary foreign-key mode change, do so outside the transaction and restore the original state even on failure.
6. **Backup/restore gate:** use SQLite Online Backup API to create a pre-migration copy; close/check it; record SHA-256; run an actual restore rehearsal on a disposable DB. Preserve the original until post-migration acceptance is complete.
7. **Schema contract verification:** compare normalized `sqlite_schema` definitions and required table columns, indexes, triggers, views, FTS5 objects and constraints against the expected migration contract. Descriptions alone are insufficient.
8. **Data preservation verification:** for every existing domain table compare row counts and stable primary-key sets; for critical records compare canonical row values or deterministic hashes. Verify FTS search behavior after migration.
9. **Postconditions:** require `PRAGMA integrity_check` = `ok`, empty `PRAGMA foreign_key_check`, exact migration ledger, expected object definitions, and application-level invariant checks.
10. **Bounded concurrency behavior:** use a finite busy timeout/retry policy and test a competing writer. Never retry non-transient schema or integrity failures.
11. **No automatic ambiguity resolution:** if a legacy v4 marker cannot be unambiguously mapped to PR #43, PR #9, or PR #16 by both history and actual object fingerprints, stop and require an explicit operator-approved plan.
12. **No production rollout by CI:** CI uses disposable fixtures only. A passing CI run is not authorization to mutate a user database.

## 5. Required disposable fixture matrix

| Fixture | Expected classification | Required result |
|---|---|---|
| Empty database | Fresh | Install canonical sequence exactly once |
| Known v1–v3 base | Supported legacy | Upgrade, preserve every existing row |
| PR #43 candidate-promotion v4 | Supported legacy | Preserve v4 meaning; continue from canonical v4 |
| PR #9 original v10 | Supported legacy | Map original v4–v10 to canonical v5–v11 without rewriting history silently |
| PR #16 original v4 | Supported legacy | Map audit-trigger feature to canonical v12 only after verifying exact trigger contract |
| Mixed PR #9/PR #16/PR #43 objects with colliding v4 marker | Ambiguous | Refuse with zero writes pending reviewed reconciliation |
| Correct markers but missing/altered DDL objects | Drift/corrupt | Refuse; do not let IF NOT EXISTS mask drift |
| Unknown version/description/checksum | Unsupported | Refuse with zero writes |

For every supported fixture, inject failures:
- after each DDL/DML operation
- after data copy but before old-table replacement
- after schema changes but before ledger insertion
- after ledger insertion but before commit
- at commit/busy boundaries
- after commit but before post-migration reporting
- during backup creation and restore verification

For each injected failure, verify the documented recovery state: transaction rollback leaves the original DB unchanged; a post-commit interruption is detected from the ledger and can safely resume without reapplying the migration; backup restore reproduces the original schema and data.

Also test:
- repeated initialization and repeated migration invocation
- concurrent writer contention
- foreign keys ON/OFF restoration paths
- FTS5 index consistency and representative query results
- every named index, trigger, view and constraint
- PR #9's full synchronization test set and the entire PR #43 suite
- exact-head GitHub Actions status after each code change

## 6. Current decision

| Item | Decision | Reason |
|---|---|---|
| Keep current read-only preflight guard | APPLY_NOW / already present | Prevents known version-label collisions and unknown histories before writes |
| Correct conflicting application-ledger proposal | APPLY_NOW | Documentation currently contains incompatible version maps |
| Add sequential migration engine | APPLY_AFTER_TEST | Design is clear enough to prototype only after SQL/behavior diff and fixture inventory |
| Run migration against any user/production DB | HOLD | No backup/restore proof, no full lineage fixture coverage, no rollback proof |
| Import PR #9 and PR #16 wholesale | REJECT | Conflicting version markers, behavioral dependencies, partial audit scope, and no canonical migration implementation |

## 7. Evidence boundary and next action

Confirmed:
- PR #43 current inspected head is `96e5af2b071b06daff024ffc842d89052920e28b`; PR #43 is open/draft/unmerged.
- The current head's associated GitHub Actions run `44897779879` completed successfully.
- The current initializer uses `executescript()` without an explicit transaction wrapper in the schema snapshot.
- The three inspected branches assign different meanings to v4.
- Official Python/SQLite/Alembic documentation supports the transaction, foreign-key and table-rebuild constraints above.

Not confirmed:
- Any user's actual DB schema or migration state.
- Successful migration/restore of any real AUREN database.
- Full SQL/runtime compatibility of PR #9 and PR #16 with PR #43.
- That the proposed canonical sequence is the final dependency-correct order.

Next safe step: produce a statement-level DDL/object/dependency diff for the three exact source heads, then build isolated legacy fixtures. Do not write the migration engine or change production data before that review passes.


## 3.6 Behavioral conflict: PR #9 adjudication snapshots are not drop-in compatible with PR #43

A focused comparison of the exact `tools/auren_kb.py` implementations found a second integration blocker beyond the DDL/version collision:

- PR #9's `adjudicate()` counts active evidence rows: each SUPPORTS or CONTRADICTS evidence record contributes to the tally.
- PR #43's `adjudicate()` counts distinct active source IDs once per direction, while retaining the number of evidence records separately.
- PR #9's active filter checks `sources.status == 'ACTIVE'`.
- PR #43 additionally joins `candidate_promotions` to `source_candidates` and requires accepted review state, exact candidate revision hash, matching source content hash, and ACTIVE source state before candidate-backed evidence is eligible.
- The inspected PR #9 adjudication snapshot/manifest stores evidence and source-state inputs, but its current implementation does not include PR #43's candidate-promotion/revision eligibility decision in the tally inputs.

Therefore importing PR #9's snapshot/seal writer without redesign would silently change the meaning of adjudication and could include candidate-backed evidence that PR #43 would exclude. The manifest must explicitly snapshot:
1. every evidence record and its direction/locator;
2. source identity and source status at adjudication;
3. whether the source is manually curated or candidate-backed;
4. candidate review state and exact accepted revision hash for candidate-backed sources;
5. the eligibility decision and reason for every evidence record;
6. the algorithm/version for distinct-source counting, with evidence-record totals reported separately.

The sealed manifest must be recomputed and independently checked against those exact inputs. A hash only proves that a stored manifest matches its digest; it does not prove that the algorithm selected the correct eligible inputs. The PR #9 adversarial test for a resealed-but-tampered manifest must remain in the combined suite.

Disposition: HOLD on importing PR #9 adjudication snapshots/seals until the combined algorithm contract and adversarial tests are written. Preserve both prior algorithms as versioned historical semantics; do not reinterpret old adjudication rows.



## 3.7 Regression-test lineage gap: a critical PR #6 adversarial test is absent from PR #9

The exact PR #6 head `630edd9ba70764d80b611006abcd39cf45440a21` contains:
`test_check_recomputes_tally_even_when_manifest_hash_is_resealed` in `tests/test_adjudication_lineage.py`.

The test performs coordinated privileged tampering: it changes the stored adjudication result, changes the sealed manifest to match the forged result, recomputes the SHA-256 digest, and then requires the checker to detect a tally mismatch. This proves more than a simple hash-mismatch test: it tests whether verification recomputes the result from the frozen evidence inputs rather than trusting a self-consistent forged manifest.

A recursive tree inspection of the exact PR #9 head found six Python test files under `tests/`; none contains this test name or a matching resealed-manifest/tally-recomputation test. PR #9's `tests/test_adjudication_lineage.py` includes other snapshot and seal tests, but the specific adversarial regression is absent. Its 17 dedicated sync tests are present in `tests/test_auren_sync.py`.

Required action before any PR #9 integration:
- restore the PR #6 resealed-manifest adversarial test;
- adapt its expected tally to PR #43's distinct-source semantics;
- add candidate-promotion revision tampering and unreviewed-candidate exclusion cases;
- require the checker to recompute eligibility and tally from frozen inputs, not merely compare a stored digest;
- retain the original PR #6 test as historical baseline and preserve its prior pass/fail record.

Disposition: HOLD. The PR #9 branch's passing tests cannot substitute for this missing adversarial case.
