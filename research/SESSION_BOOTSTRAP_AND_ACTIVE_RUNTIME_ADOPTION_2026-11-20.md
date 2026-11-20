# AUREN Session Bootstrap and Active Runtime Adoption

Date: 2026-11-20  
Status: IMPLEMENTATION PROPOSAL / adapter integration not yet deployed  
Branch: `research/session-bootstrap-recovery-20261120`  
Dependency: PR #26 permanent-first constitution

## 1. Why this layer exists

The permanent-first constitution is only useful across sessions if the next invocation can recover the exact state and reject stale or conflicting inputs. This change adds a standard-library-only SQLite event ledger and a fail-closed bootstrap validator.

The implementation deliberately separates:
- **Policy and state contract**: the versioned manifest and task/closeout records.
- **Bootstrap engine**: validates a fresh runtime snapshot against pinned policy, artifacts, branch, dependency PRs, and CI.
- **Trusted adapter**: still required to obtain that snapshot from GitHub and any other canonical state source.
- **Scheduler/worker**: still required to invoke bootstrap without a user opening a chat.

## 2. Research and engineering precedents

- LangGraph persistence distinguishes thread-scoped checkpoints from cross-thread stores. Its documentation explicitly warns that in-memory savers do not persist across process restarts; production continuity needs a persistent checkpointer. https://docs.langchain.com/oss/python/langgraph/persistence
- Temporal durable execution records ordered event history and replays it after worker/process failure; completed activities are not blindly repeated. https://docs.temporal.io/durable-execution
- GitHub Actions scheduled workflows run from the default branch, can be delayed or dropped under load, and may stop when the workflow actor is deprovisioned. They are not an unconditional always-on worker. https://docs.github.com/en/actions/how-tos/troubleshoot-workflows
- GitHub's event documentation states scheduled workflows execute from the default branch and public repositories can have scheduled workflows disabled after 60 days of inactivity. https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows

These precedents support persistent state + append-only history + deterministic recovery checks. They do not prove that AUREN has a running worker or that a GitHub schedule would be sufficiently reliable for critical actions.

## 3. Implemented in this branch

- `tools/auren_session_bootstrap.py`
  - Requires a fresh, complete runtime snapshot.
  - Checks repository/default branch/expected branch/base SHA.
  - Checks pinned canonical policy artifacts by exact blob SHA.
  - Checks dependency PR head/base/state/draft/merged values.
  - Blocks stale state versions, unresolved conflicts, missing evidence fields, and non-success CI.
  - Persists each session start or blocked bootstrap in SQLite.
  - Uses stable session IDs and rejects a replay with different input.
  - Appends immutable event records; SQLite triggers reject update/delete of session events.
  - Recovers interrupted sessions after process restart.
  - Requires closeout to classify every recovered open task, preserve all previously known failures, record permissions, list unresolved items and next actions.
  - Rejects `PERSISTED_AND_VERIFIED` unless independent readback and passing tests are explicitly recorded.
  - Makes identical closeout retries idempotent and rejects conflicting closeouts.
- `tests/test_auren_session_bootstrap.py`
  - Synthetic tests for missing state, stale SHA, stale artifact, PR drift, CI pending, conflict, duplicate start, interrupted session, failure omission, incomplete task classification, unverified promotion, idempotent closeout, and append-only history.
- `tools/auren_session_start.py`
  - Adds a host-callable bootstrap entry point (`python -m tools.auren_session_start`).
  - Requires `AUREN_MANIFEST_SHA256` from deployment configuration outside the manifest; missing or mismatched pin blocks before network access.
  - Uses a configurable durable SQLite path (`AUREN_SESSION_DB`) and stable optional `AUREN_SESSION_ID`; otherwise creates a new session ID.
  - This is a callable entry point, not an automatic ChatGPT startup hook. The host must invoke it and preserve the database path.
- `tools/auren_github_snapshot.py`
  - Read-only GitHub REST adapter: fetches repository default branch, current branch head, current PR, dependency PR metadata, required artifact blob SHAs, and latest check-run state.
  - Confirms branch HEAD equals the current PR HEAD; rejects branch/PR disagreement, missing required response fields, and truncated check-run pages.
  - Supports public unauthenticated GETs or an optional host-provided `GITHUB_TOKEN`; never calls write endpoints and never prints credentials. Supports both feature-branch/current-PR manifests and main-branch runtime manifests without a current PR.
  - Collapses repeated check runs to the latest attempt per check name; no checks or incomplete checks are not success.
- `state/session_manifest.main.template.json`
  - Post-merge main-branch runtime profile template with no current-PR dependency. It is not active and must not be used until the policy artifact SHAs are verified on `main` and the PR stack is merged in order.
- `state/session_manifest.json`
  - Versioned state manifest pins PR #26, PR #27 as the current PR, exact blob SHAs for the permanent-first constitution/template, known failures, open tasks, and read-only permission declaration.
- `tests/test_auren_github_snapshot.py`
  - Synthetic adapter tests for accepted snapshots, branch/PR drift, no-check pending, latest check attempt selection, failed checks, truncated check-run pages, and invalid manifest.
