# AUREN-9 Adaptive Research Engine v1 — Independent Static Review

- Review date: 2026-11-17
- Target: `feature/adaptive-research-engine-v1-20261117`
- Reviewed head: `5bcdbb12021a09a22b30696337ba9b11af8dcaf9`
- Review branch: `audit/adaptive-research-engine-review-2026-11-17`
- Review type: read-only source inspection and documentation/code-path consistency review
- Status: `FINDINGS_RECORDED / FIXED IN PR #2 / CI VERIFIED`
- Scope: `tools/auren_research.py`, `tools/auren_discovery.py`, `database/schema.sql`, `research/DISCOVERY.md`, `tests/test_adaptive_research.py`, PR #2 metadata and CI run #91
- Exclusions: no local execution of the test suite, no live provider calls, no database migration against user data, no merge or deployment.

## Executive result

PR #2's latest CI run (#91, head `5bcdbb1...`) reports success: 12 unit tests passed and Python compilation passed. This establishes that the tested cases pass; it does not establish correctness for untested lifecycle and audit edge cases.

Four issues were identified by static inspection. Finding F-01 is a likely operational dead-end: once a query is marked FAILED, PARTIAL, or SKIPPED, the current CLI provides no resolution transition, while the report permanently treats those states as blockers. F-02 through F-04 affect stopping-gate ordering, audit immutability, and result-count integrity.

## Findings

### F-01 — Terminal failed/partial/skipped query can permanently block stopping review

- Severity: HIGH
- Confidence: HIGH
- Evidence:
  - `finish_query()` updates only records whose status is `PLANNED`.
  - Allowed terminal statuses are `EXECUTED`, `PARTIAL`, `FAILED`, and `SKIPPED`.
  - `report()` adds a blocking reason whenever any `FAILED`/`PARTIAL` or `SKIPPED` query remains.
  - No CLI command or schema field records that a failed/skipped attempt was recovered, superseded, or explicitly waived.
- Failure path:
  1. A query is marked `FAILED` or `SKIPPED`.
  2. The user creates and executes a replacement query successfully.
  3. The original failed/skipped record remains in the aggregate.
  4. The report continues to return `CONTINUE_SEARCH`.
- Impact: one transient provider outage or an obsolete/non-applicable query may prevent a session from ever reaching human stopping review.
- Minimal safe correction:
  - Preserve the original attempt as immutable history.
  - Add an explicit resolution record or append-only query-attempt model (preferred), linking the replacement attempt to the failed/skipped attempt.
  - Count only unresolved failures as blockers; never erase the original attempt.
  - Require a reason and actor/time for waiver or supersession.
- Required regression tests:
  - failed query + successful linked retry -> no unresolved failure blocker;
  - skipped query with documented non-applicability -> resolved only after explicit review;
  - unresolved failed query -> stopping review remains blocked;
  - original failed event remains queryable after recovery.

### F-02 — “Latest two queries” uses creation time rather than execution time

- Severity: MEDIUM
- Confidence: HIGH
- Evidence: `report()` selects recent completed records with `ORDER BY created_at DESC, rowid DESC`, then applies the zero-yield condition. The schema separately stores `executed_at`.
- Failure path: several queries are planned in advance and then executed in a different order. The latest two by creation order need not be the latest two actually executed.
- Impact: a stale zero-yield query can be used in place of a more recent search that found new records, or a recent successful search can be omitted from the stopping review.
- Minimal safe correction: order completed attempts by `executed_at DESC` with deterministic tie-breaking; handle null timestamps explicitly.
- Required regression test: create A then B, execute B then A with different yields; stopping review must use actual execution order.

### F-03 — Results can be attached to a completed query or mismatched provider

- Severity: MEDIUM
- Confidence: HIGH
- Evidence: `record()` verifies that `query_id` belongs to the session, but does not require query status `PLANNED` and does not compare the result provider with the query provider.
- Failure path: attach a manual or unrelated-provider result to a completed query, then the query's historical evidence changes after execution.
- Impact: weakens audit reproducibility and may misattribute evidence to the wrong search provider.
- Minimal safe correction:
  - Require the query to be `PLANNED` while ingestion is in progress, or model result ingestion as a separate append-only event stream with explicit late-arrival reason.
  - Enforce provider compatibility (`all` may accept its declared providers; otherwise exact match).
  - If late arrivals must be supported, preserve original query snapshot and record a distinct late-arrival event instead of silently mutating counts.
