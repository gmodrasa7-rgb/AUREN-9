# AUREN-9 Consolidation Application Ledger — 2026-11-21

Status: DRAFT / REVIEW REQUIRED / NO MERGE

## Applied in the verified consolidation candidate (PR #43)

Baseline: PR #38 integrated community-learning branch, head `9de02503d9a5aa5d82890a560e2c525df97d207e`.

1. **CI preservation and drift detection**
   - Repository audit requires all five canonical workflow commands: repository compile, evaluation compile, repository self-audit, full unittest discovery, and offline retrieval benchmark.
   - Regression tests remove each required command independently and require the audit to fail.
2. **CI supply-chain pinning**
   - `actions/checkout` and `actions/setup-python` use full 40-character commit SHAs from PR #12.
   - Repository audit rejects external Action references that are not full SHA-pinned.
   - Workflow permission remains `contents: read`.
3. **Source adjudication**
   - Directional counts now count distinct active source records once per direction.
   - `evidence_count` remains the count of active evidence records.
   - Candidate promotion acceptance, exact revision hash, source ACTIVE status, and the `BEGIN IMMEDIATE` read/write boundary are preserved.
   - Distinct source records are explicitly not treated as proof of independent studies.
4. **Source deduplication**
   - Canonical URL and normalized DOI lookup precede insert.
   - Lookup/insert is serialized with `BEGIN IMMEDIATE`.
   - Conflicting DOI metadata is reported and not silently overwritten.
5. **Bounded discovery retry**
   - Retries transient HTTP 429/500/502/503/504 and URL/network/timeout failures only.
   - Default is two retries; configured retries are bounded to 0–3.
   - Retry-After numeric/date values are capped at 10 seconds; exponential fallback is bounded.
   - Malformed JSON and non-transient HTTP client errors are not retried.
6. **Integration contract preservation**
   - PR #37's 12-case JSON contract and report are included unchanged as `PROPOSED_NOT_RUN`.

## CI evidence

- Run `44820232244`: success on head `8a117b3c66ae406b5d9ebeaa13a2f279e50f13f2`.
- Run `44820444477`: success on head `ca2e01570752bda7fcd191a4866f38357621991e`.
- Run `44820498050`: success on head `7ef69f8c40466f371233102994cc81840b6e24b8`.
- Verified steps include repository Python compilation, evaluation compilation, repository self-audit, full unittest discovery, and offline community retrieval benchmark.
- The latest verified CI head is `7ef69f8c40466f371233102994cc81840b6e24b8`. Any later commit requires another CI run.

## Deferred: database migration lineage

The following branches define different schema v4 changes:
- PR #9 branch: adaptive research sessions and query/result history at v4, then query-failure ledger v5, source lineage v6, adjudication evidence snapshot v7, claim snapshot v8, sealed manifest v9, and transactional sync outbox/inbox/receipts/quarantine at v10.
- PR #38 branch: human-reviewed candidate-to-source promotion with revision tracking at v4.
- PR #16 branch: metadata-only mutation audit triggers at v4.

A candidate linear numbering, subject to full SQL diff and dependency review, is:
- v1–v3: existing baseline, but exact SQL equivalence must be checked rather than inferred from matching migration descriptions.
- v4–v9: adaptive research, failure resolution, source lineage, adjudication snapshots, claim snapshots, sealed manifest.
- v10: transactional sync outbox/inbox/receipts/quarantine.
- v11: human-reviewed candidate promotion.
- v12: metadata-only audit triggers.

**This is a proposed sequence, not an applied migration.** The current database initializer executes the schema snapshot; it is not a proven sequential migration runner. Do not rewrite a live database or claim its history is repaired until all of the following pass:
1. Full statement-level SQL diff across PR #9, #16 and #38.
2. Explicit dependency ordering and idempotency review.
3. Fixtures for every known starting schema state, including each competing v4 state.
4. Pre/post row counts, key/value preservation, index/trigger comparison, `PRAGMA integrity_check`, and `PRAGMA foreign_key_check`.
5. Backup restore rehearsal and failure-injection rollback/recovery test.
6. A unique migration identity or equivalent ledger rule that cannot silently collapse two different changes into one integer version.

## Deferred: execution and synchronization stacks

- PR #4 and PR #18–#27: preserve the stack; perform a separate threat model and security review of filesystem/process/network boundaries, permission scope, secret exposure, replay/idempotency, crash recovery, and user consent before integrating execution behavior.
- PR #10/#11: rebase the validator on the exact current sync-governance head, then rerun all tests; current branch ancestry is non-linear.
- PR #40: retain Korean FTS5 tokenizer results as a research baseline only; no production tokenizer switch without representative Korean query set and human relevance labels.
- PR #42: retain lifespan/operating-model research as a proposal; do not promote capability claims without longitudinal task outcome evidence.

## Acceptance gate

No merge to `main` until:
- latest PR #43 head has a successful CI run;
- all 12 integration contracts have explicit PASS/FAIL/NOT_RUN results and linked test evidence;
- migration lineage tests cover every supported starting schema;
- execution and sync changes pass independent safety review;
- reviewer confirms that all existing PRs and historical failures remain preserved.

No live provider smoke test, production database mutation, credential change, scheduled polling, deployment, or automatic claim-truth promotion is authorized by this ledger.


## Superseding correction — exact branch lineage and migration transaction safety (2026-11-21)

This section supersedes the earlier proposed numbering above where they conflict. The prior proposal is retained as historical record.

### Exact source heads rechecked
- PR #43 current integration head: `96e5af2b071b06daff024ffc842d89052920e28b`; its actual `database/schema.sql` records candidate promotion as v4.
- PR #9 head: `e76c66ec2390be168e9681342cc6e1821805648a`; its schema uses v4–v10 for adaptive research, failure resolution, source lineage, adjudication snapshots/seal, and sync tables.
- PR #16 head: `609a20ca071391981176ff0530445b52e809d3ec`; its schema uses v4 for metadata-only audit triggers.

### Corrected provisional canonical map
- v1–v3: existing base.
- v4: PR #43 candidate promotion (already present in the integration branch).
- v5–v11: PR #9 original v4–v10, shifted forward by one.
- v12: PR #16 original v4 audit-trigger feature.

This is still a design proposal. It is not an applied migration and does not authorize importing PR #9 or PR #16. Exact SQL dependencies and behavior still require statement-level review.

### Additional transaction finding
The current PR #43 initializer calls Python `sqlite3.Connection.executescript()` on the full schema snapshot without an explicit transaction boundary in the script. Python 3.11's official documentation states that `executescript()` commits a pending transaction first and performs no other implicit transaction control; the script must provide its own transaction control. The current initializer is therefore not proven atomic. A local Python 3.13.5 failure-injection reproduction showed that earlier table and row changes remained after a later invalid statement when no explicit transaction was included. See `research/SEQUENTIAL_MIGRATION_ENGINE_DESIGN_2026-11-21.md` for exact scope, sources, design requirements and limitations.

### Current exact-head CI
- PR #43 head `96e5af2b071b06daff024ffc842d89052920e28b` has associated GitHub Actions run `44897779879` (run #276), conclusion SUCCESS.
- This validates the repository's configured CI suite at that exact head. It does not validate any migration/backup/restore operation or prove production recoverability.

### Revised disposition
- Keep the read-only schema-history preflight guard.
- Correct this ledger's version map as above.
- Sequential migration engine: APPLY_AFTER_TEST, design and disposable fixtures only until the complete SQL/object diff is accepted.
- Any user/production DB migration: HOLD.
- Preserve all historical failures and previous proposals; do not silently rewrite the decision history.
