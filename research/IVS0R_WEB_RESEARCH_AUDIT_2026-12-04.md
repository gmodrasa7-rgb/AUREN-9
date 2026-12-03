# IVS-0R Audit: Web Research System
Date: 2026-12-04
Repository: gmodrasa7-rgb/AUREN-9
Branch: feature/web-research-reliability-v1-20261203
Scope: web research execution, provider completeness, evidence provenance, claim adjudication, retrieval evaluation.
Decision: MODIFY with bounded implementation; HOLD main-branch integration and production migration.

## 0. IVS-0R canonical loop

Applied in this order:
1. RECOVER prior canonical work, failures, open PRs, schema dependencies, and user constraints.
2. RESEARCH primary standards, papers, benchmarks, implementation patterns, and competing explanations.
3. VERIFY primary-source claims, repository code paths, independent sources, and adversarial counterexamples.
4. ANALYZE observations, facts, inferences, hypotheses, and unknowns separately.
5. REFINE errors, duplicate assumptions, scope drift, and optimistic completion labels.
6. IMPROVE only changes with bounded blast radius and explicit rollback.
7. EXECUTE permitted branch-only changes; no main merge, production migration, paid service, or external private-data transfer.
8. VALIDATE exact commit CI, adversarial tests, behavior, and regressions.
9. PERSIST this audit, the code changes, prior failures, and unresolved gates.

## 1. RECOVER: prior state and dependencies

Recovered from the existing branch and PR #53:
- Existing adaptive research-session ledger records research questions, query roles, provider, status, result counts, fingerprints, manually reviewed study keys, citation links, and failure-resolution history.
- Existing source audit stores append-only source lineage, SHA-256 metadata snapshots, and pending correction/retraction observations.
- Existing retrieval evaluator reports precision/recall/ranking and optional contradiction/source-cluster/citation/claim-label metrics only when corresponding manual labels exist.
- Existing claim adjudication is a rule-based proposal, not NLI, a probability of truth, or independent-source verification.
- Existing OpenAlex/Crossref discovery is metadata-only and bounded to one requested page per provider invocation. Browser/web-search ingestion, full pagination, scheduled discovery, and a human-labelled gold set were not proven.
- PR #53 remains Draft and targets feature/adaptive-research-engine-v1-20261117. Schema v3-v7 lineage conflicts and base-branch divergence remain separate HOLD items.
- The prior successful CI run #47136825961 validated 35 existing tests and Python compilation before the new IVS-0R validator work. It must not be reused as proof for later commits.

## 2. RESEARCH: independent standards and benchmarks

Primary references reviewed:
- PRISMA-S (2021): 16 reporting items for transparent, reproducible search reporting. It is a reporting guideline, not an execution engine: https://www.prisma-statement.org/prisma-search
- PRESS 2015 (published 2016): structured peer review of question translation, Boolean/proximity operators, controlled vocabulary, text words, syntax, and limits/filters: https://pubmed.ncbi.nlm.nih.gov/27005575/
- MemoryAgentBench, ICLR 2026: four memory competencies—accurate retrieval, test-time learning, long-range understanding, selective forgetting—and evidence that current memory agents still have gaps: https://proceedings.iclr.cc/paper_files/paper/2026/hash/fd1eff9dd295df50a41f2521942fa31d-Abstract.html
- TREC 2025 RAG Track (NIST): long narrative queries, nugget coverage, attribution verification, sentence-support rate, and agreement analysis: https://pages.nist.gov/trec-browser/trec34/rag/proceedings/
- 2026 RAG evaluation review: recommends multidimensional evaluation across context relevance, faithfulness, answer relevance/correctness, citation quality, and run configuration; explicitly positions itself as a conceptual synthesis, not empirical proof that one metric set is superior: https://link.springer.com/article/10.1007/s42979-026-05134-x

Competitive hypotheses:
A. Better retrieval metrics alone solve research reliability. Rejected: high retrieval recall does not prove citation entailment, factual correctness, or source independence.
B. A successful provider response means the search is complete. Rejected: a response may represent only page one or a truncated/incomplete result set.
C. An LLM judge can replace human labels. Not established: judge variability and benchmark contamination require independent human-labelled samples and agreement reporting.
D. More sources/URLs mean more independent corroboration. Rejected: syndicated copies, same-study reports, and shared datasets form dependent evidence clusters.
E. A stopping heuristic proves literature saturation. Rejected: the existing REVIEW_FOR_STOPPING is a prompt for human review, not a saturation proof.

