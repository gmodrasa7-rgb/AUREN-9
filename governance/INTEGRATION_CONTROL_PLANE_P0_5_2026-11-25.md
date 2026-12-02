# P0.5 Integration Control Plane — 2026-11-25

- Status: PROPOSAL / REVIEW REQUIRED / NOT CANONICAL
- Scope: AUREN-9 pull-request dependency inventory, schema-lineage control, and integration acceptance gates.
- Base: main as observed during this review; base schema file blob 766cc89cabf6c55b689a02706aec8633891e6de0.
- Feature branch: research/p05-integration-control-plane-20261125.
- No application code, schema, database, workflow, credentials, external service, or main branch was modified.
- No PR was merged, retargeted, closed, or otherwise altered.

## 1. Executive decision

HOLD all schema-bearing PR merges until one canonical migration lineage is agreed and tested. The conflict is no longer a three-way v4 collision: PR #49 adds a fourth, independent v4 definition after the earlier consolidation audit.

The default branch schema is v3. Four distinct features currently claim migration v4 in separate open workstreams:

1. PR #9: adaptive research sessions/query history (original v4; later v5–v10).
2. PR #16: metadata-only audit triggers.
3. PR #35/#38/#43: human-reviewed candidate promotion and source revision tracking.
4. PR #49: experience/strategy/evaluation evolution substrate.

The schema_migrations(version INTEGER PRIMARY KEY, description TEXT) table cannot represent four different v4 changes. INSERT OR IGNORE can conceal the collision; it does not reconcile it.

The earlier PR #43 schema audit and application ledger correctly identified the first three v4 meanings and proposed candidate promotion as canonical v4, PR #9's lineage shifted to v5–v11, and PR #16 as v12. This P0.5 update preserves that proposal and adds PR #49 as a provisional v13. This is only a candidate map; it is not a migration implementation or approval to merge.

## 2. Observed default-branch baseline

Read directly from main during this review:

- database/schema.sql contains schema migration records v1, v2, and v3.
- v1: base provenance, claims, evidence, memory, task state, evaluation and FTS5.
- v2: bounded source discovery candidates and ingestion-run audit records.
- v3: auditable claim-evidence adjudication proposals; no automatic truth promotion.
- README.md describes schema v3, local Python CLI, FTS5, bounded OpenAlex/Crossref metadata discovery, and unit-test/Python-compilation CI.
- The README still identifies hosted/synchronized DB, scheduled discovery, automatic LLM claim extraction/semantic verification, MCP/ChatGPT memory synchronization, and autonomous claim promotion as not implemented.

The main schema is a full schema snapshot with CREATE TABLE IF NOT EXISTS and INSERT OR IGNORE migration markers. The inspected repository does not establish a transactional, ordered migration runner that upgrades arbitrary legacy databases.

## 3. Provisional migration registry

| Canonical candidate | Feature | Origin | Original version | Disposition |
|---:|---|---|---:|---|
| 1–3 | Existing base, discovery candidates, adjudication proposals | main | 1–3 | Existing baseline; preserve |
| 4 | Human-reviewed candidate promotion and source revision mapping | PR #35/#38, consolidated in #43 | 4 | Candidate canonical v4 |
| 5 | Adaptive research sessions, queries, results, citation links | PR #9 lineage | 4 | Shift +1 |
| 6 | Research-query failure/resolution ledger | PR #9 lineage | 5 | Shift +1 |
| 7 | Research result → candidate → canonical-source lineage | PR #9 lineage | 6 | Shift +1 |
| 8 | Exact evidence membership/source-state snapshots | PR #9 lineage | 7 | Shift +1 |
| 9 | Claim snapshots per adjudication | PR #9 lineage | 8 | Shift +1 |
| 10 | Sealed adjudication manifest and integrity checks | PR #9 lineage | 9 | Shift +1 |
| 11 | Transactional sync outbox/inbox/receipts/quarantine | PR #9 lineage | 10 | Shift +1 |
| 12 | Metadata-only mutation audit triggers | PR #16 | 4 | Shift to v12 |
| 13 | Task-linked experiences, strategies, strategy-use history and FTS5 | PR #49 | 4 | Shift to v13 |

### Important qualifications