- Bootstrap validation now rejects write/execute permissions and requires read permission.

## 4. Current runtime verification

Observed on 2026-11-20:
- PR #26 is open and Draft, not merged.
- PR #26's policy and task template are present on its branch and independently read back.
- PR #26's GitHub Actions `unittest` check completed successfully (run 44671238319).
- The repository's default-branch automation README says scheduled discovery and hosted/background service are not implemented.
- The default-branch test workflow is triggered by push to main, pull request to main, or manual dispatch; it has no `schedule` trigger.
- The PR branch workflow also runs tests on pull requests; this is CI, not a persistent personal-assistant worker.
- Latest PR #27 CI run 44672742366 completed successfully: 193 total unit tests. This includes the bootstrap ledger, GitHub adapter, pinned-manifest entry point, and regression cases. The adapter is still only tested against synthetic HTTP responses; it does not verify live private-repository execution or cross-session AUREN runtime.


### Separate ChatGPT scheduled automation status (verified 2026-11-20)

- Two saved tasks are enabled: `하루 통합 점검과 능동적 개선` (daily; last run completed 2026-11-20 07:32 KST; next run 2026-11-21 07:00 KST) and `매주 선행연구 포화도 감사` (weekly; next run 2026-11-23 14:00 KST; last recorded run 2026-10-21).
- Both saved prompts were updated to include the permanent-first/session-continuity rules and then read back to verify the saved text. Their existing schedules and enabled state were preserved.
- These are ChatGPT scheduled tasks, not an AUREN-9 worker. The daily task has a recent completed run; the weekly task's last recorded run is older and needs its next scheduled execution to confirm current reliability.
- OpenAI's current Help Center states that eligible Free users may have up to three active tasks, with recurring tasks no more than daily and flexible timing; event-triggered tasks are unavailable on Free and Go. https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt
- Therefore scheduled daily/weekly proactive work is available, but event-driven wakeups and continuous always-on monitoring are not established for this Free account.

## 5. What is not yet implemented

- The read-only GitHub adapter now exists and passes synthetic API tests. The repository is private; the current ChatGPT connector session can read it, but does not expose its GitHub credential to the Python/CLI runtime. Therefore the adapter itself has not yet been executed against the live API. A trusted host must provide a narrowly scoped read-only token or run it inside GitHub Actions with the job-scoped `GITHUB_TOKEN`.
- The GitHub API supports public unauthenticated reads, but this repository is private. The adapter's optional token is therefore operationally required in this repository's current visibility setting. The CLI refuses to start without an externally pinned manifest SHA-256.
- No startup hook invokes `SessionLedger.start` automatically when a ChatGPT or AUREN session begins.
- No AUREN-9-owned scheduler, heartbeat, background worker, event subscription, notification channel, or always-on service. The CLI entry point is callable by a host but is not automatically invoked by ChatGPT or GitHub. Separate ChatGPT scheduled automations are configured (see below), but they do not execute this repository's bootstrap engine.
- No ChatGPT native memory or cross-chat runtime integration.
- No Google Drive independent backup/restore integration.
- The SQLite ledger is tamper-evident only through append-only application/trigger constraints; a database owner can still replace the file or alter schema/triggers. It is not cryptographic external immutability.
- The development manifest is intentionally pinned to this dependency branch. It must be reviewed and advanced when the PR stack changes. The separate main-branch template is inert until the policy and implementation PR stack is merged and the exact artifact blob SHAs are reverified on `main`.

## 6. Permission and action boundary

This module only validates and records state. It does not call GitHub, write files outside its configured SQLite database, schedule jobs, notify anyone, or execute tools. A future adapter must separately authenticate source identity, bind exact action arguments and tool definitions, and pass through the execution-assurance capability gate. Unknown external outcomes must be reconciled before retry.

## 7. Acceptance criteria for true persistent/active operation

Do not label AUREN as permanently active until all of the following are demonstrated:
1. A trusted adapter builds a fresh snapshot from authoritative sources.
2. Startup automatically runs bootstrap and blocks on stale/missing/conflicting state.
3. A durable store survives process restart and a restore test succeeds.
4. Interrupted sessions recover without duplicating completed external effects.
5. Closeout is automatically written and re-read by the next session.
6. A real scheduler/worker has observable heartbeat, last-run, error, retry, and disable state.
7. A controlled test demonstrates a scheduled invocation after the user closes the chat.
8. All external actions remain permission-gated and independently verified.

Until then, this branch provides a persistent bootstrap/closeout primitive, not a deployed autonomous assistant.

## 8. Decision

- **KEEP**: persistent bootstrap ledger and fail-closed validation.
- **HOLD**: automatic ChatGPT startup integration, background scheduling, event monitoring, and notifications.
- **UNSUPPORTED**: claim that AUREN is currently always-on or can act between conversations.

Next action: execute the new CLI against live PR metadata from a controlled host with an externally pinned manifest digest and durable database path. Then verify process-restart recovery and cross-session closeout before considering a scheduler.
