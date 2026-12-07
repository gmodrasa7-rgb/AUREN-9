# IVS-0R PR #53 Integrity Patch

Date: 2026-12-07
Base commit: `44c2f1bbc50d6a8a5c643b1e0d2c5815e634c35d`
Branch: `fix/pr53-integrity-20261207`

## Scope

This branch is intentionally based on the exact PR #53 head and contains only additive corrections to its retrieval metrics, receipt gate, provider cache/pacing, and schema. It is intended to be reviewed as a stacked change against `feature/web-research-reliability-v1-20261203`, not merged directly to main.

## Changes

### Retrieval evaluation

- Adds source-cluster label coverage.
- Preserves a labelled-subset independence ratio as a separately named diagnostic.
- Returns the whole evaluated-set independence ratio only when every top-k retrieved source has a cluster label; otherwise the strict metric is null.
- Adds claim-label coverage, judged-subset accuracy, strict accuracy over all expected labels, missing-label count, and unexpected-label count.
- Missing expected labels reduce strict claim accuracy rather than disappearing from the denominator.

### Receipt validation

- Parses execution and retrieval timestamps as timezone-aware ISO 8601.
- Rejects malformed or timezone-naive timestamps.
- Rejects retrieval timestamps earlier than execution timestamps.
- Requires page numbers to be unique, contiguous, and start at one.
- Optionally checks that aggregate returned_count equals the sum of page counts.
- Validates the syntax of an optional SHA-256 source-response digest.

A digest's syntax is not proof of authenticity: this validator does not fetch the response bytes, recompute the digest, or authenticate the issuer. A signed attestation or independent evidence store is still required for provenance authenticity.

### Provider request/cache integrity

- Disables cache reuse for every cursor-bearing request, including OpenAlex.
- Introduces schema v8 table `provider_request_state_v2` with per-request lease tokens.
- Lease release is conditional on matching the request's token, preventing a stale request from releasing a newer lease.
- HTTP 429 Retry-After is propagated to the shared provider `next_allowed_at`, including when the final retry attempt fails.
- The original v7 table is retained; the v8 migration is additive and idempotent.

## Regression tests

Added:
- `tests/test_provider_lease_integrity.py`
- tests for unlabelled source-cluster coverage and missing claim labels in `tests/test_retrieval_evaluation.py`
- tests for malformed timestamps, timestamp ordering, page gaps, returned-count mismatch, and digest syntax in `tests/test_research_receipts.py`

## Known limitations / HOLD

- Tests have been authored but have not yet run in GitHub Actions on this branch.
- The SHA-256 receipt field is syntax-checked only; signature verification and external tamper-evident anchoring are not implemented here.
- A fixed lease duration is used. A heartbeat/renewal protocol is not implemented; the lease is bounded beyond the configured per-request HTTP timeout.
- OpenAlex cursor pagination requires a free API key beyond the first page according to current provider documentation. This patch avoids caching cursor pages but does not supply or provision an API key.
- No provider live-crawl, quota, or data completeness claim is made.
- Schema upgrade/restore from every historical user database still requires separate migration-path testing.
- This patch does not alter main or merge PR #53.

## Verification gates

1. Run the complete unit-test suite and Python compilation on this exact head SHA.
2. Confirm schema v7 to v8 upgrade and repeat application on a copied v7 database.
3. Confirm lease token race test and cross-process 429 shared-backoff test.
4. Independently inspect CI logs and exact commit SHA.
5. Only then consider merging this stacked PR into PR #53's feature branch.
