# AUREN-9 Web Research Execution Standard v2

Status: operational specification; not a claim that all controls are implemented in code.
Applies to: web research sessions, OpenAlex/Crossref discovery, GitHub and official-document investigations, and manually gathered web evidence.
Compatibility: additive to the existing v3-v8 knowledge schema and the v1 reliability/evaluation documents. No schema migration is authorized by this document.

## 1. Non-negotiable distinctions

Never collapse these dimensions:

- Search execution: PLANNED, RUNNING, SUCCEEDED, PARTIAL, FAILED, NOT_RUN, BLOCKED.
- Evidence assessment: OBSERVED, CONFIRMED, INFERRED, HYPOTHESIS, UNVERIFIED, REFUTED, SUPERSEDED.
- Claim assessment: SUPPORTED, REFUTED, MIXED, UNRESOLVED.
- Overall research coverage: COMPLETE, PARTIAL, NOT_ASSESSED.
- Source status: provider observation versus canonical human-reviewed status.

A successful HTTP response is not a successful search. A zero-result response is not evidence of absence unless the provider confirms the query completed and all pages/cursors were exhausted. A completed search is not proof of literature saturation. A retrieved citation is not proof that it supports the attached claim.

## 2. Search receipt: minimum record for every query

Preserve one append-only receipt per query with:

1. Session ID, query ID, protocol version, scope, research question, inclusion/exclusion criteria, and cutoff timestamp.
2. Exact query string as executed; query role; provider/platform; language/region; filters; sort order; and any query transformations.
3. Execution timestamp with timezone, provider/API version where available, HTTP/result status, requested and returned counts, page/cursor sequence, and whether pagination was exhausted.
4. Provider completeness signal (for example incomplete_results or more_results_available), truncation indicators, retry count, rate-limit response, and exact failure reason.
5. Result identifiers and canonical URLs; retrieval timestamp; publisher-reported publication/update date separately; content hash where lawful and technically available.
6. The operator/tool/model version and prompt/configuration for AI-assisted discovery, screening, extraction, or adjudication.
7. Reviewer decisions, overrides, exclusion reasons, and the time/person or process that made each decision.

Never overwrite a failed receipt with a later success. Record a new attempt and link it to the earlier attempt. Retain original provider exports where permitted; otherwise retain identifiers, metadata, hashes, and retrieval details.

## 3. Completion state rules

- SUCCEEDED: provider execution succeeded, provider completeness is explicitly true or the provider has no completeness signal and the bounded query is known to be complete, all available pages/cursors were exhausted, and no truncation/partial-result warning remains.
- PARTIAL: any page/cursor remains, provider reports incomplete results, result truncation is possible, only some providers completed, a timeout/retry budget was exhausted after partial retrieval, or completeness cannot be established.
- FAILED: execution was attempted but produced no usable result due to a terminal error. Preserve status code, error class, and retry history.
- NOT_RUN: no execution occurred. Do not infer success from a prior run or another provider.
- BLOCKED: execution was intentionally prevented by permission, safety, privacy, or policy constraints.

An empty result set may be SUCCEEDED only when completion is verified. Otherwise it is PARTIAL or FAILED. The overall session cannot be COMPLETE if any in-scope planned query is PARTIAL, FAILED, NOT_RUN, or BLOCKED. Out-of-scope exclusions must be explicit and justified.

For cursor APIs, stop only when the provider's documented terminal condition is observed. For offset APIs, respect documented page limits and provider continuation signals. Do not infer that a maximum page or result count means the search is exhaustive.

## 4. Query plan: mandatory roles, chosen by domain

For non-trivial technical/scientific/factual investigations, plan and record:

- DISCOVERY: direct terms, canonical terminology, primary sources.
- SYNONYM: alternate names, acronyms, spelling variants, older terminology.
- COUNTER_EVIDENCE: failed replications, negative results, criticism, known limitations.
- ALTERNATIVE_HYPOTHESIS: competing mechanisms or explanations.
- VALIDATION: official documentation, original implementation, source code, raw data, or independent reproduction.
- BACKWARD_CITATION and FORWARD_CITATION: references cited by seed sources and later works citing them, when citation infrastructure exists.
- RECENCY_CHECK: latest official release, policy, issue, changelog, or publication for time-sensitive claims.

Not every query needs every role. Record a reason when a role is not applicable or cannot be executed. Search across independent source channels where possible: scholarly indexes, official primary sources, source repositories/issues, standards, and domain communities. Do not count mirrors or syndicated copies as independent confirmation.

## 5. Source identity, independence, and quality

For each source record:

- publisher/owner, author or organization, source type, publication date, last-updated date, retrieval date, stable identifier, and primary/secondary status;
- study/report identity and shared cohort/dataset identity where known;
- version, correction, retraction, replacement, or notice relationships;
- conflicts of interest and material methodological limitations when relevant.

