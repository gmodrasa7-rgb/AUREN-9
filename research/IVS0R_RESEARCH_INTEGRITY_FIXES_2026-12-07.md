# IVS-0R Research Integrity Fixes — 2026-12-07

## Scope and provenance

Original development lineage: PR #53 head `44c2f1bbc50d6a8a5c643b1e0d2c5815e634c35d`, followed by PR #54 and PR #58.

The current integration candidate is PR #60, created from the then-current `main` commit `cb410df5249909a83f89b3dbe9ee6e00b188add6`. The final source-tree state was copied into a clean-main branch to avoid merging the old 171-commit divergent history. This is a code-port/integration candidate, not a database migration or proof of deployed behavior.

## Findings verified in source

1. `tools/auren_eval.py` reports source-independence and claim-label accuracy only over labelled/judged subsets. Without explicit coverage fields, partial review can be mistaken for complete review.
2. `tools/auren_discovery.py` previously used provider-wide lease release without request ownership, allowing a stale request to clear a newer request's lease.
3. HTTP 429 `Retry-After` was handled per process; a shared database backoff was absent.
4. Cursor response cache bypass was restricted to Crossref, while OpenAlex cursor requests could enter the persistent cache.
5. `tools/auren_receipt.py` checked page-number duplication but did not enforce timezone-aware ISO-8601 timestamps, timestamp ordering, sequential page numbers, or optional aggregate page-count consistency.

## Changes in this branch

- Evaluation metrics expose source-cluster label coverage at k, labelled/unlabelled counts, claim-label coverage, and missing/unexpected claim labels. The strict whole-scope source-independence ratio is null unless all top-k sources are classified; a separate labelled-subset ratio remains available. Strict claim-label accuracy counts missing expected labels as incorrect; judged-subset accuracy and coverage are reported separately.
- Provider request coordination now uses a dedicated schema v8 lease table with a per-request UUID fencing token. Release is conditional on provider and token.
- Discovery validates provider adapter tuple shape and candidate record fields/URLs; malformed or unsafe records are counted and force PARTIAL rather than being silently skipped as success. Provider exception and URL diagnostics redact API keys, mailto values, tokens, passwords, and URL userinfo.
- HTTP 429 retry deadlines are persisted in shared SQLite state. A delay longer than 60 seconds is persisted and surfaced to the caller rather than sleeping indefinitely or retrying early.
- Any request URL containing a cursor parameter bypasses persistent response caching.
- Receipt validation now requires offset-aware ISO-8601 execution/retrieval timestamps for executed states, rejects retrieval before execution, enforces sequential page numbering, rejects booleans masquerading as integer counts, checks optional aggregate counts against page totals, and validates the syntax of optional SHA-256 response digests.
- Added adversarial unit tests for partial evaluation coverage, missing claim labels, stale lease release, token-matched release, OpenAlex cursor cache bypass, shared 429 backoff including the final local retry attempt, long Retry-After handling, malformed timestamps, page gaps, page-count mismatches, response-digest syntax, malformed provider records, adapter return shape, secret redaction, and persisted-error redaction.

## Evidence and design references

- OpenAlex cursor paging and terminal-page semantics: https://help.openalex.org/api/paging/
- OpenAlex rate limits and Retry-After handling (documentation updated 2026-11-29): https://help.openalex.org/api/authentication/
- SQLite transaction semantics for BEGIN IMMEDIATE: https://www.sqlite.org/lang_transaction.html
- HTTP Retry-After semantics: https://www.rfc-editor.org/rfc/rfc9110.html
- Reward Hacking Benchmark, ICML 2026: https://proceedings.mlr.press/v306/thaman26a.html
- RewardHackingAgents: https://arxiv.org/abs/2603.11337
- GitHub Actions immutable action references: https://docs.github.com/en/actions/reference/security/secure-use

## Follow-up safety hardening — 2026-12-07

A second audit identified three residual implementation risks and one metric gap:

1. HTTP-date `Retry-After` conversion truncated fractional remaining seconds. It now rounds upward to avoid retrying before the server's requested delay.
2. Provider lease acquisition could wait indefinitely on a far-future shared backoff or stale lease. It now has a monotonic local wait budget (60 seconds by default) and fails closed rather than blocking indefinitely or issuing an early request.
3. Provider error diagnostics redacted configured credentials but could retain private search terms in URL paths/query strings. Persisted diagnostics now retain only the URL origin.
4. Claim-label accuracy exposed missing labels but did not penalize extra predicted claim IDs in one aggregate. A union accuracy metric now counts both missing and unexpected IDs as incorrect; judged-subset and expected-only metrics remain separately available.

Additional tests cover HTTP-date rounding, bounded lease waiting, concurrent lease ownership, private-query redaction, and union claim accuracy.

SQLite boundary: provider lease coordination is limited to processes using the same local database host. SQLite WAL is not a cross-host distributed lock; multi-device coordination requires a separate service or architecture.

## Workflow supply-chain regression guard

- Added `tools/verify_actions_pins.py`, which checks workflow and local composite-action `uses:` references for full 40-character commit SHAs.
- Added unit tests proving mutable tags fail, full SHAs pass, and local/Docker actions are handled separately.
- CI now runs the verifier before the main unit-test suite.
- The first adversarial test found that the verifier missed YAML list-item syntax (`- uses:`). The matcher was corrected to cover both `uses:` and `- uses:`; the failing run is retained.
- Added weekly Dependabot updates for the GitHub Actions ecosystem so pinned dependencies receive reviewable update PRs.
- This complements, rather than replaces, the full-SHA pins. GitHub workflow dependency lockfiles provide transitive dependency locking, but availability/enforcement is account-policy dependent; no Enterprise-only control is assumed here.

