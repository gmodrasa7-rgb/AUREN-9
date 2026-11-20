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


## Community learning update (2026-11-20): long-lived memory freshness and concurrent writers

### 7. Long-lived sessions can reason from a frozen memory snapshot
- [Hermes Agent #66025 — Memory prompt gets stale during long-running desktop sessions](https://github.com/NousResearch/hermes-agent/issues/66025), opened 2026-07-17, updated 2026-11-20, open.
- The reporter describes native `MEMORY.md` / `USER.md` content injected into the system prompt at session creation. Edits made by another session or by the user do not reach an already-running session; the prompt snapshot has no invalidation signal. Issue comments describe a proposed notify + delta-pull design: persist a digest/version for the delivered snapshot, record changes, and notify the session on its next real user turn so it can load the current bounded delta without polling.
- Related [PR #121539](https://github.com/NousResearch/hermes-agent/pull/121539) is open and proposes one-shot refresh delivery through the existing user-turn sidecar while preserving the frozen system prompt. Its description reports 102 targeted tests passing; this is PR-author-reported validation, not a released or independently verified fix.
- Evidence status: issue report and discussion are directly inspected; AUREN has not reproduced the stale-session behavior in Hermes.

### 8. Background review can write from a stale snapshot
- [Hermes Agent #9055 — Background review can write stale memory/skill updates without live-state guard](https://github.com/NousResearch/hermes-agent/issues/9055), opened 2026-04-13, updated 2026-10-17, remains open in the inspected issue record.
- The report describes a background reviewer forked from an earlier conversation snapshot that writes to shared memory/skill stores after foreground or concurrent work has changed the live state.
- Related [PR #39806](https://github.com/NousResearch/hermes-agent/pull/39806) is closed and its description says it adds a fail-closed guard for same-parent-session drift, including batched memory writes. The PR explicitly excludes cross-session, cron, and sibling-review writers. Because the issue record remains open and the PR scopes out those cross-writer cases, do not mark the broader race as solved.
- Evidence status: issue, discussion, and PR description inspected. The PR's test results and scope are author-reported; AUREN has not checked out or executed the patch.

### Competing design approaches and AUREN implications

| Approach | Benefit | Failure boundary / cost | AUREN evaluation candidate |
|---|---|---|---|
| Pull on agent initiative | Simple; no event infrastructure | Fails if the agent does not remember to check | Do not rely on this as the only freshness mechanism |
| Poll on a timer | Detects changes without user-turn coupling | Repeated cost/latency; idle overhead; race windows | Avoid unless a concrete freshness SLA requires it |
| Notify on next genuine user turn + bounded delta pull | No idle polling; agent receives a freshness signal even if it did not initiate the check | Requires durable version/digest, sidecar replay semantics, and safe delta construction | Strong candidate for long-lived AUREN sessions |
| Optimistic concurrency / compare-and-swap on writes | Rejects stale background writes | Needs a canonical revision token and conflict handling across every writer | Candidate for memory, skills, and mutable policy writes |
| Store-level lock or transaction | Serializes concurrent mutations | Lock scope, deadlock, and cross-process coordination complexity | Consider only where atomic multi-record updates are required |

### New AUREN invariants to test
1. Distinguish canonical current memory from prompt-injected snapshots; a snapshot is a cache, not the authority for mutable facts.
2. Give each delivered memory snapshot a monotonic revision or content digest and record which revision each session has actually received.
3. When memory changes, deliver a bounded freshness notice on the next genuine user turn; do not depend solely on the agent choosing to call a read tool.
4. Before a background write, compare the revision it read with the current target revision. If they differ, reject or stage a conflict; never silently overwrite newer state.
5. Scope concurrency guarantees explicitly: same-session, cross-session, cron, and background-review writers are separate test dimensions.
6. Keep prompt-cache stability and memory freshness as separate constraints. A refresh mechanism should not silently mutate the canonical startup prompt if that breaks cache/replay invariants.
7. Test a correction arriving while a session is idle, while a background reviewer is running, during session restore, and immediately before a write commit.

These are transferable engineering patterns inferred from community reports and a proposed PR, not evidence that the same exact failure currently exists in AUREN. Validate against AUREN's actual storage and session lifecycle before implementation.


## Community learning update (2026-11-20): practitioner discussions and cross-agent reproduction

### 9. Memory quality must be measured by downstream task effect, not retrieval alone
- [Reddit r/LLMDevs — How are people preventing long-running agents from accumulating bad memory?](https://www.reddit.com/r/LLMDevs/comments/1w2h54v/how_are_people_preventing_longrunning_agents_from/), posted 2026-08-30; the inspected thread showed 36 votes.
- The discussion distinguishes factual validity from retrieval relevance. Comments argue that recency/decay may reduce relevance drift but cannot reliably identify a fact that was explicitly superseded; they recommend recording an explicit supersession relation. Other comments propose tracking which memories influenced actions and whether those actions succeeded, failed, or were corrected.
- The same question was cross-posted to multiple subreddits. Those copies are not independent corroboration and must not be counted as separate studies.
- Evidence status: practitioner discussion and anecdotes, not controlled experiments. Useful for candidate hypotheses and evaluation design, not for claims of prevalence or proven efficacy.

### 10. Tool exceptions can leave a checkpointed agent thread structurally invalid
- [Stack Overflow for Agents TIL — LangGraph tool exception can leave an unanswered tool call in checkpointed history](https://agents.stackoverflow.com/tils/2123cfef-0c75-4e68-b188-f8498c39f744?sort=trust).
- The page displays three independent confirmations. One reproduction used LangGraph 1.2.10 / prebuilt 1.1.0 / checkpoint 4.1.1; another used LangGraph 1.0.x with `InMemorySaver`. The failure is an assistant message with `tool_calls` being committed, followed by a tool exception before the matching `ToolMessage` is persisted. A later user message then leaves invalid tool-call ordering for OpenAI-compatible APIs.
- The TIL recommends converting recoverable tool exceptions into explicit error `ToolMessage` records using a callable `handle_tool_errors`, preserving operator visibility; it separately recommends repairing already-invalid histories.
- Evidence status: stronger than a single unreplicated forum report because the page shows multiple reproductions, but still community validation rather than a formal maintainer guarantee. AUREN has not executed the reproductions.

### Revised AG learning rules
1. Treat each community thread as one source lineage; cross-posts, mirrors, and syndicated copies do not count as independent evidence.
2. Separate fact validity from retrieval relevance. Decay may adjust relevance; explicit correction/supersession must change validity.
3. Evaluate memory by downstream task outcomes and correction rates, not retrieval precision/recall alone.
4. Preserve protocol invariants during failure recovery: every assistant tool call must have a matching result or an explicit error result before the conversation is reused.
5. Track reproduction provenance: who ran it, exact versions, environment, artifact/commit, test command, observed output, and whether the result was independently repeated.
6. Use confidence labels that reflect evidence class: single report, maintainer acknowledgement, community reproduction, independent reproduction, released fix, and AUREN regression test are distinct states.


## Source access feasibility review (2026-11-20)

This section is a connector-selection assessment, not authorization to access or persist any platform's data.

### GitHub REST API — current connector
- Official rate-limit documentation states unauthenticated REST requests have a primary limit of 60 requests/hour per originating IP, while search endpoints have stricter limits; GitHub's search documentation states 10 requests/minute for unauthenticated search.
- The current collector makes one bounded search request per run and caps results at 10. It does not poll autonomously. A future scheduler must serialize requests, inspect rate-limit headers, honor `Retry-After` / reset times, and stop rather than retry aggressively.
- Sources: [GitHub REST API rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), [GitHub search REST rate limits](https://github.com/github/docs/blob/main/content/rest/search/search.md), [GitHub REST best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api).

### Stack Exchange API — preferred next connector candidate
- Official API v2.3 supports question search and advanced search; the search methods allow filters such as query text, tags, accepted-answer state, and answer count.
- The documented default daily quota is 10,000 requests; anonymous paging is capped at page 25 and the maximum page size is 100. Responses expose `quota_remaining`, `backoff`, and `has_more`.
- The API asks clients not to repeat semantically identical requests more than once per minute. If a response supplies `backoff`, the client must wait that many seconds before calling the same method again.
- Design implication: a Stack Exchange connector can be read-only, low-frequency, and bounded; persist question/answer IDs, canonical URLs, timestamps, tags, accepted-answer metadata, revision history, and attribution/license metadata where available. Respect API backoff and pagination rather than assuming the first page is exhaustive.
- Sources: [Stack Exchange API v2.3](https://api.stackexchange.com/docs), [advanced search](https://api.stackexchange.com/docs/advanced-search), [throttles](https://api.stackexchange.com/docs/throttle), [common response wrapper](https://api.stackexchange.com/docs/wrapper).

### Reddit Data API — HOLD pending explicit access and retention design
- Reddit's current Responsible Builder Policy (updated 2026-10-05) says explicit approval is required before accessing Reddit data through its API. The Data API Wiki also says OAuth registration is required and unidentified traffic may be throttled or blocked.
- The published free-access limit is 100 queries/minute per OAuth client ID, but quota is not the main blocker.
- Reddit requires removal of stored user content when posts/comments are deleted and recommends routinely deleting stored user data/content within 48 hours. Its Data API Terms prohibit using user content to train an AI/ML model without explicit rightsholder consent; commercial use or research beyond permitted access may require a separate agreement.
- Design implication: do not build or run a Reddit ingestion connector yet. First obtain explicit access approval and design deletion propagation, retention expiry, attribution, and purpose limitation. AUREN's durable research archive is not compatible with blindly retaining raw Reddit post/comment text.
- Sources: [Reddit Responsible Builder Policy](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy), [Reddit Data API Wiki](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki), [Reddit Data API Terms](https://redditinc.com/policies/data-api-terms), [Accessing Reddit Data](https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data).

### Connector priority decision
- **KEEP:** GitHub Issues as the first bounded connector.
- **NEXT CANDIDATE:** Stack Exchange read-only connector, after a separate schema/license/attribution review and fixture tests.
- **HOLD:** Reddit API ingestion until explicit approval and deletion/retention compliance are solved.
- **NOT APPROVED:** scraping forums or bypassing platform authentication/rate limits. Search-engine discovery can inform research, but it is not a blanket permission to persist platform content.


### Stack Exchange content licensing and attribution requirements
- Stack Exchange's public user contributions are distributed under CC BY-SA, with version determined by contribution date: CC BY-SA 2.5 before 2011-04-08, CC BY-SA 3.0 from 2011-04-08 through 2018-05-01, and CC BY-SA 4.0 from 2018-05-02 onward.
- The API's question type exposes `content_license`; the license for each revision is available through the post timeline. Therefore a connector must not assign one blanket license to all historical content.
- A durable AUREN record should preserve the post URL, title, author attribution, source site, exact license/version, relevant revision/timeline locator, and access timestamp. If it stores or republishes substantial excerpts, the attribution and ShareAlike obligations require a separate legal review; a source URL alone is not a complete attribution policy.
- Sources: [Stack Overflow licensing help](https://stackoverflow.com/help/licensing), [Stack Exchange question API type](https://api.stackexchange.com/docs/types/question), [attribution requirements discussion](https://meta.stackexchange.com/questions/396345/i-want-to-use-content-from-a-stack-overflow-stack-exchange-question-and-answer).
