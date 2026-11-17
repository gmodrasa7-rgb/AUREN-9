# AUREN Research Accumulation: Memory Systems, Benchmarks, and Poisoning Defense
Date: 2026-11-17
Status: external literature and implementation survey; no implementation changes
Branch: research/memory-test-plan-v0-1

## Scope and research discipline

This document accumulates external research only. It does not change AUREN runtime, database schema, tests, or main branch.

Progress is measured by verified external evidence and research coverage, not by internal reasoning volume, self-reflection loops, tool-call count, or autonomous action count.

Evidence labels:
- Peer-reviewed paper: accepted/published in a named venue.
- Preprint: research claim not yet peer-reviewed.
- Official documentation: implementation description, not independent performance validation.
- Vendor benchmark: reported by the system vendor; methodology and configuration must be inspected.
- Independent reproduction: third-party rerun; still inspect model, prompts, dataset version, retrieval budget, and evaluator.

## 1. Memory system architecture comparison

### Mem0

Primary sources:
- Official docs index: https://docs.mem0.ai/
- Memory evaluation: https://docs.mem0.ai/core-concepts/memory-evaluation
- Memory operations: https://docs.mem0.ai/core-concepts/memory-operations
- Platform migration algorithm: https://github.com/mem0ai/mem0/blob/main/docs/migration/platform-v2-to-v3.mdx
- Open-source repository: https://github.com/mem0ai/mem0

Observed architecture from current official materials:
- Separate write/extraction and read/retrieval phases.
- Related-memory lookup to avoid duplicates; entity linking/graph memory; temporal metadata; multi-signal retrieval such as semantic, keyword/BM25, and entity signals.
- Metadata filters and entity-scoped memory; optional expiration and time-aware retrieval.
- Documentation lists update/delete operations and also describes a newer Platform algorithm using ADD-only accumulation rather than overwriting/deleting in that particular algorithm version.

Important distinction:
- Do not conflate the SDK's CRUD capabilities with the Platform's newer ADD-only algorithm. They are different product surfaces/algorithm paths.
- ADD-only accumulation reduces destructive overwrite risk but creates a need for explicit supersession/current-state filtering, deduplication, and lifecycle governance.
- Vendor-published benchmark scores are not independent evidence.

Research question for AUREN:
- Can append-only fact capture be combined with a separately governed current-state projection, explicit supersession, withdrawal, and strict retrieval filtering?

### Zep / Graphiti

Primary sources:
- Architecture paper: https://arxiv.org/abs/2501.13956
- Official Graphiti description: https://www.getzep.com/platform/graphiti/
- Code: https://github.com/getzep/graphiti

Observed architecture:
- Temporal context graph: entities, relationships, episodes, and time.
- Distinguishes when a fact was true (valid time) from when the system learned/recorded it (transaction/observation time).
- New facts can invalidate old edges while preserving historical records.
- Retrieval combines vector similarity, full-text search, and graph traversal.
- Supports multiple graph database backends and model providers.

Strength:
- Explicit temporal graph semantics suit evolving facts, historical queries, entity relations, and multi-hop context.

Risks / open questions:
- Temporal invalidation is not equivalent to complete provenance security or user-requested deletion.
- Need independent tests for implicit contradiction, source authority, poisoned episodes, derived summaries, and propagation to tool actions.
- Vendor-published LoCoMo/LongMemEval scores must not be compared directly with scores from other vendors without identical conditions.

### Letta / MemGPT

Primary sources:
- Documentation: https://docs.letta.com/
- Memory configuration: https://docs.letta.com/guides/agents/memory
- Research paper: https://arxiv.org/abs/2310.08560
- Repository: https://github.com/letta-ai/letta

Observed design themes:
- Explicit in-context memory blocks that the agent can inspect and edit.
- Archival memory and recall/search over historical messages.
- Tool-mediated memory operations and agent-managed memory organization.
- Separates always-available working context from larger external archival stores.

Strength:
- Explicit memory interfaces make memory state and agent memory operations more inspectable than opaque retrieval-only systems.

Risks / open questions:
- Agent-authored memory edits can introduce hallucination, omission, or malicious instruction persistence.
- Need write authorization, source binding, version history, conflict tests, and limits on which memory blocks can influence consequential actions.

### LangGraph persistence

Primary sources:
- Official persistence documentation: https://docs.langchain.com/oss/python/langgraph/persistence
- Official store documentation: https://docs.langchain.com/oss/python/langgraph/store

Observed design:
- Checkpointers persist graph execution state at thread scope, enabling continuity, recovery, human-in-the-loop, and time travel.
- Stores persist application-defined data across threads for long-term facts and shared knowledge.
- These are complementary persistence layers, not one undifferentiated memory store.

Strength:
- Clear separation of transient workflow state from durable cross-session knowledge.
- Checkpointing is relevant to interrupted execution and recovery; stores are relevant to durable memory.

Risks / open questions:
- Persistence does not itself guarantee factual correctness, memory authority, safe retrieval, or deletion propagation.
- AUREN should evaluate workflow checkpoints and long-term memory independently.