- The map is a provisional ordering hypothesis, not an assertion that the SQL changes are mutually compatible.
- PR #9 is a stacked lineage through PR #6; do not detach or merge its later schema versions independently.
- PR #43 is based on the PR #38 community-learning stack. PR #44 adds a shared read-only schema-history preflight on the PR #43 integration base. Treat #38 → #43 → #44 as a dependency chain, not independent main-targeted changes.
- PR #49 is currently based on main v3 and contains its own full schema snapshot plus v4 marker. It must be rebased/reconstructed against the selected canonical integration base before any integration test can establish compatibility.
- PR #16's described audit scope is limited to source_candidates, sources, claims, and evidence. It does not automatically audit candidate_promotions, research tables, sync tables, or PR #49's experience/strategy tables. Retain that explicit scope or design and test an expanded scope; do not claim whole-database audit coverage.
- PR #10/#11 is a separate sync-governance/validator stack with non-linear ancestry; it must be reconciled against the chosen PR #9 sync implementation rather than merged by PR number.
- PR #4 and PR #18–#27 form a separate execution/session/memory stack with explicit stacked dependencies and require a security and behavior review. This P0.5 registry does not authorize their integration.
- PR #5 overlaps README and discovery documentation with PR #2; reconcile the unique protocol after the parent research engine lineage is selected.
- PR #34 and #32 depend on PR #35's candidate-promotion table for revision invalidation behavior.
- PR #39–#41 and #48 are described as non-schema changes, but their exact final heads and compatibility still require normal review and CI.

## 4. Dependency and merge-topology map

```text
main v3
├── PR #35 (candidate promotion v4)
│   ├── PR #32 (GitHub community ingestion; optional promotion revision invalidation)
│   ├── PR #34 (Stack Exchange ingestion; optional promotion revision invalidation)
│   └── PR #38 (integrated community learning)
│       └── PR #43 (consolidation candidate + 12 executable integration tests)
│           └── PR #44 (shared read-only schema-history preflight)
├── PR #49 (experience/strategy v4; currently independent on main v3)
├── PR #2 (research sessions v4–v10 lineage)
│   ├── PR #3 (identity normalization + capability-evolution evaluator)
│   │   └── PR #4 (isolated execution harness)
│   │       └── PR #18 → #19 → #20 → #21 → #22 → #23 → #24 → #25 → #26 → #27
│   ├── PR #5 (prior-art case protocol; overlapping README/discovery files)
│   └── PR #6 (integrated research lineage v6–v9)
│       └── PR #9 (sync receipt/outbox lineage; original schema v10)
├── PR #10 → PR #11 (separate sync governance / validator; rebase required)
└── PR #16 (metadata audit triggers; original schema v4)
```

This is a partial dependency map, not a complete DAG proof. Branch ancestry and exact current head SHAs for every PR have not all been independently retrieved in this pass. Do not use the diagram as a merge command sequence.

## 5. Verified observations and evidence boundaries

### Directly re-read

- main/database/schema.sql: schema markers v1–v3; blob SHA 766cc89cabf6c55b689a02706aec8633891e6de0.
- main/README.md: schema v3 and implementation boundaries; blob SHA 003f6ced77f086c658cfe7af6849091913634b82.
- PR #43 branch's research/SCHEMA_LINEAGE_CONSOLIDATION_AUDIT_2026-11-21.md: exact original v4 collision across PR #43, #9 and #16; blob SHA b77ff3c5d0ae674de4747ce996dae10e4f4d0daa.
- PR #43 branch's research/INTEGRATION_APPLICATION_LEDGER_2026-11-21.md: corrected provisional map v4 candidate promotion, v5–v11 PR #9, v12 PR #16; blob SHA 2861fb244cf321059bc7ef3825994cf625c023bb.
- PR #49 branch's database/schema.sql: independent schema v4 for experiences/strategies; blob SHA 632292fa34bbd4b3292f4477d866e8c9381c4327.
- PR #49 compare against main: 6 commits ahead, 0 behind at the time of comparison; base SHA 51e8eeab788b79ce5ec4f18391ca0b5fb50eda2f; branch head SHA 8523f1f85cf0e9706c9b17cc742dfcb8ab66b866.
- PR #49 exact-head Actions run previously reported successful: run ID 45419194653; the PR description reports the full repository unit-test suite and Python compile step passed.
- PR #43's branch documentation records a successful five-gate run on commit 96e5af2b071b06daff024ffc842d89052920e28b, and later preflight guard validation on 96810a569735f942266202ae2e21d4f646df475b / run 44823234125. These are historical exact-head claims from its PR record, not evidence for a later unobserved head.
- PR #44 reports run 44897878580 passing five gates on 2fdaf8133c88b3e5e2ad4faa4130539f7a66c5c7. Its stated scope is disposable-database preflight tests, not migration execution or production recovery.