- Required regression tests: post-completion result rejected or explicitly recorded as late; provider mismatch rejected.

### F-04 — Documented manual sequence can double-count result totals

- Severity: MEDIUM
- Confidence: HIGH
- Evidence:
  - `finish_query()` writes caller-supplied `result_count` and `new_result_count`.
  - `record()` increments both counters when a result is linked to a query.
  - The `research/DISCOVERY.md` example calls `finish-query --results 12 --new-results 8` before calling `record-result`.
- Failure path: follow the documented order and register one result after finishing the query; counters become 13 and 9 rather than remaining 12 and 8.
- Impact: query yield metrics become internally inconsistent and downstream efficiency/stopping reports are less trustworthy.
- Minimal safe correction: choose one authoritative counting model:
  1. derive counts from persisted result rows and keep fetched-hit counts in separate fields; or
  2. finalize after all result rows have been inserted and reject later additions.
  Do not combine caller-reported hit totals with automatic per-row increments in the same columns.
- Required regression test: follow the exact documented command order and assert the final counts equal the intended totals.

## Additional design observations (not classified as defects)

1. The stopping gate is explicitly described as a human-review prompt, not proof of literature saturation. Keep this boundary.
2. Study identity is manually assigned; this is safer than treating metadata similarity as study independence.
3. The schema v4 changes are additive in the reviewed diff. A separate migration/rollback test against a real v3 database is still needed; the current CI tests exercise fresh temporary databases.
4. The PR body records an earlier failed CI sequence (#85–#87) and a later successful run (#91). Preserve those failures in the history; do not summarize the branch as having had only successful runs.
5. PR #5 separately edits `README.md` and `research/DISCOVERY.md`. Merge/reconciliation must preserve both the adaptive-session documentation and the prior-art case-review protocol. Do not merge the two stale branch snapshots independently.

## Verification plan before any merge

1. Add regression tests for F-01 through F-04.
2. Test schema migration from an actual schema-v3 database fixture, not only fresh initialization.
3. Verify that every recorded query result has a same-session query and provider-compatible attribution.
4. Verify that counts are reconcilable: provider fetched hits, newly inserted session records, and human-reviewed relevant studies must be separate metrics.
5. Verify report invariants under out-of-order execution, provider partial failure, retries, skipped queries, duplicate DOI records, and late-arriving results.
6. Run CI on the final reconciled PR head and inspect the exact commit SHA and job logs.
7. Keep merge, deployment, scheduling, and external API expansion disabled until explicitly authorized.

## Decision

- F-01: `MODIFY — PRIORITY 1`
- F-02: `MODIFY — PRIORITY 2`
- F-03: `MODIFY — PRIORITY 2`
- F-04: `MODIFY — PRIORITY 2`
- Current PR #2: `HOLD pending regression coverage and independent review`
- No production or main-branch change is authorized by this review.


## Corrective implementation and verification — 2026-11-17

The four findings were corrected on the existing Draft PR #2 branch, not on `main`.

- PR: https://github.com/gmodrasa7-rgb/AUREN-9/pull/2
- Final head: `aefcffd617f54c5218acaa20576abf47ccee2bcb`
- Schema v5 adds an append-only query-resolution ledger.
- Failed/partial/skipped attempts require explicit, reasoned resolution; successful retry linkage preserves the original attempt.
- Stopping-gate recency now uses actual execution timestamps.
- Result insertion enforces query lifecycle and provider attribution.
- Provider-reported hit counts are no longer incremented again by manual result-row insertion.
- Regression suite covers recovery, skip disposition, execution ordering, provider/lifecycle guards, count integrity, and v4→v5 migration.

Final CI:
- GitHub Actions run #98 / ID `44065651817`: `SUCCESS`
- 18 unit tests passed.
- Python compilation passed for the three CLI modules.
- The preceding failed CI runs remain part of the history and are not erased.

Boundary:
- PR #2 remains Draft and unmerged.
- No `main` write, production DB migration, deployment, or scheduled execution occurred.
- The v4→v5 migration was tested against a synthetic v4 fixture; no user-held production database was available or changed.
