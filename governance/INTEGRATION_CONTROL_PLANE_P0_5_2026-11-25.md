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