### Not established

- A statement-level SQL diff of all schema-bearing PRs.
- Exact current head and branch ancestry for every open PR.
- A single canonical, ordered, transactional migration runner.
- Compatibility of PR #49 with PR #43/#44 or PR #9/#16.
- Fresh-install plus every supported legacy-upgrade integration suite on one combined head.
- Production DB state, backup integrity, restore success, or rollback/recovery capability.
- Live provider behavior, cross-device sync, always-on runtime, autonomous reflection, or AGI-level capability.

## 6. Required migration-engine contract

Before implementing any migration renumbering or database writes, the chosen migration engine must satisfy:

1. Stable identity: every migration has an immutable ID, version, description, checksum, source PR/commit, and declared dependencies. Version alone is not identity.
2. Strict history validation: reject duplicate IDs, duplicate versions, unknown migrations, checksum mismatch, gaps, unsupported descriptions, and ambiguous legacy histories before writing.
3. Atomic application: apply one migration and its ledger record in the same explicit transaction. Do not assume Python sqlite3.executescript() provides the needed atomicity; verify actual connection/transaction behavior.
4. No silent ignore: never use INSERT OR IGNORE to conceal a migration identity conflict.
5. Preflight before mutation: read existing databases read-only; detect unsupported state before opening a write path.
6. Backup proof: create a consistent backup before migration, record a content hash, and prove restoration in a disposable environment.
7. Failure injection: inject failure after each statement or migration boundary; verify schema and rows remain unchanged or recover through a documented, tested rollback strategy.
8. Idempotency: repeated initialization does not duplicate objects, events, or migration records.
9. Data preservation: compare row counts and stable primary-key sets for every pre-existing domain table, plus relevant values, indexes, triggers, FTS contents, foreign keys and integrity checks.
10. Explicit legacy policy: competing v4 histories must be identified by actual schema fingerprints/object evidence and operator review; never infer the intended lineage from the integer marker alone.

A migration registry should ultimately use a stable migration ID plus checksum. A proposed row shape is:
migration_id, canonical_version, description, source_ref, source_commit, checksum_sha256, dependencies, status, applied_at

The registry document in this branch is descriptive only; it is not wired into runtime code.

## 7. Integration acceptance matrix

| Gate | Required fixture/test | Pass condition | Current status |
|---|---|---|---|
| I-01 | Fresh database | Canonical ordered migrations install once | NOT_RUN |
| I-02 | Main v3 → candidate v4 | All existing rows and indexes preserved | NOT_RUN |
| I-03 | Each legacy competing-v4 fixture | Detect lineage from schema fingerprint; no silent rewrite | NOT_RUN |
| I-04 | PR #9 lineage v4–v10 | Upgrade/rebase to canonical v5–v11 | NOT_RUN |
| I-05 | PR #16 original v4 | Canonical v12 trigger behavior and declared table scope | NOT_RUN |
| I-06 | PR #49 original v4 | Canonical v13 experience/strategy objects and CLI | NOT_RUN |
| I-07 | Mixed v4 histories | Fail closed before any write | PARTIAL: preflight guards described; full matrix NOT_RUN |
| I-08 | Injected SQL failure | No partial migration state or documented recoverable state | NOT_RUN |
| I-09 | Backup/restore round trip | Restored DB matches pre-migration logical state | NOT_RUN |
| I-10 | Full integrated suite | All unit, integration, compile, audit and benchmark gates pass on exact combined SHA | NOT_RUN |
| I-11 | Existing capability retention | Baseline tasks remain passing after integration | NOT_RUN |
| I-12 | Read-only/authorization boundaries | No live writes, provider calls or permission expansion in integration tests | NOT_RUN |

A CI success on one PR head cannot be transferred to a different head or combined branch. Synthetic/offline tests do not establish live-provider or real-user efficacy.

## 8. Execution sequence

1. Freeze this inventory and preserve source PRs/failed runs.
2. Retrieve exact current PR metadata, branch refs, commit SHAs, changed files, schema files, workflows and CI for every schema-bearing PR.
3. Produce a statement-level SQL/object diff for PR #9, #16, #35/#38/#43, #49, and any additional schema-bearing branch found in #18–#27 or elsewhere.
4. Reconcile the migration map and migration identities with explicit owner/reviewer approval.
5. Build a disposable integration branch from a single selected base; rebase each dependency in order and preserve original branches.
6. Implement transactional migration code only after the SQL diff and fixtures are complete.
7. Run I-01–I-12 on the exact integrated commit; publish exact SHA, logs, failures and read-back.
8. Keep every PR Draft and unmerged until review. No production DB migration, merge, deployment, paid service, scheduled job, or external side effect is authorized by this proposal.

