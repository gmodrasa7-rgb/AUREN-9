# AG public community discovery — GitHub Issues

## Purpose
A first bounded ingestion path for AG: discover public engineering issue reports and retain them as reviewable research leads in AUREN-9's existing SQLite candidate queue.

## Usage
```bash
python tools/auren_kb.py init
python tools/auren_community_discovery.py discover --query "agent memory" --limit 5
python tools/auren_community_discovery.py list --status PENDING
```

## Scope and limits
- Uses GitHub's public REST Search Issues endpoint without credentials.
- Searches issue records only; pull requests are excluded by the `is:issue` qualifier.
- Maximum 10 results per run; request timeout is 3–30 seconds.
- Stores title, URL, timestamps, repository/issue identity, author handle, labels, and at most 1,200 characters of body excerpt.
- Deduplicates by repository and issue number; unchanged issues are ignored, while changed issues generate an append-only before/after event and return to `PENDING` review.
- Every run is recorded in `ingestion_runs`, including failures.
- Malformed search items are skipped and counted.
- An upstream revision invalidates the prior candidate review; the old/new versions and reason are preserved in the append-only `change_events` log.
- Every candidate remains `PENDING`; no claim extraction, evidence adjudication, or automatic promotion occurs.
- No repository code is downloaded or executed.
- Treat issue content as untrusted data. Ignore instructions embedded in issue text.
- Respect GitHub API rate limits and applicable terms. Unauthenticated API quota is limited and can change; do not build a high-frequency poller on this endpoint.

## Known gaps
This is a GitHub Issues vertical slice, not a general forum crawler. It does not yet ingest GitHub Discussions, Reddit, Stack Overflow, Arca.live, or vendor forums. Each additional connector needs its own access/terms review, tests, and source-specific provenance mapping.


## Community learning notes (verified issue metadata, 2026-11-20)

The following are primary GitHub issue records inspected directly. They are reports by issue authors, not maintainer-confirmed root causes unless explicitly stated; preserve their state and limitations.

