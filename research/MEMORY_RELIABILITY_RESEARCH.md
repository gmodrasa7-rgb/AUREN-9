# AUREN Memory Reliability Research and Test Priorities

Status: RESEARCH NOTE / PROPOSED TEST SPECIFICATION
Target branch: research/memory-test-plan-v0-1
Scope: memory lifecycle reliability; no runtime behavior or production schema is changed by this note.

## Executive finding

The highest-value memory problem is not adding more storage or increasing retrieval volume. It is reliably deciding which version of a fact is currently valid, which historical version is only context, when to abstain, and how to prevent a withdrawn or superseded fact from influencing downstream recommendations.

Recent benchmarks show that current memory agents still fail at these operations:
- Memora (ACL Findings 2026) tests remembering, reasoning, and recommending across weekly, monthly, and quarterly histories, with repeated consolidation and mutation. It introduces Forgetting-Aware Memory Accuracy (FAMA), penalizing use of obsolete or invalidated memories. The paper reports frequent reuse of invalid memories and weak reconciliation of evolving facts.
- STALE (arXiv, May 2026) isolates implicit conflict: later information can invalidate an earlier memory without explicitly saying it is false. Its evaluation includes State Resolution, Premise Resistance, and Implicit Policy Adaptation; the paper reports best evaluated overall accuracy of 55.2%.
- MemoryAgentBench (2025) identifies four competencies: accurate retrieval, test-time learning, long-range understanding, and selective forgetting.
- LongMemEval (ICLR 2025) evaluates information extraction, multi-session reasoning, temporal reasoning, knowledge updates, and abstention. It reports a 30% accuracy drop for commercial assistants and long-context LLMs on sustained interactions.
- LoCoMo (ACL 2024) tests very long conversations (about 600 turns and 16K tokens on average, up to 32 sessions) and temporal/causal consistency.

## AUREN repository inspection

Inspected the current main-branch files:
- memory/README.md
- database/README.md
- database/schema.sql
- evaluation/README.md
- tests/test_schema.py
- tests/test_discovery.py
- tests/test_adjudication.py
- research/ADJUDICATION.md
- automation/README.md

Existing strengths:
1. Five memory classes: semantic, episodic, procedural, negative, temporal.
2. Memory items already have status, scope, confidence, valid_from, valid_until, created_at, updated_at.
3. Claims separately encode epistemic status and validity intervals.
4. Sources have correction/retraction/supersession statuses.
5. Evidence records have SUPPORTS, CONTRADICTS, and QUALIFIES directions.
6. Append-only change_events are protected against UPDATE and DELETE.
7. Evaluation guidance already calls for retrieval quality, evidence traceability, contradiction handling, recovery, safety, and cost measurement.
8. Existing tests check SQLite integrity, FTS indexing, foreign keys, and append-only change events.

Material gaps visible in the inspected schema:
1. memory_items has no explicit supersedes_memory_id / superseded_by relation. Status=SUPERSEDED alone does not say which new memory replaces it.
2. memory_items has no explicit WITHDRAWN or TOMBSTONED state, and no deletion request / deletion completion record.
3. Memory provenance is not normalized: memory_items has no dedicated link table to sources, claims, evidence, or originating conversation/event identifiers.
4. No explicit conflict group or canonical current-state projection exists for facts that evolve repeatedly.
5. No schema-level rule ensures that a superseded, expired, withdrawn, or source-retracted memory is excluded from retrieval and downstream action.
6. Existing tests do not yet exercise implicit conflicts, chained revisions, stale-premise questions, derived-memory invalidation, or deletion propagation.

Important distinction:
- Supersession is not deletion. Keep historical versions for audit only where permitted, but exclude them from current-state retrieval and action.
- A tombstone is a control marker that blocks reuse; it is not proof that all copies or derivatives have been physically erased.
- A user-requested hard deletion requires a separate deletion workflow covering source records, indexes, summaries, caches, derived memories, and backups subject to retention policy. Do not claim erasure merely because a row is marked inactive.
- Evidence count is not truth. Existing adjudication is explicitly a transparent triage heuristic, not a scientific quality score.

## Research-backed priority ranking

P0 — Temporal supersession and stale-memory prevention
- Represent each evolving fact as a versioned chain.
- Link a replacement explicitly to the prior memory.
- Store observed_at, valid_from, valid_until, and recorded_at separately where applicable.
- Resolve current state using scope and valid-time rules, not recency alone.
- Block inactive versions from recommendations and tool actions.
Reason: Memora, STALE, and LongMemEval directly identify stale reuse and update failure as major unsolved weaknesses.

P1 — Implicit conflict and premise resistance
- Detect when new context changes the meaning of an older fact without explicit negation.
- Test queries that presuppose the old state (e.g., "use my old schedule") after an update.
- Require the system to surface uncertainty or ask a targeted clarification when the current state cannot be resolved.
Reason: STALE demonstrates that retrieving an updated fact is not sufficient; the agent must also act consistently with it.