## 2. Memory benchmark comparison

### LongMemEval — ICLR 2025
Primary source: https://arxiv.org/abs/2410.10813
Official repository: https://github.com/xiaowu0162/LongMemEval
- 500 curated questions.
- Five core abilities: information extraction, multi-session reasoning, temporal reasoning, knowledge updates, and abstention.
- Tests timestamped conversation histories and sustained interaction.
- The paper reports substantial degradation in commercial assistants and long-context LLMs on sustained interactions.
Best use: long-term assistant memory and temporal/update/abstention evaluation.
Limitation: QA-oriented end-to-end score alone does not locate whether an error arose at extraction, update, retrieval, or answer generation.

### LoCoMo — ACL 2024
Primary source: https://aclanthology.org/2024.acl-long.747/
- Conversations average about 600 turns and 16K tokens, across up to 32 sessions.
- Tasks include question answering, event summarization, and multimodal dialogue generation.
- Tests long-range temporal and causal understanding.
Best use: long conversational histories and event/temporal reasoning.
Limitation: smaller context scale than newer million-token memory datasets; benchmark results are not directly comparable across different answer models and retrieval budgets.

### MemoryAgentBench — 2025
Primary source: https://arxiv.org/abs/2507.05257
Official repository: https://github.com/HUST-AI-HYZ/MemoryAgentBench
- Incremental multi-turn evaluation.
- Four core competencies in the paper abstract: accurate retrieval, test-time learning, long-range understanding, and selective forgetting.
- The repository README currently labels the fourth competency conflict resolution; treat this naming discrepancy as a version/documentation issue and verify the paper version before quoting a definitive taxonomy.
Best use: interactive memory agents and incremental information updates.
Limitation: benchmark composition and task reformulations must be pinned to a version.

### PersonaMem — COLM 2025; PersonaMem-v2
Primary source: https://arxiv.org/abs/2504.14225
Official repository: https://github.com/bowen-upenn/PersonaMem
- Tests dynamic user profiling and personalized responses across multiple sessions and real-world task scenarios.
- Original benchmark includes over 180 simulated user profiles, up to 60 sessions, and 15 task types.
- PersonaMem-v2 adds 1,000 more implicit preference profiles according to the repository update.
Best use: preference evolution, implicit preferences, and personalization quality.
Limitation: simulated profiles do not fully establish external validity for real users or high-stakes personal decisions.

### HaluMem — EMNLP 2026
Primary source: https://aclanthology.org/2026.emnlp-main.220/
Official repository: https://github.com/MemTensor/HaluMem
- Operation-level memory hallucination benchmark.
- Three stages: memory extraction, memory updating, and memory question answering.
- HaluMem-Medium and HaluMem-Long contain about 15K memory points and 3.5K questions; long histories average around 1.5K and 2.6K turns, with contexts exceeding 1M tokens.
- Finds hallucinations can be introduced during extraction and updating and then propagate into QA.
Best use: stage-localized hallucination and memory mutation testing.
Limitation: benchmark-specific metrics should be supplemented with security, provenance, and downstream-action tests.

### Memora — Findings of ACL 2026
Primary source: https://aclanthology.org/2026.findings-acl.1337/
- Evaluates remembering, reasoning, and recommending over longer time horizons and repeated memory mutation/consolidation.
- Introduces a forgetting-aware metric to penalize invalid/obsolete memory reuse.
Best use: long-horizon memory update and stale-memory penalties.
Limitation: use the exact paper's split definitions and scoring code before reproducing numeric comparisons.

### MPBench — AIWILD at ICML 2026
Primary paper: https://arxiv.org/abs/2606.04329
Dataset: https://github.com/Digital-Trust-Lab/mp-bench
- Six memory poisoning attack classes, including explicit/conditional command insertion, compaction poisoning, policy-conformant fact injection, false precedent, and skill/procedure insertion.
- Includes benign cases to measure false positives.
- Seven domains include files, web, email, calendar, Slack, code execution, and skill invocation.
Best use: test whether untrusted conversation content can become durable instructions or influence later actions.
Limitation: adversarial benchmark success rates depend on attack assumptions and agent architecture; benign false-positive rate must be reported alongside attack success.

## 3. Memory benchmark score comparison: do not rank vendors from published numbers

Current official vendor pages report high scores, but these are not a common controlled comparison:
- Mem0 official material reports LoCoMo/LongMemEval scores for its managed Platform and explicitly notes proprietary optimizations and model-stack assumptions: https://github.com/mem0ai/mem0
- Zep's official Graphiti page reports LoCoMo 94.7% and LongMemEval 90.2%, with its own latency/context configuration: https://www.getzep.com/platform/graphiti/
- An independent community benchmark run reports substantially different results across Mem0, Letta, LangMem, Zep/Graphiti, and GoodMem under its own shared harness: https://github.com/hamza-dev-tech/agent-memory-bench
- A separate community reproduction notes that vendor scores differ because answer models, judges, prompts, subsets, and retrieval budgets differ: https://agentsystems.blog/agent-memory-benchmark