Source independence is not the number of URLs. Multiple articles based on the same press release, dataset, author group, or underlying study may be one evidence cluster. If independence is unknown, label it UNKNOWN; do not assume independence.

Prefer original papers, official documentation, standards, raw datasets, release notes, and code over summaries. Community posts are useful for discovering failure modes and real-world reports, but must not be treated as official specification. Record contradictory sources rather than selecting the most convenient one.

## 6. Claim-to-evidence ledger

Break the answer into atomic, checkable claims. For each claim, record:

- claim ID and exact wording;
- status: SUPPORTED, REFUTED, MIXED, or UNRESOLVED;
- source IDs and precise locator (section, page, line, commit, issue, timestamp, or quoted passage);
- relation of each evidence item: SUPPORTS, REFUTES, or QUALIFIES;
- evidence type: direct observation, provider metadata, experiment, inference, or expert opinion;
- scope and conditions under which the evidence applies;
- counter-evidence and unresolved gaps.

A claim cannot be SUPPORTED without at least one directly relevant evidence item. A MIXED claim must retain both supporting and contradicting evidence. An UNRESOLVED claim must not be phrased as established fact. A citation that merely mentions the topic does not support the claim. Never cite a search-result snippet when the underlying source can be opened and checked.

For high-impact or contested claims, independently inspect the primary source and seek a second independent line of evidence. If only one source exists, state that limitation. Preserve exact short locators and hashes; do not store copyrighted full text unless lawful.

## 7. Search coverage and evaluation

Report separately:

- execution completeness: proportion of planned queries that reached verified terminal status;
- retrieval quality: precision@k, recall@k, MRR, nDCG, and known-seed recall;
- contradiction coverage: recall of a human-labelled counter-evidence set;
- source independence: evidence clusters represented, not raw URL count;
- claim support: proportion of answer claims with direct evidence and valid locators;
- citation quality: claim-source entailment judged by a human-labelled sample;
- operational reliability: timeout/error/partial rate, retries, cache hit rate, duplicate rate, latency, and cost;
- review quality: unresolved/overridden decisions and inter-reviewer agreement where multiple reviewers exist.

Keep benchmark version, sampling method, sample size, labels, evaluator version, and per-query results. Missing labels are NULL/NOT_MEASURED, never zero. Unjudged records are not irrelevant. Do not compare scores across different scopes, cutoffs, datasets, or label policies without qualification.

AUREN's current retrieval evaluator does not establish live-web recall, universal factual correctness, or citation entailment. It needs a manually labelled gold set and independent review before those metrics can be claimed.

## 8. Stopping rule

No fixed number of searches, zero-result queries, or repeated absence of new results proves saturation.

A human may mark coverage COMPLETE only after:
1. all in-scope planned query roles have terminal receipts;
2. all provider completeness and pagination signals have been resolved;
3. relevant seed works and known critical sources are recovered or their absence explained;
4. counter-evidence and alternative explanations were examined;
5. citation expansion was performed where applicable;
6. material conflicts, source dependence, and update/retraction status were reviewed;
7. remaining gaps and non-executed searches are listed.

Use PARTIAL when a material source channel is unavailable, a query is incomplete, or important evidence remains unreviewed. Use NOT_ASSESSED when no systematic coverage review occurred. A COMPLETE status describes the declared scope only; it is not a claim that all global literature or all web pages were found.

## 9. Failure and recovery protocol

For every failure record: observed symptom, exact triggering conditions, provider/tool, error response, impact on coverage, attempted recovery, result, and remaining uncertainty.

Recovery order:
1. retry only transient failures with bounded Retry-After-aware backoff;
2. resume from the last confirmed cursor/page, never restart silently;
3. use a second provider or independent source channel;
4. reformulate the query without erasing the original;
5. inspect primary sources directly where possible;
6. mark unresolved gaps PARTIAL/NOT_RUN rather than fabricating completion.

Detect repeated identical queries and reuse valid cached responses within the declared freshness window. Do not cache or reuse expired results as current evidence. Provider caching and local rate pacing do not prove provider completeness and do not coordinate separate devices/databases.

## 10. Security, privacy, and integrity

- Allowlist provider hosts; validate redirects and resolved addresses; block loopback, private, link-local, and cloud metadata ranges to mitigate SSRF and DNS rebinding.
- Redact API keys, tokens, cookies, and personal identifiers before persistence or logs. Do not place secrets in URLs when headers are supported.
- Keep private household, health, financial, and account data local unless the user explicitly authorizes the exact external transfer.
- Do not scrape authenticated or access-controlled content without authorization.
- Preserve append-only observations and adjudication history; corrections create new records, not silent rewrites.
- Pin CI actions by full commit SHA, test the exact head commit, and never carry a previous commit's green CI result forward.
- Back up databases before migration; verify integrity and foreign keys; do not migrate production databases from a draft PR.

## 11. Adversarial test coverage

