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

- Evaluation metrics expose source-cluster label coverage at k, labelled/unlabelled counts, claim-label coverage, and missing/unexpected claim labels. The strict whole-scope source-independence ratio is null unless all top-k sources are classified; a separate labelled-subset ratio remains available. Strict claim-label accuracy counts missing expected labels as incorrect; judged-subset accuracy and coverage are reported separately. A union accuracy additionally penalizes unexpected predicted claim IDs.
- Provider request coordination now uses a dedicated schema v8 lease table with a per-request UUID fencing token. Release is conditional on provider and token.
- HTTP 429 retry deadlines are persisted in shared SQLite state. HTTP-date delays are rounded up to avoid retrying early. Provider lease acquisition now has a bounded local wait budget and fails closed instead of blocking indefinitely.
- Any request URL containing a cursor parameter bypasses persistent response caching. API key aliases, access tokens, and mailto values are redacted from cached request URLs. Provider exception diagnostics remove complete URLs and query strings to prevent API-key and private-search-term leakage.
- Receipt validation now requires offset-aware ISO-8601 execution/retrieval timestamps for executed states, rejects retrieval before execution, enforces sequential page numbering, rejects booleans masquerading as integer counts, checks optional aggregate counts against page totals, and validates the syntax of optional SHA-256 response digests.
- Added adversarial unit tests for partial evaluation coverage, missing and unexpected claim labels, stale and concurrent lease ownership, bounded provider waits, OpenAlex cursor cache bypass, shared 429 backoff including the final local retry attempt, HTTP-date rounding, diagnostic redaction, malformed timestamps, page gaps, page-count mismatches, and response-digest syntax.

## Evidence and design references

- OpenAlex cursor paging and terminal-page semantics: https://help.openalex.org/api/paging/
- OpenAlex rate limits and Retry-After handling (documentation updated 2026-11-29): https://help.openalex.org/api/authentication/
- SQLite transaction semantics for BEGIN IMMEDIATE: https://www.sqlite.org/lang_transaction.html
- HTTP Retry-After semantics: https://www.rfc-editor.org/rfc/rfc9110.html
- Reward Hacking Benchmark, ICML 2026: https://proceedings.mlr.press/v306/thaman26a.html
- RewardHackingAgents: https://arxiv.org/abs/2603.11337
- GitHub Actions immutable action references: https://docs.github.com/en/actions/reference/security/secure-use

## Deliberate non-claims / remaining work

- Structural receipt validation does not prove that a provider actually returned the claimed records. SHA-256 syntax validation is not digest recomputation or authentication. Cryptographic provenance signatures and independently retained raw-response evidence remain future work.
- Fencing tokens prevent stale requests from releasing a newer lease. Lease acquisition is bounded, but a total wall-clock HTTP response deadline/lease heartbeat is not implemented. SQLite WAL-based coordination is same-host only; do not share this database as a multi-host distributed lock.
- This branch does not alter PR #53's target branch or reconcile the three main-only commits. In particular, the main-branch Discourse SSRF safety hold must be preserved during final integration.
- Prior PR #54 code/test head `4550f8eae76ad17a79ab97cf00e34627c34a0747` had push run `47809320467` and pull_request run `47809330946` SUCCESS (73 unit tests). This branch adds additional provider-safety and evaluation tests; its exact-head CI is required before promotion.
- The test history preserves earlier failures: a legacy schema-version expectation, a request lease/backoff edge case, and an initially incomplete strict-metric return structure were corrected and re-run.
- No database used by an end user was migrated; schema v8 is additive and is only exercised by tests.

## IVS-0R disposition

- Code changes: proposed on a separate branch.
- Canonical promotion: HOLD.
- Main merge: HOLD pending ancestry reconciliation, CI success, migration testing, and independent review.
