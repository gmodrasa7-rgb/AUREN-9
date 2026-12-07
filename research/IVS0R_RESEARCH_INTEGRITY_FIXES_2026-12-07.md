# IVS-0R Research Integrity Fixes — 2026-12-07

## Scope and provenance

This branch is based on PR #53 head `44c2f1bbc50d6a8a5c643b1e0d2c5815e634c35d`, not on `main`.
It is intentionally a stacked corrective branch. It does not modify `main`, PR #53, or the canonical database in any deployed environment.

## Findings verified in source

1. `tools/auren_eval.py` reports source-independence and claim-label accuracy only over labelled/judged subsets. Without explicit coverage fields, partial review can be mistaken for complete review.
2. `tools/auren_discovery.py` previously used provider-wide lease release without request ownership, allowing a stale request to clear a newer request's lease.
3. HTTP 429 `Retry-After` was handled per process; a shared database backoff was absent.
4. Cursor response cache bypass was restricted to Crossref, while OpenAlex cursor requests could enter the persistent cache.
5. `tools/auren_receipt.py` checked page-number duplication but did not enforce timezone-aware ISO-8601 timestamps, timestamp ordering, sequential page numbers, or optional aggregate page-count consistency.

## Changes in this branch

- Evaluation metrics now expose source-cluster label coverage at k, labelled/unlabelled counts, claim-label coverage, and missing/unexpected claim labels. Existing accuracy and independence metrics are retained with their labelled-subset meaning.
- Provider request coordination now uses a dedicated schema v8 lease table with a per-request UUID fencing token. Release is conditional on provider and token.
- HTTP 429 retry deadlines are persisted in shared SQLite state. A delay longer than 60 seconds is persisted and surfaced to the caller rather than sleeping indefinitely or retrying early.
- Any request URL containing a cursor parameter bypasses persistent response caching.
- Receipt validation now requires offset-aware ISO-8601 execution/retrieval timestamps for executed states, rejects retrieval before execution, enforces sequential page numbering, rejects booleans masquerading as integer counts, and checks optional aggregate counts against page totals.
- Added adversarial unit tests for partial evaluation coverage, stale lease release, token-matched release, OpenAlex cursor cache bypass, shared 429 backoff, long Retry-After handling, malformed timestamps, page gaps, and page-count mismatches.

## Evidence and design references

- OpenAlex cursor paging and terminal-page semantics: https://help.openalex.org/api/paging/
- OpenAlex rate limits and Retry-After handling (documentation updated 2026-11-29): https://help.openalex.org/api/authentication/
- SQLite transaction semantics for BEGIN IMMEDIATE: https://www.sqlite.org/lang_transaction.html
- HTTP Retry-After semantics: https://www.rfc-editor.org/rfc/rfc9110.html
- Reward Hacking Benchmark, ICML 2026: https://proceedings.mlr.press/v306/thaman26a.html
- RewardHackingAgents: https://arxiv.org/abs/2603.11337
- GitHub Actions immutable action references: https://docs.github.com/en/actions/reference/security/secure-use

## Deliberate non-claims / remaining work

- Structural receipt validation does not prove that a provider actually returned the claimed records. Cryptographic provenance signatures and independently retained raw-response evidence remain future work.
- Fencing tokens prevent stale requests from releasing a newer lease. The lease TTL is bounded relative to the configured HTTP timeout; a total wall-clock request deadline/lease heartbeat is not implemented.
- This branch does not alter PR #53's target branch or reconcile the three main-only commits. In particular, the main-branch Discourse SSRF safety hold must be preserved during final integration.
- First CI run exposed one legacy migration test hard-coded to expect schema v7. The test was updated to expect v8; the subsequent push and pull_request CI runs both passed for the final branch head.
- Validated code-and-test head: `652f75dc2df79561d3403ad882315a903beee408`; 71 unit tests passed and Python compilation passed. A documentation-only follow-up commit was then added; CI for that final documentation commit is checked separately.
- No database used by an end user was migrated; schema v8 is additive and is only exercised by tests.

## IVS-0R disposition

- Code changes: proposed on a separate branch.
- Canonical promotion: HOLD.
- Main merge: HOLD pending ancestry reconciliation, CI success, migration testing, and independent review.
