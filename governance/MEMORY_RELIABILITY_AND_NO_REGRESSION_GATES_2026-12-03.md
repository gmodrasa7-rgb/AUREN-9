# AUREN Memory Continuity, Mutation and Forgetting Controls

Date: 2026-12-03
Status: IMPLEMENTATION GUARDRAILS; NOT A CLAIM OF PERMANENT OR COMPLETE ERASURE
Applies to: AUREN-9 schema-v3 continuity adapter and future memory runtime work.

## 1. Reliability claim boundary

No software design can honestly guarantee that memory loss, stale recall, corruption, accidental disclosure, or reappearance will never occur. The engineering target is:
- prevent known unsafe transitions by default;
- detect corruption and unsupported schema histories before writes;
- fail closed when scope, validity, or source state is unknown;
- make every accepted mutation auditable and transactionally atomic;
- test recovery and forgetting as system properties;
- preserve failures and counterexamples instead of relabeling them as success.

A successful unit test or CI run proves only the tested code and fixtures at the exact tested commit. It does not prove production database integrity, complete data erasure, or cross-session ChatGPT/AUREN synchronization.

## 2. Evidence basis

- Memora (ACL Findings 2026): evaluates remembering, reasoning and recommending across long histories and introduces FAMA to penalize use of obsolete/invalidated memory.
- MemOps (2026): evaluates lifecycle operations and structured traces (trigger, target, scope, state transition, supporting evidence), rather than relying only on final answer accuracy.
- BEMULA (2026): evaluates whether explicit forgetting removes the requested information while preserving unrelated information.
- MemoryAgentBench / LongMemEval: useful complementary tests for retrieval, updates, long-range understanding, transfer and selective forgetting.
- SQLite isolation documentation: SQLite transactions are serializable and writes are serialized. Full integrity_check and foreign_key_check cover different failure classes. The SQLite backup API provides consistent snapshots. SQLite core secure_delete alone does not necessarily erase FTS5 shadow-table remnants; FTS5 has its own secure-delete setting, with version-compatibility implications.
- GitHub Actions secure-use guidance: least-privilege token permissions, trusted workflow boundaries and immutable action references reduce CI supply-chain risk.

Benchmarks are evaluation instruments, not proofs that a deployed system cannot fail. Synthetic benchmark performance must not be presented as proof of household-data safety.

## 3. Required invariants

1. **Canonical provenance:** every durable research conclusion must retain a stable source reference, revision/hash, retrieval timestamp, evidence locator and epistemic status. Missing provenance means UNVERIFIED, not VERIFIED.
2. **Scope isolation:** retrieval must match the exact task/project/personal scope. Missing or ambiguous scope returns no memory, not a global search.
3. **Temporal validity:** only currently valid ACTIVE memories may enter the working context. SUPERSEDED, REJECTED, EXPIRED and unknown states are excluded.
4. **Explicit supersession:** corrections must identify the prior memory and replacement, record the reason and evidence, and commit the state change plus event record atomically.
5. **Append-only audit:** mutation events record identifiers, operation, reason and state transition. A forget event must not copy the forgotten text into the audit record.
6. **Fail closed:** unknown schema history, missing required tables/columns/triggers, failed quick_check, foreign-key violations or malformed checkpoint data abort the operation before mutation.
7. **No silent migration:** never use CREATE IF NOT EXISTS / INSERT OR IGNORE as proof that an existing database matches a migration. Never apply a proposed v4-vN registry while independent v4 lineages remain unresolved.
8. **No false completion:** distinguish logical exclusion/redaction from physical erasure. A tombstone in the primary row does not erase backups, WAL files, exports, logs, duplicate records, embeddings or other devices.
9. **No implicit synchronization:** ChatGPT conversation memory, GitHub files, Google Drive and the local SQLite database are separate stores unless an explicitly implemented and tested synchronization path proves otherwise.
10. **Human approval boundary:** no production migration, irreversible deletion, external transmission, merge or deployment without explicit authorization.

## 4. Current schema-v3 adapter behavior