## 3. VERIFY: repository-level finding and correction

Observed defect before this change:
- tools/auren_discovery.py fetched one bounded page from OpenAlex/Crossref and unconditionally marked a successful HTTP/data retrieval SUCCEEDED (and research query EXECUTED), even where the provider's total result count exceeded the returned page.
- This allowed execution success to be confused with query completeness. It was an actual code-path defect, not just a documentation gap.

Branch-only correction:
- OpenAlex completion is now checked against meta.count.
- Crossref completion is now checked against message.total-results.
- If the returned record count does not exhaust the provider's reported total, or the provider total is unavailable, the provider ingestion is recorded PARTIAL with an explanatory reason.
- The enclosing research query is PARTIAL if any provider is PARTIAL or FAILED. It is EXECUTED only when every provider reports a complete result set for that bounded query.
- This does not yet implement pagination. A result count that exceeds the single-page limit remains PARTIAL; no missing page is silently assumed absent.

New validator:
- tools/auren_receipt.py validates structured query receipts and optional claim-evidence records.
- It rejects false SUCCEEDED states with provider incompleteness, an unexhausted page/cursor, unknown truncation, missing execution/retrieval timestamps, and duplicate attempt IDs.
- It rejects SUPPORTED/REFUTED/MIXED claims without corresponding directional evidence and precise locators.
- If independence is asserted, every evidence item must carry a reviewed independence_cluster_id, and two URLs in the same cluster cannot count as independent corroboration.
- It is standalone JSON validation; it does not yet ingest receipts automatically from browser search or the SQLite research ledger.

Adversarial tests added:
1. HTTP 200 with provider incomplete flag.
2. Empty page with next cursor.
3. Timeout after first page.
4. Missing execution timestamp.
5. SUPPORTED claim without evidence.
6. Syndicated sources assigned to the same cluster.
7. Retraction/refutation without precise locator.
8. Publication date distinct from retrieval date.
9. Previous CI success cannot substitute for current execution.
10. Empty results only pass with verified completion.
11. Duplicate query attempt IDs.
12. PARTIAL without an incompleteness reason.
13. MIXED without both evidence directions.
14. Valid complete receipt baseline.
Additional provider tests cover OpenAlex count-based partial detection and Crossref total-results completion. A separate test rejects independence assertions unless every cluster assignment is explicitly marked human-reviewed.

## 4. ANALYZE: evidence classes

Facts/observations:
- PRISMA-S has 16 reporting items; PRESS provides a structured search-strategy peer-review checklist.
- MemoryAgentBench and TREC RAG support multidimensional evaluation rather than one aggregate score.
- AUREN previously lacked a code-level check connecting bounded provider result counts to query completion.
- New validator and provider-count changes are committed to the feature branch; current CI must be checked for the exact resulting head.

Inferences:
- Treating provider result-count exhaustion as a minimum completion condition reduces false-success classifications for these two metadata APIs.
- A receipt validator creates a reusable contract for later browser/web-search providers.

Hypotheses not yet tested:
- The new checks will reduce false COMPLETE/SUCCEEDED labels in representative live research sessions.
- Search coverage and citation support will improve after receipt validation is integrated into browser search and claim review.

Unknowns:
- Whether provider counts are always exact and stable during a query.
- Live recall/precision, source-independence accuracy, citation entailment, and human-review agreement.
- Whether all browser search providers expose a reliable completeness signal or terminal cursor.
- Whether a general cross-provider cursor engine can be implemented without violating provider quotas or losing provenance.

## 5. REFINE: role reversal and invariant test