## 9. Decision

- KEEP: main v3 as the unchanged baseline; preserve all historical branches and failures.
- MODIFY: migration map to include PR #49 as a fourth v4 origin; provisional candidate sequence v4–v13.
- HOLD: all schema-bearing merges and all production database changes.
- HOLD: Reflection Engine implementation until the integration spine is proven.
- NEXT: exact-head inventory + SQL diff + migration identity design, then disposable migration tests.

This record is a control artifact, not evidence that the integration has passed. The next valid promotion requires actual combined-branch execution and independent read-back.


## 10. Re-audit update — PR #52 and fail-closed static gate (2026-12-03)

### Newly observed schema collision

A fresh read of PR #52 (feat/life-os-schema-v4, head observed during this review) found a fifth independent definition of original schema version 4:

- PR #9: research sessions/query/result lineage.
- PR #16: metadata-only audit triggers.
- PR #35/#38/#43: candidate promotion/source revision lineage.
- PR #49: experiences/strategies/evolution records.
- PR #52: LIFE OS events, finance/family/schedule records, human approvals and outbound privacy guard.

The prior provisional map ended at canonical candidate v13 for PR #49. PR #52 is now recorded as provisional canonical candidate v14, but this is an ordering hypothesis only. The PR #52 migration file is not present on this PR #50 branch, and its integrated checksum, dependency review, and combined-database behavior remain unverified. Do not infer that v14 is approved or safe to apply.

### PR #52 test gap found

The current PR #52 migration ends with INSERT OR IGNORE into schema_migrations(version,description) for version 4. Its tests check idempotence by applying the same script twice, but do not seed a different existing version-4 description and assert rejection. Therefore the test suite does not detect the exact cross-branch collision this integration project is meant to prevent.

The SQL also uses CREATE TABLE IF NOT EXISTS, which is idempotent for object existence but does not prove that an existing object with that name has the expected definition. A migration identity/checksum preflight must run before any DDL.

Python's sqlite3 documentation states that Connection.executescript() commits any pending transaction before executing the supplied script. The PR #52 script opens its own BEGIN IMMEDIATE, which is useful for acquiring the write transaction early, but failure-injection tests must explicitly verify transaction state and rollback after an error; a comment instructing the caller to rollback is not a test of that recovery path.
References:
- https://docs.python.org/3/library/sqlite3.html
- https://www2.sqlite.org/lang_transaction.html
- https://documentation.red-gate.com/flyway/flyway-concepts/migrations/flyway-schema-history-table

### Implemented on this PR #50 branch

- Updated database/migration_registry.proposed.json to include PR #52 as provisional candidate v14 and added it to the known original-v4 collision inventory.
- Added tools/validate_migration_registry.py, a dependency-free static validator. It checks canonical-version uniqueness and continuity, stable migration-ID uniqueness, exact migration-file paths, SHA-256 checksums, source-PR coverage, and required fail-closed policy flags.
- Added tests/test_migration_registry_guard.py for valid registry, duplicate version, checksum drift, missing source mapping, and current proposal HOLD behavior.
- Added the static validator and Python compile check to GitHub Actions.

### Exact enforcement boundary

This is a static registry gate, not a migration runner. It does not execute SQL, inspect an arbitrary live database, prove SQL semantic compatibility, or authorize production migration. The current proposal is expected to report HOLD because canonical candidates 4–14 do not yet have complete, integrated migration artifacts and checksums. That is the safe result, not a passing readiness decision.

Remaining mandatory work before any migration can be called ready:
1. Retrieve and pin every source PR's exact head SHA and changed SQL files.
2. Reconcile the full dependency DAG and inspect statement-level SQL, not only migration numbers.
3. Create one integrated, immutable migration file per canonical version with stable ID and SHA-256.
4. Implement a runtime runner that validates applied IDs/checksums before any DDL and rejects duplicate version, duplicate ID, unknown history, checksum drift, missing files, and out-of-order dependencies.
5. Add fresh-install, v3-upgrade, every supported legacy-history, conflict injection, mid-migration failure/rollback, backup/restore, integrity and foreign-key tests on disposable databases.
6. Keep production authorization false and all schema PRs Draft until independent review and exact-head CI pass.