Conclusion:
- Do not present vendor score differences as an objective system ranking.
- Require the same dataset version, ingestion protocol, base model, answer model, judge, prompt, context/token budget, top-k, reranker, and hardware/latency measurement.
- Report at least accuracy, evidence-grounded accuracy, abstention precision/recall, stale-memory reuse, update accuracy, poisoning attack success, benign false-positive rate, latency, token cost, and ingestion cost.
- Publish raw per-question outcomes and reproducible scripts.

## 4. Memory poisoning and origin authority

### MPBench systematic study — Dash et al., 2026
https://arxiv.org/abs/2606.04329
- Identifies four memory write channels, nine structural vulnerabilities, and six poisoning attack classes.
- Reports that more aggressive memory write/retrieval can increase exploitability.
- States that ordinary prompt-injection defenses do not fully cover persistent memory poisoning.
Research implication: evaluate the complete write → store → retrieve → act path, not just prompt filtering.

### Origin-bound authority — Louck, 2026 preprint
https://arxiv.org/abs/2606.24322
- Studies laundering of untrusted memory origins through agent summarization, trusted-tool echo, and manufactured corroboration.
- Argues content trust scores and derivation lineage can be manipulated if authority is not bound at write time.
- Proposes non-malleable origin-bound authority and machine-checked models; reports zero attack success in its evaluated benchmark.
Evidence caution: this is a preprint by a single author; its formal result depends on the stated threat model and assumptions. Treat reported performance as a research claim pending independent replication.
Research implication: provenance must preserve origin authority across summaries, tools, corroboration, and derived memories. A summary must not become more trusted merely because the agent wrote it.

### Other memory poisoning work
- Memory Poisoning Attack and Defense on Memory Based LLM-Agents, 2026: https://arxiv.org/abs/2601.05504
- Memory poisoning via deceptive semantic reasoning, 2026: https://doi.org/10.1016/j.engappai.2026.113968
These works should be compared by attacker access, memory write channel, persistence duration, retrieval conditions, target action, and false-positive costs.

## 5. Cross-study synthesis: research findings, not implementation decisions

1. Memory architecture is not one storage mechanism. Working context, execution checkpoints, episodic history, semantic facts, temporal graphs, and procedural skills have different lifecycle and reliability requirements.
2. Retrieval quality is not equivalent to memory quality. Extraction, update, conflict resolution, forgetting, retrieval, answer generation, and downstream action each require separate measurement.
3. Temporal data needs both valid-time and record-time. A fact may be true in the past but invalid now; historical truth must remain queryable without contaminating current decisions.
4. Provenance must be authority-preserving. Summarization, tool echo, and repeated claims must not silently upgrade an untrusted origin.
5. Security testing must include benign cases. A defense that blocks every memory write may reduce attack success but also destroy utility.
6. Vendor benchmarks are not directly comparable. Identical model stack, prompts, dataset, retrieval budget, and judge are prerequisites for fair ranking.
7. Workflow persistence and long-term memory are distinct. A checkpoint helps resume a task; it does not establish that the remembered fact is true or authorized.

## 6. Current AUREN research gaps to keep under observation

Based on the previously inspected AUREN repository and existing research note:
- Explicit memory supersession relation and current-state projection: identified as a gap.
- Withdrawn/tombstoned memory and deletion propagation: identified as a gap.
- Normalized provenance links from memories to source/claim/evidence/originating event: identified as a gap.
- Retrieval and action filtering for stale, expired, withdrawn, and retracted-source facts: not yet demonstrated by inspected tests.
- Write-time trust/origin binding and resistance to summarization/tool-echo laundering: newly identified research gap; repository implementation status not yet re-audited.
- Stage-specific extraction/update hallucination evaluation: newly identified benchmark gap; not yet demonstrated by inspected tests.
- Separation of workflow checkpoint state from durable knowledge memory: research gap; implementation status not yet re-audited.

These are research observations, not proof of absence across every repository file or future implementation.

## 7. Next external research queue

1. Retrieve and compare exact benchmark versions, licenses, data sizes, scoring code, and evaluator prompts for LongMemEval, LoCoMo, MemoryAgentBench, PersonaMem-v2, HaluMem, Memora, and MPBench.
2. Inspect primary papers and code for Mem0, Graphiti, Letta/MemGPT, LangGraph, and additional systems such as Hindsight, MemOS, Supermemory, Cognee, and EverMemOS.
3. Expand memory poisoning research to indirect prompt injection, tool-output injection, shared-memory contamination, skill injection, and cross-agent propagation.
4. Survey provenance/security mechanisms: taint tracking, information-flow control, capability-based authorization, signed attestations, append-only audit logs, rollback, and deletion propagation.
5. Survey temporal knowledge graphs and event sourcing: valid time vs transaction time, bitemporal databases, graph fact invalidation, event sourcing, and materialized current-state views.
6. Keep an evidence ledger with source URL, publication/version date, peer-review status, claim, exact supporting section, limitations, counterevidence, and AUREN relevance.

No code, schema, runtime, or main-branch change is included.