Implemented and tested in the current branch:
1. Provider incomplete-results flag cannot coexist with SUCCEEDED.
2. Empty page with a next cursor cannot be SUCCEEDED.
3. Unexhausted pagination/timeout cannot be SUCCEEDED.
4. Missing execution or retrieval timestamp is rejected.
5. SUPPORTED/REFUTED/MIXED claims require corresponding linked evidence and precise locators.
6. An independence assertion requires a cluster ID and explicit human review for every evidence item; two URLs in one reviewed cluster are not independent corroboration. Missing human review is rejected.
7. Empty results pass only when provider completion is verified.
8. Duplicate attempt IDs are rejected.
9. PARTIAL with no recorded incompleteness reason is rejected.
10. Provider-count tests verify OpenAlex `meta.count` and Crossref `total-results`; an end-to-end test verifies an unexhausted provider count propagates PARTIAL to the session ledger.
11. Previous CI success cannot substitute for a current execution receipt.
12. Publication date and retrieval timestamp are stored as distinct fields.

Not yet implemented as automated tests or guarantees:
- verifying that a correction/retraction notice points to the correct original record across providers;
- treating absence from one database as an unknown rather than evidence of non-existence in every downstream workflow;
- benchmark handling that ensures missing human labels are never reported as zero across every evaluation export;
- validating semantic claim-source entailment, source study design, shared cohorts, or true independence beyond manually reviewed cluster IDs;
- durable automatic resume/checkpoint storage after process or device interruption; current OpenAlex/Crossref pagination is bounded by `--max-pages` and continuation is surfaced but not yet persisted as an append-only checkpoint.
- provider-specific pagination edge cases beyond the tested OpenAlex basic/cursor and Crossref cursor paths.

## 12. Current implementation boundary and next gates

Implemented in the current research branch (subject to its own CI and review): query/session history, OpenAlex/Crossref metadata discovery, bounded retries, local cache and request pacing, source snapshots/lineage/status observations, and an offline labelled retrieval evaluator.

Still not implemented or not proven:
- integration of the standalone receipt validator into live provider ingestion and the SQLite research-session ledger;
- general web-search/browser provider ingestion into AUREN;
- durable automatic resume/checkpoint storage for interrupted OpenAlex/Crossref jobs, plus pagination for other provider endpoints;
- automated claim-to-source entailment validation;
- a human-labelled, independently reviewed gold benchmark;
- source-independence labels at scale;
- scheduled source-status polling;
- distributed coordination across devices;
- measured recall/precision and operational gains on representative user tasks.

Do not describe these as solved until code, tests, and a reproducible run prove them. The standalone validator is a first implementation unit; the next safe unit is expiry-aware durable resume plus append-only receipt integration with the existing session ledger. OpenAlex/Crossref bounded pagination is implemented on this branch. No schema migration or automatic claim promotion is required for that step.


## 13. Current branch implementation note (2026-12-04)

OpenAlex and Crossref pagination has now been added on the isolated web-research reliability feature branch. OpenAlex uses basic page traversal without a key (bounded to 10,000 results) and cursor traversal when an API key is configured; Crossref uses cursor traversal and stops on the documented short-page/missing-cursor terminal signal. Both are bounded by `--max-pages` (default 5), and incomplete continuation remains PARTIAL. Crossref cursor responses bypass the persistent cache because cursor tokens expire after five minutes. The branch exposes continuation metadata but does not yet persist a durable resume checkpoint or append-only per-page receipt into SQLite. Corrective CI evidence: code/test head `5a1b64e963228a1f408d5f1446d2029567ec1a69` passed runs #504 and #505 (58 unit tests and Python compilation); audit-document head `9232746bef24335a0b6e5410921c9aa64a13f5c5` passed run #508 (58 unit tests and Python compilation). Earlier failed runs #486 and #500 remain preserved in the IVS audit. This is branch-level CI evidence, not live-provider recall/coverage proof or a released main-branch guarantee.


## 14. 2026-12-07 clean-main implementation and validation boundary

PR #60 now stages the reviewed research reliability implementation on current main without importing the old stacked branch ancestry. Current tested head: `b49107ac00c9944184fa4470ca1dfc5944bd7cb5`; CI run `47816273037` passed 97 unit tests, immutable Action SHA verification, and `compileall -q tools`.

The backup subsystem was corrected so manifest `schema_version` is derived from `MAX(schema_migrations.version)` rather than SQLite `PRAGMA user_version`; v2 manifests record both and continue to verify v1 manifests under their original semantics. Synthetic tests cover exact main schema-v3 to schema-v8 migration/data preservation, schema-v8 backup/restore, and legacy-manifest compatibility.

Still not established: live-provider recall/precision on representative tasks, general browser/web search ingestion, durable automatic continuation checkpoints across restarts, independent gold-label adjudication, semantic entailment, true source independence beyond human-labelled clusters, real user DB migration/restore, and Google Drive sync. PR #60 is ready for review; merge remains HOLD pending independent code review and a disposable-copy migration/restore rehearsal. Do not infer production readiness from CI success.