## 11. Pairwise version-4 collision guards — implemented and CI-verified (2026-12-03)

Two complementary fail-fast checks were added on the affected feature branches:

- PR #49 branch: tools/auren_kb.py now parses the schema snapshot's version/description markers and compares them with any existing schema_migrations rows before executing the schema script. A conflicting version marker raises SCHEMA_HISTORY_CONFLICT before schema DDL.
- PR #52 branch: migrations/004_life_os_v1.sql now checks the existing version-4 description inside its BEGIN IMMEDIATE transaction before creating LIFE OS objects. A conflicting marker aborts before DDL.
- PR #49 adds tests/test_schema_init_guard.py to prove an existing conflicting v4 marker prevents schema initialization and leaves the database unchanged.
- PR #52 adds test_conflicting_schema_v4_marker_is_rejected_before_ddl to prove the conflicting migration is rejected and rolled back.

Exact-head GitHub Actions evidence:
- PR #49 head cf27684df08ab2fecc54677ce4c760086b1562ad — run 46993903538: unit tests and Python compilation succeeded.
- PR #52 head 74cfc8b8df3eff5a5ff0474f568a648dae89407c — run 46993973962: unit tests and Python compilation succeeded.
- PR #50 head 1c346d89bd7038902e4eb138bdea60d795953b9a — run 46993793836: unit tests, static registry audit and Python compilation succeeded.

Boundary: these guards prevent the two observed PR #49/PR #52 version-4 application orders from silently accepting each other's marker. They are not a replacement for the canonical runtime migration runner, stable migration IDs, SHA-256 history, full dependency graph validation, or the combined PR #9/#16/#35/#49/#52 integration matrix. PR #49, #50 and #52 remain Draft and unmerged. No user database was opened or modified.


### Additional history-state rejection tests — final follow-up

The pairwise guards were strengthened beyond the initial conflicting-v4 case:

- PR #49 initialization now also rejects an existing database with tables but no schema_migrations table, an empty migration history, unknown version numbers, and non-contiguous history before schema DDL.
- PR #52's SQL preflight now requires the exact v1–v3 baseline, rejects unknown versions, and permits v4 only when the recorded description matches this LIFE OS migration. It rejects unversioned/empty histories before LIFE OS DDL.
- PR #49 test: unversioned legacy DB remains byte-for-byte logically unchanged after rejection.
- PR #52 tests: conflicting v4, empty migration history and unknown v5 all reject before life_events is created; transaction rollback is explicitly invoked and checked.

Latest exact-head CI:
- PR #49: 81d8c4ba0d76fa3c37c9c14ef3eebdb7364ecf8b — run 46994265601 SUCCESS.
- PR #52: be203995b6069055d86c158020a8086b4c5109e4 — run 46994177623 SUCCESS.
- PR #50: e44d184226dad8bc01fc7e0bbf529489b620d870 — run 46994035199 SUCCESS.


## 12. Memory continuity and forgetting audit (2026-12-03)

A separate research audit found that "forgetting" must be decomposed into write, retrieval, consolidation, revision, task-resumption and selective-unlearning failures. Public work supports evaluating these separately rather than relying on raw recall:
- Memora/FAMA tests obsolete-memory reuse and changing facts.
- AgentMemoryBench evaluates personal and system memory with online, replay, transfer and repair modes.
- BEMULA tests exact deletion, preservation of unrelated memory, relearning and extraction resistance.
- MemoryAgentBench and LongMemEval cover retrieval, test-time learning, temporal/multi-session reasoning and selective forgetting.

AUREN schema v3 currently has five memory types, scope, status, confidence, validity timestamps, FTS search, generic append-only change_events and a task table. It does not yet enforce memory-to-source provenance, explicit supersession relations, separate personal/system memory domains, task continuity capsules, retrieval diagnostics, or a verified selective-forgetting workflow. The README also correctly states that automatic ChatGPT memory synchronization is not implemented.

Added design artifact:
- governance/AG_MEMORY_CONTINUITY_AND_FORGETTING_PROTOCOL_2026-12-03.md
- README link to the protocol.

This commit is documentation-only. It does not add runtime memory behavior, alter schema v3, run benchmark experiments, delete memory, or synchronize ChatGPT memory. The next implementation must wait for canonical migration lineage resolution and must be evaluated with held-out, multi-seed and shuffled-order tests. The protocol's M1–M10 gates are proposed acceptance criteria, not achieved results.