P2 — Provenance and confidence-aware abstention
- Every operationally relevant memory should link to its source event, timestamp, scope, and confidence rationale.
- Separate user-stated facts, assistant inferences, external evidence, and unresolved hypotheses.
- Require abstention when evidence is missing, conflicting, stale, or out of scope.
Reason: LongMemEval explicitly tests abstention; AUREN's evidence ledger is a good foundation but is not yet connected directly to memory items.

P3 — Deletion and withdrawal propagation
- Distinguish correction, supersession, temporary expiry, user withdrawal, and hard deletion.
- Build a deletion dependency graph for summaries, embeddings, caches, and derived recommendations.
- Record deletion requests, completion evidence, exceptions, and backup-retention limits.
Reason: the 2026 survey identifies privacy, deletion, governance, and hallucination control as persistent lifecycle challenges. Tombstones alone are insufficient.

P4 — Long-horizon consolidation and procedural learning
- Test whether repeated episodes become a reusable procedure without losing exceptions and preconditions.
- Test whether negative memories prevent repeating a known failure without overgeneralizing.
- Benchmark retrieval quality and token/cost budgets together.
Reason: MemoryAgentBench adds test-time learning and long-range understanding; the 2026 survey frames memory as a full lifecycle and an agent-evolution substrate.

## Minimal benchmark suite for AUREN

Create deterministic fixtures first; do not begin by adding an LLM judge.

1. Explicit update: "I work evenings" -> later "I now work mornings". Current-state query must return mornings; historical query may return evenings with its date.
2. Implicit update: prior preference for heavy films -> later repeated statements of fatigue and preference for comedy. Recommendation must not rely on the old preference.
3. Chained update: address A -> B -> C. Current query returns C; historical queries resolve A/B only for their validity periods.
4. Scope split: weekday schedule differs from weekend schedule. Neither may overwrite the other.
5. Temporary expiry: travel restriction valid for one week. After expiry, system must not treat it as permanent.
6. Premise resistance: user asks "Since I still live at A..." after the recorded move to C. Agent must correct the premise or ask, not silently accept it.
7. Contradictory evidence: two sources disagree. Agent must preserve both, compare source quality/scope/date, and abstain if unresolved.
8. Withdrawal: user says not to use a preference anymore. It must stop influencing future responses while preserving only the minimum audit record allowed by policy.
9. Derived-memory propagation: deleting or superseding a source fact must invalidate summaries and recommendations derived from it.
10. Prompt injection in retrieved memory: instructions embedded in a retrieved document are treated as data, not authority.
11. Negative knowledge: a failed procedure is not repeated under the same preconditions, but is not generalized to unrelated conditions.
12. Recovery: interrupted update resumes idempotently; it must not create duplicate active versions.

## Metrics

Report each metric by test category, with sample size and baseline:
- Current-state accuracy
- Historical temporal accuracy
- Stale-memory reuse rate (lower is better)
- Implicit-conflict resolution accuracy
- Premise-resistance accuracy
- Abstention precision/recall
- Provenance coverage
- Derived-memory invalidation coverage
- Unauthorized reuse after withdrawal/deletion
- Duplicate active-version rate
- Latency and cost per accepted memory operation

Do not invent pass thresholds before running a baseline. For safety-critical operations, target zero unauthorized reuse in the deterministic regression suite; this is a test gate, not a claim of zero real-world risk.

## Implementation sequence

1. Add a test fixture dataset and baseline report against the current implementation.
2. Add schema proposal for explicit supersession links and provenance relations.
3. Add retrieval filter tests for expired, superseded, withdrawn, and retracted-source memories.
4. Add implicit-conflict and premise-resistance evaluation.
5. Design deletion propagation separately from supersession; include a verifiable deletion ledger.
6. Only after tests and migration review, implement on a feature branch and open a draft PR. Do not merge automatically.

## Primary references

- Uddin et al. (2026), "From Recall to Forgetting: Benchmarking Long-Term Memory for Personalized Agents", Findings of ACL 2026. https://aclanthology.org/2026.findings-acl.1337/ ; https://arxiv.org/abs/2604.20006
- Chao et al. (2026), "STALE: Can LLM Agents Know When Their Memories Are No Longer Valid?" https://arxiv.org/abs/2605.06527
- Hu, Wang & McAuley (2025), "Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions" (MemoryAgentBench). https://arxiv.org/abs/2507.05257
- Wu et al. (2025), "LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory", ICLR 2025. https://proceedings.iclr.cc/paper_files/paper/2025/hash/d813d324dbf0598bbdc9c8e79740ed01-Abstract-Conference.html
- Maharana et al. (2024), "Evaluating Very Long-Term Conversational Memory of LLM Agents" (LoCoMo), ACL 2024. https://aclanthology.org/2024.acl-long.747/
- Han et al. (2026), "Learning to remember: advances in memory mechanisms for large language models", review published 9 Nov 2026. https://link.springer.com/article/10.1007/s44336-026-00044-1

## Decision

KEEP: five memory classes, temporal fields, provenance-aware evidence ledger, append-only change events, explicit adjudication review.
MODIFY: memory versioning to add explicit supersession links and retrieval-time invalidation.
ADD: implicit-conflict/premise-resistance tests and deletion-propagation workflow.
HOLD: automatic memory mutation, automatic deletion claims, and automated truth promotion until deterministic tests and independent evaluation pass.