Initial optimistic proposition: “The v2 document plus the existing green CI has solved web research reliability.”
Reverse proposition: “The document was not executable, the previous CI predated the validator, and one-page discovery could still be marked successful.”
Second reversal: “The new validator and provider count checks close some specific false-success paths, but they cannot establish global search saturation, truth, or independent replication.”
Intersection/invariant retained:
- Execution success is not coverage completeness.
- Coverage completeness is not factual truth.
- Multiple URLs are not necessarily independent evidence.
- A source citation is not claim entailment.
- Automated scores do not promote canonical claims.
- Prior green CI does not validate a newer commit.
- Missing data remains UNKNOWN/NOT_RUN/PARTIAL, not a zero or a success.

Decision: MODIFY the bounded discovery completion logic and add a standalone validator; HOLD broader automation until provider pagination and claim-evidence integration are tested.

## 6. IMPROVE and EXECUTE: exact changes

Files added:
- tools/auren_receipt.py
- tests/test_research_receipts.py
- research/IVS0R_WEB_RESEARCH_AUDIT_2026-12-04.md

Files changed:
- tools/auren_discovery.py
- tests/test_discovery_reliability.py
- .github/workflows/tests.yml

CI now compiles tools/auren_receipt.py in addition to the existing CLI modules. All changes are confined to the existing feature branch. No database schema migration, production DB write, main merge, external private-data transfer, or auto-promotion occurred.

## 7. VALIDATE: pending exact-head result

Exact-head GitHub Actions run #47144584762 on commit `43ed4ffd2c58f09d55fd7f6cab8ce764db62e7fd`: 53 unit tests passed (`OK`); Python compilation including `tools/auren_receipt.py` passed; overall conclusion SUCCESS.
Required checks:
- exact latest commit SHA;
- GitHub Actions conclusion;
- exact test count and failure list;
- Python compilation;
- verify provider-complete and provider-partial cases;
- verify no migration or main-branch changes;
- inspect the resulting PR diff.

## 8. PERSIST: unresolved gates

HOLD:
- General browser/web search provider ingestion into AUREN.
- Full OpenAlex/Crossref cursor/offset pagination and resume.
- Automatic receipt creation and validation in the SQLite research-session ledger.
- Claim-to-source semantic entailment or NLI; LLM judge use requires a human-labelled agreement study.
- Human-labelled gold benchmark for known-seed recall, contradiction recall, source independence, and claim support.
- Scheduled status polling and cross-device distributed coordination.
- Independent human review and reconciliation of PR #53 base-branch/schema lineage.
- Production DB migration and main merge.

Recovery:
- If the exact-head CI fails, preserve the failing run and patch only the triggering defect; do not relabel it as a successful run.
- If a provider does not disclose completeness, keep the result PARTIAL and record the unknown.
- If a claim lacks a direct locator or reviewed evidence direction, keep it UNRESOLVED.
- Re-run the full suite after each corrective commit and retain the prior failing run.

## Final IVS-0R decision

MODIFY: branch-level validator and conservative provider-completion accounting.
KEEP: append-only evidence ledger, pending candidate queue, human adjudication, negative-result preservation, no automatic promotion.
HOLD: main integration, production migration, general web crawling, claims of saturation or measured quality gains.
KILL: unconditional success marking based only on successful first-page retrieval.

## 13. Follow-up execution: bounded pagination (2026-12-04)

Research re-check:
- OpenAlex official paging documentation: https://help.openalex.org/api/paging/
- Basic paging supports per_page up to 100 and only the first 10,000 results.
- Cursor paging requires a free API key after the first cursor page.
- OpenAlex documents the terminal condition as next_cursor=null with an empty results array; it warns against using cursor paging to bulk-download the entire dataset.
- Crossref official REST API guidance: https://www.crossref.org/documentation/retrieve-metadata/rest-api/tips-for-using-the-crossref-rest-api/ and https://api.crossref.org/swagger-ui/index.html
- Crossref rows may be up to 1,000; cursor paging begins with cursor=* and continues with next-cursor; a short page is the documented terminal condition; cursors expire after five minutes; 429 responses require backoff.