## Deliberate non-claims / remaining work

- Structural receipt validation does not prove that a provider actually returned the claimed records. SHA-256 syntax validation is not digest recomputation or authentication. Cryptographic provenance signatures and independently retained raw-response evidence remain future work.
- Fencing tokens prevent stale requests from releasing a newer lease. The lease TTL is bounded relative to the configured HTTP timeout; a total wall-clock request deadline/lease heartbeat is not implemented.
- The clean-main integration candidate retains the current `main` tree as its base, including main-only commits and the existing Discourse SSRF safety implementation; the clean-main port does not overwrite `tools/auren_community_discovery.py`. Re-check this boundary if the integration diff changes.
- CI on original provider-hardening code/test head `53d28071751cebca117bc9f327ddf2db7a70f285`: GitHub Actions push run `47810151124` SUCCESS and pull_request run `47810161943` SUCCESS; 77 unit tests passed and Python compilation passed.
- The test history preserves earlier failures: a legacy schema-version expectation, a request lease/backoff edge case, a missing skipped-counter initialization, and an incomplete strict-metric return structure were corrected and re-run. This follow-up also preserved two test failures: an outdated expectation that redacted diagnostics retain a `[REDACTED]` marker, and the initial pin verifier missing `- uses:` syntax; both tests/implementation were corrected and re-run.
- No database used by an end user was migrated; schema v8 is additive and is only exercised by tests.

## IVS-0R disposition

- Code changes: staged in clean-main PR #60; source-tree read-back matched all 40 tracked files from the original v3 stack.
- Canonical promotion: HOLD pending independent review and migration rehearsal.
- Final provider safety hardening v3 head `603d7f2b740b3b748627e35faaab516cd976de24`: push run `47811597240` SUCCESS and pull_request run `47811586959` SUCCESS; 84 unit tests passed, action-pin verifier passed, and Python compilation passed.
- Clean-main integration PR #60 CI: final tested head `5572a153bfde953ff80d30ba7ad51da353440a53`, run `47816486746` SUCCESS; 97 unit tests passed, immutable Action SHA verifier passed, and `compileall` passed.
- Synthetic migration from the exact main schema-v3 fixture to schema v8 passed with preservation checks for existing records, FTS, integrity and foreign keys. Synthetic backup/verify/restore and legacy v1 manifest compatibility also passed. No live user database was migrated.
- Main merge: HOLD pending independent code review and a separate migration/recovery rehearsal against a disposable copy of the current database.


## 2026-12-07 follow-up: backup provenance and final clean-main verification

A follow-up audit found that the existing `tools/auren_backup.py` wrote SQLite `PRAGMA user_version` into the manifest field named `schema_version`. AUREN's actual migration ledger is `schema_migrations`, so an AUREN database could be recorded as schema version 0 despite having migrations through v8.

Corrective change staged in PR #60:
- Backup manifest format v2 now records the maximum `schema_migrations.version` as `schema_version` and records `PRAGMA user_version` separately as `sqlite_user_version`.
- Generic SQLite databases without the AUREN migration table fall back to `user_version` and are explicitly marked `schema_migrations_present=false`.
- Verifier accepts legacy manifest v1 using its original `user_version` semantics; v2 verifies both values.
- Added synthetic AUREN schema-v8 backup/verify/restore test and legacy-v1 compatibility test.
- Updated README and database README from stale schema v3/v7 labels to v8, documented backup/restore commands and local-only limitation.
- CI compiles all files under `tools/` with `compileall`, not only a hand-picked list.

Final clean-main PR #60 head `5572a153bfde953ff80d30ba7ad51da353440a53`:
- 31 changed files at the PR #60 integration snapshot; branch is based directly on current main, with no divergent 171-commit ancestry merge. Commit-ahead counts are live branch metadata and are intentionally not frozen in this document.
- GitHub Actions run `47816486746` SUCCESS.
- 97 unit tests passed, including exact schema-v3-to-v8 preservation and backup-manifest compatibility; immutable-action verifier passed; all Python tools compiled.
- PR #60 is marked ready for review. At the 2026-12-07 live connector check it remained open with zero submitted reviews and zero inline review threads. Main merge is still HOLD pending independent approval and a disposable-copy migration/restore rehearsal. No user database or Google Drive data was accessed or changed.

### Corrected current status
- Source-tree comparison against original v3 stack: all 40 tracked source files matched at the earlier read-back point; later changes in this clean-main branch are additive audit corrections described above.
- Current clean-main CI: run `47816486746`, 97 tests, success.
- Canonical promotion: HOLD.
- Real user DB migration/restore: NOT RUN.
- Google Drive backup/synchronization: NOT AVAILABLE (connector disabled by administrator).


### Repository protection check

- GitHub branch metadata: `AUREN-9/main protected=false`; `Ioniq6-AG/main protected=false`; `project-intersection-public/main protected=true`.
- GitHub documentation supports required pull-request reviews, required status checks, conversation resolution, signed commits, linear history, and force-push/deletion restrictions for protected branches.
- The current GitHub connector can read protection metadata but exposes no branch-protection mutation action; AUREN-9 and Ioniq6-AG branch protection remain an owner/admin configuration task. Do not imply that this was applied.
