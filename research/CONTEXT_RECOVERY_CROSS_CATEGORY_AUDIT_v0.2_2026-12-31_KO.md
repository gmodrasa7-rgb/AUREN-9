# Context Recovery v0.2 — Cross-category Retrieval Audit

- Date: 2026-12-31 KST
- Status: IMPLEMENTATION CANDIDATE / CI NOT YET RUN
- Repository: gmodrasa7-rgb/AUREN-9
- Branch: fix/context-recovery-cross-category-v0.2-20261231
- Base: main at creation; branch comparison reported ahead 2 / behind 0 before the Unicode correction commit.
- Prior PR: #45 remains OPEN / DRAFT / UNMERGED.
- No schema migration, database write, or PR merge performed.

## 1. Prior-state recovery

The prior architecture proposal is at commit 2ff1c682bf4020b044bc219b389e7f4c6f45901c and file blob 8ac4c65141c7207e1d027458d5b73cdb0fd03e14.

PR #45 was re-read from GitHub:
- URL: https://github.com/gmodrasa7-rgb/AUREN-9/pull/45
- State: OPEN, draft.
- The branch fix/conversation-memory-recovery compared with main as DIVERGED: 4 commits ahead and 41 behind.
- The new work therefore uses a fresh branch from current main rather than adding more commits to the stale PR branch.
- The old PR's CI run #282 completed successfully. Job steps show unit tests and Python compilation succeeded for that historical commit.
- This does not validate the new v0.2 code.

## 2. Defect found

The v0.1 recovery function only called bounded LIKE fallback when FTS5 returned zero rows.

The current schema's FTS5 triggers index:
- memory_items
- claims
- sources

The FTS5 triggers do not index:
- decisions
- tasks

Therefore, when a query returned any FTS5 result, relevant decision/task records were not searched at all. This is a cross-category recall defect.

The four v0.1 tests did not cover:
- decision retrieval alongside an FTS hit;
- task retrieval alongside an FTS hit;
- term-order variation in fallback matching.

## 3. v0.2 changes

1. Always execute the bounded LIKE pass after FTS5, not only on an empty FTS result.
2. Merge and deduplicate FTS5 and LIKE candidates.
3. Reserve one matching decision and one matching task before filling the remaining result budget with FTS-ranked results. This is an explicit coverage policy, not a claim of globally optimal ranking.
4. Use per-term AND predicates across title/body so fallback matches terms regardless of their order.
5. Add retrieval_method to each result (fts5 or bounded_like).
6. Correct Unicode word tokenization in query expansion.
7. Keep the utility read-only; no database initialization, migration, or writes.

## 4. Regression tests added

Six tests now cover:
- memory retrieval and missing provenance warning;
- claim retrieval and linked evidence;
- decision and task retrieval even when FTS returns results;
- fallback matching when query terms appear in a different order;
- database byte-for-byte unchanged after retrieval;
- empty query and invalid limit rejection.

## 5. Known limitations

- Lexical matching still misses synonyms and paraphrases.
- SQLite unicode61 tokenization is not a Korean morphological analyzer.
- The schema still lacks originating conversation/session/file pointers on memory_items.
- Decision/task fallback ordering is recent-row order, not learned relevance ranking.
- Reserving one decision/task may reduce space for higher-scoring FTS results; benchmark this policy against alternatives.
- No semantic retrieval, query rewriting model, reranker, automatic ChatGPT context injection, or runtime synchronization is implemented.

## 6. Verification state

- GitHub remote read-back of code and test files: completed; blob hashes recorded by the GitHub API.
- Branch comparison against main: initially ahead 2 / behind 0; subsequent code correction commit added.
- CI for the new branch: NOT_RUN at the time this record was prepared; a draft PR is required to trigger the repository's pull_request workflow.
- Local execution in a checkout: NOT_RUN in this environment.
- LongMemEval / AUREN-specific benchmark: NOT_RUN.
- Production DB compatibility: NOT_RUN.

## 7. Next steps

1. Open a draft PR from this clean branch to main to trigger CI.
2. Inspect every job and test result; do not infer PASS from a missing run.
3. If CI passes, review retrieval trade-offs with a frozen cross-category query set.
4. Only after regression tests and benchmark evidence, consider a separate schema migration for provenance and temporal supersession.
5. Keep PR #45 history intact; do not merge or close it automatically.

## 8. Epistemic conclusion

Observed defect: FTS5-only early return could omit matching decisions and tasks.

Implemented candidate correction: complementary retrieval, deduplication, explicit category coverage, and regression tests.

Not established: improved real-world recall, Korean semantic retrieval quality, task continuity accuracy, or automatic context continuity.

Final status: CROSS-CATEGORY RETRIEVAL FIX IMPLEMENTED ON ISOLATED BRANCH / CI PENDING / PERFORMANCE NOT ESTABLISHED.