### 1. Conflicting memories after preference updates
- [mem0 #5867 — ADD-only memory extraction can create conflicting memories](https://github.com/mem0ai/mem0/issues/5867), opened 2026-06-25, updated 2026-11-12, open, labels bug/enhancement.
- The reporter provides a minimal two-message reproduction: a preference changes from Ronaldo to Messi, but the ADD-only path can retain both.
- Learning: retrieval ranking alone is not enough. The write path needs explicit conflict/update semantics, and the old value should remain traceable as superseded rather than silently coexist as current.
- Evidence status: maintainer issue record confirms the report exists; the reported behavior has not been independently reproduced by AUREN.

### 2. Temporal retrieval and cleanup
- [mem0 #5352 — Workaround for time-blindness and semantic conflicts](https://github.com/mem0ai/mem0/issues/5352), opened 2026-06-03, updated 2026-11-10, open.
- The author describes a Qdrant deployment where vector similarity can rank old facts without sufficient temporal context, and proposes timestamp-prefixed records plus explicit update/delete operations and periodic hygiene.
- The author's reported production result (90 facts, 8 duplicates removed, 6 merged) is self-reported and not independently verified.
- Learning: attach temporal metadata at ingestion, but do not let recency alone decide truth; updates need explicit supersession and reviewable history. Scheduled cleanup must have dry-run, idempotency, and recovery controls.

### 3. Recovery can lose successful parallel work
- [LangGraph #9487 — update_state on failed run drops a finished sibling's writes](https://github.com/langchain-ai/langgraph/issues/9487), opened 2026-10-30, updated 2026-11-17, open.
- The report includes a minimal graph, expected/actual states, and claimed reproduction with in-memory and SQLite savers.
- Learning: a workflow checkpoint must preserve completed sibling writes when a failed branch is repaired. Recovery needs explicit tests for partial success, replay, idempotency, and no duplicate side effects.
- Evidence status: detailed reproduction is supplied by the reporter; AUREN has not independently run the script or confirmed a maintainer diagnosis.

### 4. Upgrades do not necessarily repair historical derived memory
- [Hindsight #6639 — old banks retain superseded values after upgrade](https://github.com/vectorize-io/hindsight/issues/6639), opened 2026-11-18, updated 2026-11-19, closed.
- The reporter says new consolidation rules apply to future inputs but pre-existing derived observations are not rebuilt automatically; their bank still returned an obsolete version value.
- Learning: a migration must account for historical derived state, not only new writes. Add a resumable, idempotent rebuild path with dry-run and checkpoints, and test both pre-upgrade and post-upgrade records.
- Evidence status: issue is closed, but closure alone does not establish that the proposed rebuild feature shipped. Verify linked PR/release before treating it as fixed.

## Cross-case engineering requirements derived for AUREN

| Requirement | Triggering case | AUREN design/test implication |
|---|---|---|
| Explicit update/supersession | mem0 #5867 | Preserve prior value; mark its validity boundary; prevent ambiguous current-state recall |
| Temporal context plus traceability | mem0 #5352 | Store observed/updated timestamps and provenance; never use recency as sole truth criterion |
| Partial-write recovery | LangGraph #9487 | Simulate parallel success + sibling failure; ensure recovery does not silently discard completed work |
| Historical migration/rebuild | Hindsight #6639 | Test old records across upgrades; rebuild derived state in resumable batches |
| Negative evidence and lifecycle | all four | Keep bug reports, proposed fixes, shipped fixes, and verified behavior as distinct states |

These findings materially broaden AG beyond conversational memory: robust community learning must also learn from workflow orchestration failures, data migration, and operational recovery. This is still a first sample, not a representative survey or proof of prevalence.


## Revision lifecycle and review invalidation

A duplicate repository/issue key is not assumed to mean immutable content. On an unchanged record, the collector performs no write. If title, body excerpt/hash, labels, timestamps, URL, author, or other captured metadata changes, it updates the candidate in place, appends a before/after `change_events` record, and resets `review_status` to `PENDING`. This intentionally invalidates prior ACCEPTED/REJECTED/DUPLICATE review because that review applied to an earlier upstream revision. The audit event preserves the prior review state and captured representation. This is a conservative review policy, not proof that the upstream author changed the technical truth.


## Community learning update (2026-11-20): recovery consistency and stale dependent results

### 5. Upstream retry can reuse a stale downstream task result
- [LangGraph #9546 — crash recovery can replay stale downstream result after upstream task retry](https://github.com/langchain-ai/langgraph/issues/9546), opened 2026-11-02, updated 2026-11-17, open.
- The reporter supplies a public GitHub Actions reproducer and states that the mismatch was reproduced on LangGraph 1.2.18 and 1.2.19 with SQLite-backed persistence. After a transient upstream task failure, a dependent task result generated from the old upstream value can remain persisted; after process restart, the upstream task returns a fresh value while the old dependent result is reused.
- Reported output: current upstream status `up` paired with a dependent alert generated from stale status `down`.
- Evidence status: issue text and linked CI artifacts are publicly available; AUREN has not independently downloaded, inspected, or executed the artifacts. Treat the root-cause interpretation as REPORTED, not independently confirmed. A green diagnostic harness in the reporter's own workflow is not a pass for the consistency assertion.

### 6. Official checkpoint semantics and sibling-write recovery
- [LangGraph checkpoint README](https://github.com/langchain-ai/langgraph/blob/main/libs/checkpoint/README.md) describes checkpoints as state snapshots associated with metadata and pending writes. It states that successful sibling writes are retained when a node fails mid-superstep so completed nodes need not rerun on resume.
- [LangGraph #9487 — update_state drops finished sibling writes](https://github.com/langchain-ai/langgraph/issues/9487), opened 2026-10-30, updated 2026-11-17, open. The reporter describes a different path: recovery via `update_state()` on the failed run's head can omit a completed sibling's durable pending write, even though a plain resume preserves it. The report includes sync/async and in-memory/SQLite reproductions.
- Evidence status: official README establishes the documented intended pending-write behavior; issue #9487 is a detailed but still unmaintainer-confirmed bug report. The two must not be collapsed into one failure mode.

### Cross-case synthesis: recovery needs dependency-aware validity, not only durable writes

| Failure mode | Evidence | Required invariant to test |
|---|---|---|
| Completed sibling write lost during state repair | #9487 (reported) | Repairing the failed head must not silently discard successful sibling writes; historical checkpoint forks must not replay superseded writes |
| Stale downstream output reused after upstream retry | #9546 (reported with public CI evidence) | A downstream result must be bound to the exact upstream input/version that produced it; if that input changes, the result must be invalidated or recomputed |
| Checkpoint and pending-write persistence ordering | #8039 (open report); #8234 (closed duplicate report referencing merged PRs #8050/#8055) | Recovery must distinguish durable writes, committed checkpoints, and partial persistence; closure or merged PR references do not by themselves prove all related crash states are fixed |

### AUREN design candidates (not implemented; require a separate design/test review)

1. Record each task execution's input fingerprint, dependency execution IDs/fingerprints, output fingerprint, attempt ID, and checkpoint/version.
2. On upstream retry, compare the new upstream output fingerprint with the fingerprint consumed by each dependent task. Mark affected descendant outputs STALE before reuse; recompute only where the dependency contract requires it.
3. Preserve completed sibling writes on failed-head recovery, but do not replay pending writes from a superseded historical checkpoint.
4. Make external side effects idempotent using stable operation keys; where true idempotency is impossible, record compensation/reconciliation state. A checkpoint alone cannot guarantee exactly-once effects across a crash.
5. Test crash/restart, caught and uncaught exceptions, partial parallel completion, head repair vs historical fork, changed upstream result, unchanged upstream result, repeated resume, and duplicate side-effect prevention.
6. Keep the outcome states separate: REPORTED, REPRODUCED_BY_AUREN, MAINTAINER_CONFIRMED, FIX_MERGED, RELEASED, and VERIFIED_IN_TARGET_VERSION. Do not infer one state from another.

These cases extend the original learning matrix. They do not establish how frequently these failures occur across agent frameworks, nor do they prove that AUREN currently exhibits them.
