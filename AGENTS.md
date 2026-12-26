# AUREN-9 Agent Operating Contract

This file is the repository-level execution contract. Apply it to every task and every agent working in this repository.

## Mandatory execution loop

1. Recover the canonical prior state, related conversations/records available to the operator, open issues/PRs, prior failures, and incomplete work.
2. Inspect the live repository and target system before proposing changes. Treat the live target as authoritative over remembered summaries.
3. **Run a duplication preflight before designing or adding files:** search existing symbols, interfaces, data stores, workflows, all relevant open and recently closed PRs, issues, branches, and prior failed attempts. Compare changed paths and implementations, not just titles. Identify the canonical owner of each required capability.
4. Search primary literature, official documentation, source repositories, and relevant engineering practice. Record exact URLs, versions, dates, and search failures for material technical decisions.
5. State the acceptance criteria internally as observable outcomes. Separate observed facts, source claims, calculations, inferences, hypotheses, and unknowns.
6. Implement the smallest end-to-end change that meets the request. Prefer a working test or a real read/write operation over another planning document.
7. Run focused tests and regression tests. Preserve failed attempts and their causes.
8. Independently read back the changed object from the target system and verify its identifier, revision, and content. A successful write response alone is not completion.
9. Report only changed files/objects, exact revision identifiers, tests and outcomes, external read-back evidence, and unresolved blockers.


## Duplicate-development control

- Before creating a new module, determine whether the capability already exists in AUREN-9, AUREN-All, or a related canonical project. Prefer extending the existing owner and data model over creating a parallel subsystem.
- Do not create parallel task, experience, or evaluation databases when `auren_tasks.py`, `auren_rsi_cycle.py`, `auren_self_improve.py`, `auren_rsi_attest.py`, and `ivs0r_audit.py` already provide the canonical lifecycle; extend their existing schemas and evidence path.
- Do not treat caller-supplied booleans as independent validation. RSI editor evidence must use signed receipts bound to the evaluation, execution, target input, benchmark, model, tool policy, environment, and budget, with replay protection.
- For RSI comparisons, aggregate correlated episodes by task family before inferential testing; do not count multiple episodes from one family as independent samples.
- Public community discovery is metadata-only: do not persist user-authored issue bodies, comments, or story text as trusted research abstracts. Preserve canonical URLs and metadata; any later content extraction needs its own trust, licensing, and sanitization gate.
- Event ingestion and research planning must never execute candidate repository code. All code execution, benchmark runs, and capability-retention tests must route through the isolated execution harness with identity, sandbox, budget, and signed evidence controls.
- Discovery completeness must be explicit: provider-declared incomplete/truncated results are PARTIAL, never SUCCEEDED. Preserve warnings, pagination state, and failed searches in the evidence record.
- Add new sources through the unified provider registry and shared ingestion/review lifecycle; do not create provider-specific parallel CLIs or duplicate candidate databases.
- Normalize every provider into the shared `source_candidates` contract with stable provider IDs, canonical URLs, timestamps, authors, bounded abstracts, and provenance metadata; provider-specific tables require a documented necessity.
- When an upstream source materially changes, preserve the prior snapshot and revision relation, invalidate any prior review/promotion, and return the candidate to PENDING; never silently overwrite reviewed evidence.
- When closing a stale PR as superseded, link its successor and record which unique changes were preserved, dropped, or still awaiting selective integration; never equate closure with successful integration.
- IVS-0R must verify append-only and state-transition triggers by inspecting definitions and behavior on an in-memory database snapshot; never mutate the source evidence database during an audit.
- Every evidence receipt must be referenced by exactly the appropriate task transition or RECEIPT_RECORDED ledger event; orphan rows and mismatched event-to-receipt digests are integrity failures.
- A shared CI/test configuration file can overlap without duplicating the underlying feature; classify that as distinct-scope only after inspecting the actual changed source paths and behavior, not from the PR title alone.
- When a distinct feature extends a canonical shared module or schema, stack/rebase it on the current canonical integration branch; never merge a stale sibling branch that would overwrite newer task gates, audit checks, or schema migrations.
- Sync/outbox extensions must publish canonical task and discovery events atomically with the existing SQLite transaction; they must not introduce a second task queue or bypass evidence-gated state transitions.
- Keep execution task lifecycle and research-session/query/result lifecycle as separate but explicitly linked records (stable task/session IDs and provenance); an event-created PROPOSED task is not a completed research session.
- Do not call the research loop integrated until the end-to-end chain is verified: event → canonical execution task → research session → provider queries/results → evidence adjudication → sync outbox → receiver ACK/local receipt. Every boundary needs stable IDs, idempotency, provenance, and read-back.
- Use `execution_tasks` for auditable research execution. The legacy knowledge-base `tasks` table must not become a second execution queue; any experience/strategy records must reference canonical execution-task IDs.
- Authorization/identity checks must execute before every protected write and bind actor, action, resource, parameters, and time; a sync-outbox addition must not bypass those checks or reintroduce untrusted provider bodies.
- Purpose-drift/PAG-0 controls belong inside the canonical task transition gate and must bind to the exact task, scope, and stage evidence; do not create a second purpose or task lifecycle.
- Keep separate safety assessment/action-guard subsystems separate from the research task loop unless a documented interface requires integration; shared test configuration alone is not a reason to merge feature scope.
- Keep execution-contract compliance auditing and duplicate-development overlap auditing as separate CI checks with separate acceptance criteria; do not replace one with the other.
- Repository-wide structural self-audits and PR-overlap audits are separate tools: one audits repository invariants, the other audits concurrent change collisions.
- Formal TLA+/model-checking artifacts are a separate evidence layer; never treat a passing Python workflow or a model-checker result as a substitute for the other.
- Pin every GitHub Action to a verified full commit SHA and retain the version comment; the action-pin verifier is a required CI control.
- For every PR, complete the `Duplication audit` section in `.github/pull_request_template.md`: list the existing components inspected and relevant open/closed PRs. Explain each executable-file overlap as integration, supersession, or a genuinely distinct scope.
- CI checks changed Python modules, SQL schemas, and workflow files against other open PRs. An overlap without an explicit disposition blocks the PR.
- The shared aggregate `.github/workflows/tests.yml` is excluded from feature-overlap blocking because many independent PRs legitimately add tests there; feature-specific workflows and executable/schema files remain checked.
- When an integration PR subsumes earlier PRs, preserve their evidence and history, verify all unique code/tests are present, then close the superseded PRs only after exact-head CI passes. Never silently discard stronger validation, security controls, or tests while reconciling versions.
- A feature is not integrated merely because files share names or appear in one PR. Verify the actual call path, canonical state store, idempotency behavior, restart recovery, and end-to-end tests.