The adapter currently:
- refuses to create a missing database;
- requires exact v1-v3 migration history and required schema objects;
- runs SQLite integrity_check and foreign_key_check before use;
- stores task checkpoints and append-only change events in one transaction;
- retrieves only ACTIVE, valid memories with exact task-scope equality;
- atomically marks an old memory SUPERSEDED and inserts a replacement;
- provides a forget-memory command that redacts one memory row, sets status REJECTED, and excludes its content from FTS retrieval; its audit event stores identifiers/status only, not the original text.

The forget command is **logical forgetting only**. It is not physical or cryptographic erasure. It does not scan or remove duplicates in tasks, decisions, sources, source candidates, exports, logs, backups, WAL files, external model contexts or other stores. SQLite documents that FTS5 can retain old index entries in shadow tables after logical deletion unless its own secure-delete mode is enabled; the core secure_delete pragma alone is insufficient for FTS5. Because that mode has format-version compatibility requirements, this adapter does not enable it automatically. Do not describe the current command as complete or forensic deletion.

The v3 schema still lacks normalized memory-to-source and memory-to-memory relation tables, explicit domain/lifecycle metadata beyond existing status/scope, and a verified deletion manifest. The revision relation is currently recorded in change_events JSON, not a foreign-key-enforced relation. A normalized schema extension requires a single reconciled migration lineage first.

## 5. Required release gates

A future memory runtime or schema change is not releasable until all gates pass on the exact final commit SHA:

- G1 Baseline: capture main SHA, branch ancestry, schema history, table/column/index/trigger inventory and checksums.
- G2 Legacy fixtures: replay each supported historical schema from a clean disposable database; reject unknown, partial, conflicting and checksum-drift states.
- G3 Transaction safety: inject failures before and after every write; assert full rollback and no partial event/state.
- G4 Scope and time: prove zero cross-scope retrieval; test timezone boundaries, future-dated, expired and superseded facts.
- G5 Mutation: test corrections, competing facts, idempotency, repeated updates, stale-event order and concurrent writers.
- G6 Forgetting: test target removal, unrelated-memory preservation, duplicate discovery, FTS/index cleanup, re-ingestion blocking, and residual copies across every supported store.
- G7 Recovery: create a consistent snapshot with SQLite Online Backup API or VACUUM INTO, restore into a clean environment, verify canonical hashes, full integrity_check, foreign_key_check, FTS5 integrity-check and event-chain continuity.
- G8 Benchmark: run a versioned, privacy-sanitized subset of Memora, MemOps, BEMULA, MemoryAgentBench and LongMemEval; publish per-category precision/recall, stale-use rate, forget efficacy, preservation rate, scope-leak rate, recovery success and abstention calibration.
- G9 CI provenance: pin workflow actions to immutable full commit SHAs or an approved dependency lockfile; use read-only default GITHUB_TOKEN permissions; keep untrusted pull-request code away from privileged secrets.
- G10 Exact-head verification: rerun the full suite after the last code or documentation commit and record the exact SHA, workflow run URL, conclusion and test counts. A prior commit's green check does not certify a later commit.

Any failed or NOT_RUN gate means HOLD. No automatic merge or production migration.

## 6. Known unresolved items

- Resolve competing v4 definitions and PR ancestry before designing a canonical next migration.
- Add normalized memory provenance/supersession relations and explicit domain/lifecycle fields through one reviewed migration.
- Add complete cross-store deletion discovery and verified backup-retention/expiry procedures.
- Add a tamper-evident event chain or signed checkpoints; append-only SQLite triggers alone do not protect against an administrator replacing the database file.
- Add automatic continuity checkpoint creation and startup retrieval only after exact-scope policy and consent boundaries are tested.
- Add production backup/restore and device-loss drills.
- Add ChatGPT-to-AUREN sync only through an explicitly authorized, privacy-reviewed connector.

## 7. IVS-0R evidence rule\n\nEvery claimed fix must be linked to: (a) source evidence, (b) observed failure or explicit risk, (c) code/test change, (d) exact commit SHA, (e) test output, and (f) remaining uncertainty. Independent confirmation and a counterexample attempt are required before promotion. Negative results, skipped gates and unavailable data remain visible.\n\n## 8. Decision rule

If the system cannot prove which source, scope, revision or lifecycle state applies, it must abstain and request review. It must never silently select an older value merely because it is easier to retrieve.
