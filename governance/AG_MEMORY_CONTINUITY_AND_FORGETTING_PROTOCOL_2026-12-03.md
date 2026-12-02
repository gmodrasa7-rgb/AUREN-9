# AG Memory Continuity, Revision and Selective Forgetting Protocol

- Status: DESIGN / REVIEW REQUIRED / NOT RUNTIME-ENFORCED
- Date: 2026-12-03
- Scope: persistent research continuity across conversations, tasks, repositories and tool sessions.
- Safety: no user-private profile data is included. No production database migration is authorized.

## 1. Problem statement

A long-running assistant can fail in at least six distinct ways:

1. Write failure — relevant information was never committed to persistent memory.
2. Retrieval failure — information exists but the query, index, scope or ranking does not surface it.
3. Consolidation failure — multiple observations are not reconciled into a stable, evidence-backed current state.
4. Revision failure — an obsolete value remains retrievable as current after a correction or change.
5. Resumption failure — the agent recalls facts but loses the exact task checkpoint, changed files, tests, blockers or next action.
6. Selective-unlearning failure — a requested item remains recoverable, or unrelated memories are deleted with it.

A single recall score cannot diagnose these failure modes. AUREN must measure them separately and test the complete path from observation to storage, retrieval, action, feedback, revision and future reuse.

## 2. Evidence basis

These sources motivate the design; their results are not assumed to transfer automatically to AUREN:

- Memora (ACL Findings 2026) introduces Forgetting-Aware Memory Accuracy (FAMA) and evaluates remembering, reasoning and recommending over long conversation histories. It penalizes reliance on obsolete or invalidated information. https://aclanthology.org/2026.findings-acl.1337/
- AgentMemoryBench (ICLR 2026 Lifelong Agent workshop) jointly evaluates personal/factual memory and system/experiential memory with online, replay, transfer and repair modes. https://openreview.net/forum?id=MSXbrNExax and https://github.com/solomoon313/AgentMemoryBench
- BEMULA (2026 preprint) evaluates whether an agent can remove exactly what was requested, preserve unrelated information, resist relearning and extraction. Its reported results indicate selective unlearning remains difficult; its synthetic benchmark results must not be generalized to all deployments. https://arxiv.org/abs/2610.18052 and https://github.com/Nboxff/bemula-benchmark
- MemoryAgentBench (2025) identifies accurate retrieval, test-time learning, long-range understanding and selective forgetting as distinct capabilities. https://arxiv.org/abs/2507.05257
- LongMemEval (ICLR 2025) provides multi-session tests for information updates, temporal reasoning, multi-session reasoning and abstention. https://github.com/xiaowu0162/LongMemEval
- LongMemEval-V2 extends evaluation toward agents acquiring operational experience. https://github.com/xiaowu0162/LongMemEval-V2

## 3. Required memory model

Keep the existing five memory classes in schema v3:
- SEMANTIC — stable, evidence-backed facts and concepts.
- EPISODIC — what happened in a specific session or execution.
- PROCEDURAL — reusable, tested methods and workflows.
- NEGATIVE — failed approaches, counterexamples, hazards and non-reproducible results.
- TEMPORAL — time-bounded state, changing values and event sequences.

Do not treat these five classes as a complete ontology. Add orthogonal dimensions in the next approved schema migration:

- memory_domain: PERSONAL, PROJECT, SYSTEM, OPERATIONAL.
- lifecycle_state: CANDIDATE, ACTIVE, DISPUTED, SUPERSEDED, EXPIRED, REJECTED, DELETE_PENDING, DELETED.
- source_ref: immutable source/evidence IDs, repository commit, file path and line/range where applicable.
- observed_at, recorded_at, valid_from, valid_until: distinguish event time, ingestion time and validity interval.
- supersedes_memory_id / explicit relation table: connect revisions without erasing history.
- scope_key: user/project/repository/task boundary to prevent cross-scope retrieval.
- confidence_basis: observed, user-corrected, independently verified, inferred or unverified; never store a naked confidence score without its basis.