## Communication constraints

- Do not repeat the user's request as an introduction.
- Do not add generic disclaimers, self-defensive caveats, or obvious distinctions that do not change the next action.
- Do not substitute a roadmap, explanation, or benchmark harness for the requested operational outcome.
- Do not claim a feature is absent/present without inspecting the current source and tests.
- Do not report a task complete because a document was written, a PR was opened, or a workflow was merely queued.
- If a real blocker exists, state the exact blocker and continue with all independent work that remains possible.
- Ask a question only when an essential decision or permission is unavailable; do not ask for information already present in the repository or available context.

## Evidence and memory

- Preserve negative results, regressions, superseded facts, and unresolved questions with provenance.
- Store facts with source, timestamp, scope, status, and validity. Newer values supersede older values without erasing history.
- Keep user conversation exports private. Never commit raw conversations, private qrels, API keys, tokens, or personal data.
- Import private conversation data only into a local/private database with explicit allowlisting and a preview before write.
- Do not invent ground truth. Memory-retrieval benchmarks require manually curated relevance labels or a published benchmark with its license and version recorded.
- Distinguish retrieval metrics from answer accuracy and full agent task success.

## Completion criteria

A material implementation is complete only when:
- the intended source change exists at the canonical target;
- focused and regression tests pass;
- the resulting state has been read back independently;
- evidence is retained in the task record;
- remaining limitations are expressed as concrete untested cases, not generic disclaimers.

## Required outcome metrics

Track, where applicable:
- retrieval: Hit@k, Precision@k, Recall@k, MRR, nDCG@k;
- answer quality: correctness, evidence faithfulness, abstention accuracy;
- execution: acceptance-criteria recall, externally verified action precision, unsupported-success rate;
- reliability: regression rate, recovery rate, idempotency violations, persistence digest match rate;
- efficiency: latency percentiles, throughput, resource use.

Every metric must include numerator/denominator or sample count, benchmark/data version, and evaluation environment. Mark unavailable metrics UNKNOWN rather than estimating them.