Implemented on this branch:
- tools/auren_discovery.py now retrieves multiple OpenAlex basic pages when no API key is configured, bounded by --max-pages (default 5); it stops at provider total, page budget, or the documented 10,000-result basic-paging boundary.
- When OPENALEX_API_KEY is configured, code uses OpenAlex cursor paging and conservatively requires the documented empty terminal page before marking provider complete.
- Crossref now uses cursor paging and stops on a short page or missing continuation cursor.
- Page counts, returned counts, next page/cursor, and terminal/partial reason are exposed in the run summary.
- If a later page fails after earlier pages were retrieved, collected pages are returned as PARTIAL rather than discarded as a false success.
- Crossref cursor responses are excluded from persistent HTTP cache because replaying cached responses can hand the caller an expired cursor.
- --max-pages is validated between 1 and 100. Provider page size remains bounded by API limits.

Adversarial tests added:
- OpenAlex page 1 to page 2 until provider count is exhausted.
- OpenAlex max-page budget yields PARTIAL with next-page continuation.
- Crossref cursor handoff and short terminal page.
- Crossref max-page budget yields PARTIAL with next cursor.
- Crossref cursor responses bypass persistent cache.
- First-page provider exception produces a structured FAILED summary instead of UnboundLocalError.

Observed CI failure and recovery:
- GitHub Actions run #486 / ID 47220149707 on code before the two corrective commits: 57 tests ran; 3 errors.
- Two test_adaptive_research errors: a first-page provider exception left completion undefined while constructing the run summary. Fixed by initializing an empty completion record before the provider call.
- One new Crossref fixture error: a Python f-string referenced an undefined i. Fixed the fixture to use a literal DOI.
- The cache-expiry test was added after that failed run.
- These failures are preserved; they are not reported as a green validation.
- Latest code/test head at the time of this update: 39f362a1560ded3c6cd95718e896128a8008f40b.
- Exact-head CI for this latest commit has NOT yet been observed. Do not claim pagination change is CI-validated until a workflow run on this exact SHA succeeds.

Still HOLD:
- Durable automatic resume/checkpoint storage after process/device interruption. Crossref cursor expiry makes naive long-term resume unsafe; resume needs an expiry-aware checkpoint and a safe restart/reconciliation strategy.
- AUREN receipt-validator integration into the SQLite query/session ledger. Current pagination metadata is exposed in discovery summary but is not yet stored as a complete append-only per-page receipt record.
- OpenAlex cursor paging beyond 10,000 requires a configured free API key; no key was created or transmitted.
- Live provider integration tests, broad web-search/browser ingestion, and a human-labelled quality benchmark.
- No production DB migration, main merge, automatic candidate promotion, or private-data transfer.

IVS-0R decision:
- MODIFY: bounded multi-page provider retrieval and conservative terminal-state handling.
- KEEP: incomplete/failed retrieval remains PARTIAL/FAILED; cached Crossref cursor tokens are not replayed.
- HOLD: durable resume, append-only SQLite receipt integration, live provider test, benchmark, PR base/schema reconciliation, and main merge.

### Correction after CI failure review
- The adaptive-research tests call `discovery.run()` programmatically with a legacy argument object that has no `max_pages` attribute. The run path now uses a backward-compatible default of 5 pages when that attribute is absent.
- Latest code/test commit: `0af56d4cd83b8aaa0b8d4285d21e16573b9635a7`.
- This compatibility correction is not yet covered by a newly observed green exact-head CI run. The prior run #486 remains a failure record, not a validation result.


### Second CI failure and corrective action
- GitHub Actions run #500 / ID `47220497702` checked code/test head `0af56d4cd83b8aaa0b8d4285d21e16573b9635a7`: 58 tests ran; 2 assertions failed.
- Root cause: `run()` applied the backward-compatible `getattr(..., 5)` default to OpenAlex but still accessed `a.max_pages` directly in the Crossref branch. Programmatic callers without that argument therefore marked Crossref FAILED and omitted its records.
- Corrected both provider branches to use the same default. Corrective code/test head: `5a1b64e963228a1f408d5f1446d2029567ec1a69`.
- Exact code/test head `5a1b64e963228a1f408d5f1446d2029567ec1a69` passed GitHub Actions run #504 / ID `47220639094` (push) and run #505 / ID `47220648969` (pull_request). Both completed successfully; 58 unit tests passed and Python compilation passed. The latest audit-doc head `cf22f5c8a69b3877e3c49391430f38e2a33f9959` also passed run #506 / ID `47220666130` (58 tests and compile). Run #500 remains a preserved failure; later success does not erase it.