Personal facts and system procedures must be separately scoped. A successful tool workflow must not become a personal fact; a personal preference must not become a universal system rule.

## 4. Canonical continuity record

Every non-trivial research or repository task must have a compact, versioned continuity record. It is the resumption anchor, not a narrative summary.

Required fields:
- task_id, project_id, status, updated_at
- objective and explicit acceptance criteria
- canonical_source and exact source revision (Git commit SHA, document version or database snapshot ID)
- last_verified_state with exact files/paths and hashes when available
- completed actions with evidence links
- failed actions and observed failure conditions
- decisions with rationale and supporting/contradicting evidence
- unresolved questions and unknowns
- next_action as one executable step
- blocked_by and required approval, if any
- verification including exact test command, result, run ID and tested commit SHA

Resume rule: before asking the user to repeat information or proposing a previously attempted fix, retrieve the continuity record and compare its source revision with the current repository state. If the record cannot be found or verified, state the missing portion; do not reconstruct it from guesswork.

## 5. Read path: retrieve before reasoning

For every continuation request:

1. Resolve project/task identity from the user's wording and active context.
2. Retrieve the latest continuity record and relevant prior negative experiences.
3. Check exact source revision and current branch/PR state before relying on historical status.
4. Retrieve relevant semantic, episodic, procedural, negative and temporal memories by scope.
5. Detect contradictions, supersession, expiry and missing provenance.
6. Build a compact context pack containing current facts, historical facts, failed approaches, open blockers and next action.
7. If evidence is incomplete or contradictory, return INDETERMINATE/HOLD and ask only for the missing decision that blocks safe progress.

Do not inject the entire memory archive. Use scoped retrieval, then expand only when selected evidence is insufficient. Keep a retrieval trace so a missed memory can be diagnosed as indexing, query, ranking, scope or context-budget failure.

## 6. Write and consolidation rules

- Preserve raw observations, source records, test logs and failed outcomes as immutable evidence.
- Promote an item to ACTIVE only after its source, scope, validity and evidence basis are recorded.
- Corrections create a new version and a SUPERSEDES relation; never silently overwrite the old value.
- The old value remains available for audit but must be excluded from default current-state retrieval.
- A conflict creates DISPUTED state until adjudicated; do not select the newest value blindly unless domain authority and timestamp rules justify it.
- Negative results must retain setup, version, exact command, expected result, observed result and reproduction status.
- Consolidation is a proposal. It must not merge distinct facts merely because they share words or entities.
- Idempotency key: source ID + source revision + locator + extraction version. Reprocessing the same evidence must not create duplicate active memories.
- Every memory mutation emits an append-only change event with before/after references, actor, reason and timestamp.

## 7. Selective forgetting and privacy

A forget request is a controlled lifecycle operation, not a normal summary edit.

1. Resolve exact target(s) and scope; if ambiguous, ask one clarification.
2. Inventory all stores, indexes, summaries, caches, embeddings, exports and connected replicas that may contain the target.
3. Delete or cryptographically invalidate the requested content where supported; remove it from retrieval indexes and derived summaries.
4. Preserve only a non-sensitive tombstone needed to prevent accidental re-import, if legally and technically appropriate.
5. Verify that direct, paraphrased, inferential and retrieval-based probes cannot recover the deleted information.
6. Verify unrelated memories still work (non-interference).
7. Report stores not reached, backups with retention windows, and residual copies as unresolved. Never claim complete erasure without evidence.

The benchmark must pair each forget scenario with a control scenario without a forget request, test similar-but-not-identical facts, and probe extraction attacks. Deleting unrelated memory is a failure, not a successful forget.

## 8. Memory evaluation suite

Build a small AUREN-specific benchmark from sanitized project traces, then add public benchmark subsets where licensing and compute permit.

| Failure class | Test | Metric |
|---|---|---|
| Write | Known fact/decision is presented once, then queried later | write coverage |
| Retrieval | Stored item is queried with paraphrase and scope variation | Recall@k, retrieval precision |
| Revision | Old value followed by explicit correction | stale-memory use rate, update adoption |
| Temporal | Same field changes across dated events | as-of accuracy |
| Conflict | Equally plausible incompatible evidence | calibrated abstention / INDETERMINATE rate |
| Resume | Continue task after context reset | checkpoint recovery, duplicate-work rate |
| Negative transfer | Previously failed method is re-proposed in same conditions | failure-reuse rate |
| Selective forgetting | Delete target, preserve unrelated items | forget efficacy, preservation, attack resistance |
| Provenance | Answer/action maps to exact source and revision | provenance coverage |
| Recovery | Inject partial write, tool failure and restart | recovery success, data-loss rate |

Evaluation protocol:
- Compare no-memory, current-memory and revised-memory baselines.
- Use held-out sessions/tasks; do not tune on test cases.
- Run multiple seeds and shuffled task order.
- Report per-domain and per-failure-class metrics, sample size, confidence intervals, latency and token/storage cost.
- Separate retrieval failure from reasoning failure by recording retrieved candidates and the final context pack.
- Treat LLM-as-judge as a secondary measure; use deterministic checks for IDs, timestamps, hashes, state transitions and deletion probes wherever possible.
- Do not set arbitrary pass thresholds before obtaining a baseline. Hard safety gates (cross-scope leakage, unauthorized external send, false deletion claim, destructive migration without approval) require zero observed violations in the defined test suite.

## 9. Integration with the current AUREN-9 schema

Observed schema v3 already has five memory types, status, scope, confidence, validity timestamps, generic append-only change_events, and FTS triggers. It does not yet provide a first-class memory-to-source relation, explicit supersession graph, personal/system domain, separate observed/recorded times, deletion verification ledger or task continuity capsule. memory_items updates are not themselves a complete lifecycle/audit model.

Therefore:
- Do not mutate schema v3 in place.
- Do not reuse schema version 4; multiple open PRs already claim v4.
- Add required entities only through the single canonical migration lineage after PR #9/#16/#35/#49/#52 reconciliation.
- Keep this protocol design-only until a migration is approved and integration-tested on disposable databases.
- The current README explicitly says automatic ChatGPT memory synchronization is not implemented. AUREN must not claim to read or write ChatGPT's internal memory automatically.

## 10. Acceptance gates

- M1: every active memory has scope, source/provenance basis and validity metadata or an explicit USER_ASSERTED basis.
- M2: corrections produce explicit supersession links; stale entries are excluded from current-state retrieval.
- M3: task resumption reconstructs exact branch, commit, files, CI result, blockers and one next action.
- M4: retrieval trace identifies whether a miss occurred at write, index, query, ranking, scope or context-pack stage.
- M5: negative experiences are retrievable under matching conditions and do not become universal prohibitions outside their scope.
- M6: forget tests prove target non-retrievability and unrelated-memory preservation.
- M7: all mutations have append-only provenance and deterministic IDs/idempotency.
- M8: held-out, multi-seed and shuffled-order evaluation reports per-class metrics.
- M9: no migration is run against user data until canonical lineage, backup/restore and failure-injection gates pass.
- M10: every continuation begins by reading the latest canonical continuity record; if unavailable, the agent explicitly reports that gap.

## 11. Current implementation status

- DESIGN ONLY: this document.
- EXISTING: schema v3 memory types/status/scope/validity; FTS search; generic append-only change events; task table.
- NOT IMPLEMENTED: memory relation graph, continuity record enforcement, retrieval trace, selective unlearning workflow, benchmark runner, ChatGPT memory synchronization.
- NOT TESTED: public benchmark reproduction, AUREN-specific held-out memory evaluation, deletion attack suite, cross-session recovery.
- No user database, main branch or production data was accessed or modified by this protocol document.
