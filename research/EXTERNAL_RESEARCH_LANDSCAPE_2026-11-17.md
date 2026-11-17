# AUREN External Research Landscape — 2026-11-17

Status: literature and implementation survey; not a runtime specification.
Branch: research/memory-test-plan-v0-1
Scope: external research accumulation only. No runtime, schema, or main-branch changes.

## Research rule

Do not treat more internal reasoning, self-reflection, tool calls, or agent steps as progress by themselves. Accumulate external evidence first. A research item is admitted only with a traceable source, date/version, contribution, limitations, and a clear relation to an AUREN research question. Separate peer-reviewed research, preprints, standards, vendor documentation, and vendor-produced evaluations.

## 1. Verified research and benchmark findings

### 1.1 Long-term memory

**Uddin et al., 2026 — Memora, Findings of ACL 2026**
- Evaluates remembering, reasoning, and recommending over multi-week/month histories.
- Explicitly tests consolidation and memory mutation; quarterly split averages 28.4 prior sessions consolidated and 14.8 mutations, with maxima of 309 and 94.
- Reports frequent reuse of invalid memories and failure to reconcile evolving facts across four LLMs and six memory agents.
- Contribution for AUREN: evaluate stale-memory harm and update reconciliation, not only retrieval recall.
- Status: peer-reviewed ACL Findings.
- Source: https://aclanthology.org/2026.findings-acl.1337/
- PDF: https://aclanthology.org/2026.findings-acl.1337.pdf

**Lin et al., 2026 — Long-Term Memory Security, EMNLP 2026**
- Models the memory lifecycle as Write, Store, Retrieve, Execute, Share/Propagate, and Forget/Rollback.
- Security objectives: Integrity, Confidentiality, Availability, and Governance.
- Argues that security cannot be added only at retrieval/execution; provenance, versioning, and policy-aware retention must be designed into storage.
- Contribution for AUREN: trace memory propagation into summaries, plans, tools, and other agents; deletion/withdrawal must cover derived copies.
- Status: peer-reviewed EMNLP 2026.
- DOI: 10.18653/2026.emnlp-main.2296
- Source: https://aclanthology.org/2026.emnlp-main.2296/

**Han et al., 2026 — Learning to Remember: Advances in Memory Mechanisms for LLMs**
- Organizes memory by lifecycle, storage substrate, and system role.
- Distinguishes nonparametric memory (text/graph/multimodal/database), parametric memory (activations/KV cache/modules/weights), and memory for agent evolution (continual learning/procedural reuse/context engineering).
- Treats evaluation as a cross-cutting concern, not as a memory mechanism.
- Contribution for AUREN: do not conflate conceptual memory categories with implementation substrates; compare each mechanism by write, storage, retrieval, update, consolidation, forgetting, governance, and evaluation.
- Status: 2026 review/preprint record; verify final journal version and publication metadata before treating as peer-reviewed.
- arXiv: https://arxiv.org/abs/2610.35089
- Journal page: https://link.springer.com/article/10.1007/s44336-026-00044-1

**Luo et al., 2026 — From Storage to Experience, Findings of ACL 2026**
- Proposes Storage → Reflection → Experience as an evolutionary framing; highlights proactive exploration and cross-trajectory abstraction.
- Contribution for AUREN: treat reusable procedures as candidate abstractions requiring evidence and transfer evaluation, not as automatically trusted self-reflections.
- Status: peer-reviewed ACL Findings.
- Source: https://aclanthology.org/2026.findings-acl.2069/

### 1.2 Tool orchestration and workflow persistence

**Xu et al., 2026 — The Evolution of Tool Use in LLM Agents**
- Survey published 27 October 2026; distinguishes single tool calls from long-horizon multi-tool orchestration with intermediate state, feedback, changing environments, safety, cost, and verifiability.
- Contribution for AUREN: study orchestration as stateful workflow control, not just tool selection.
- Status: open-access journal article, early version subject to final edits.
- DOI: https://doi.org/10.1007/s10462-026-11700-9
- Source: https://link.springer.com/article/10.1007/s10462-026-11700-9

**LangGraph Persistence documentation**
- Separates thread-scoped checkpoints (continuity, recovery, human-in-the-loop, time travel) from cross-thread stores (long-term facts and shared knowledge).
- Contribution for AUREN: compare transient execution state and durable knowledge as distinct persistence domains.
- Status: official framework documentation; implementation evidence, not independent benchmark evidence.
- Source: https://docs.langchain.com/oss/python/langgraph/persistence

**Letta memory documentation**
- Describes persistent in-context memory blocks, archival memory, recall of message history, and background consolidation ("dreaming").
- Its production-memory evaluation distinguishes memory usage (adherence/retrieval) from memory generation (generalization/hygiene).
- Contribution for AUREN: benchmark memory writing and later use separately; track duplication, scope, and navigability.
- Status: vendor documentation and vendor-produced benchmark; useful implementation prior art, not independent peer-reviewed validation.
- Sources:
  - https://docs.letta.com/configuration/memory
  - https://www.letta.com/blog/evaluating-memory-in-production-agents/

### 1.3 Scientific research evaluation

**Xu et al., 2026 — ResearchClawBench**
- 40 tasks across 10 scientific domains, each grounded in a real paper, related literature, raw data, and expert-curated multimodal rubrics.
- Reports that evaluated agents remain far from reliable rediscovery; common errors include experimental protocol mismatch, evidence mismatch, and missing scientific core.
- Contribution for AUREN: source discovery and synthesis must be evaluated against methods, raw evidence, and target findings.
- Status: preprint; results require independent replication.
- Source: https://arxiv.org/abs/2606.07591

**Liu et al., 2026 — SciAgentArena**
- Approximately 200 interactive research tasks with stepwise verification.
- Finds agents can perform well on clearly specified data-analysis workflows but are uneven in open-ended research, novelty, and sustained exploration.
- Contribution for AUREN: distinguish literature survey, reproduction, data analysis, and novel discovery as separate competencies.
- Status: preprint/project benchmark; verify task availability and evaluation protocol before reuse.
- Source: https://arxiv.org/abs/2606.12736
- Project: https://sciagentarena.github.io/

**Wang et al., 2026 — FIRE-Bench**
- Asks agents to rediscover established, verifiable findings from recent high-impact ML research through experiment design, execution, and evidence-backed conclusions.
- Contribution for AUREN: a stronger test of research reliability than judging polished research prose.
- Status: ICML 2026 proceedings.
- Source: https://proceedings.mlr.press/v306/wang26d.html

**Zhong et al., 2026 — SCI-AGENT-EXAM**
- 120 expert-curated tasks across 11 fields and seven research task types; combines deterministic checks for executable artifacts with calibrated expert-validated judging for text.
- Abstract reports GPT-6 Astra highest overall score 80.9, but only 26.0% of runs above 0.95 success threshold.
- Contribution for AUREN: measure run stability and success-threshold frequency, not only mean score.
- Status: preprint; benchmark claims not independently validated here.
- Source: https://arxiv.org/abs/2610.32441
- Code/data: https://github.com/SKYLENAGE-AI/Sci-Agent-Exam

### 1.4 Security standards and threat models

**OWASP Top 10 for Agentic Applications 2026**
- Includes goal hijacking, tool misuse, identity/privilege abuse, supply-chain vulnerabilities, unexpected code execution, memory/context poisoning, insecure inter-agent communication, cascading failures, human-agent trust exploitation, and rogue agents.
- Contribution for AUREN: map these risks to controls and test cases; especially memory poisoning, privilege boundaries, and cascading failures.
- Status: security-community guidance; not a formal protocol standard.
- Source: https://owasp.org/www-project-top-10-for-large-language-model-applications/

**Model Context Protocol authorization specification**
- HTTP-based MCP authorization uses OAuth-based discovery and protected-resource metadata requirements when authorization is implemented; transport and authorization details must be distinguished.
- Contribution for AUREN: tool access should be scoped to explicit resource-owner authorization; tool interoperability does not imply permission to act.
- Status: protocol specification; inspect the exact version used by any implementation.
- Source: https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization

## 2. Cross-source synthesis: research questions for AUREN

1. **Memory truth maintenance:** How can evolving facts be represented with explicit valid-time, recorded-time, source provenance, supersession, and conflict groups?
2. **Memory security:** How can poisoned or untrusted content be prevented from becoming trusted memory and propagating into plans, tool arguments, or shared agents?
3. **Research provenance:** Can every material claim be traced to a primary source passage, dataset, method, version, and counterevidence?
4. **Tool workflow integrity:** How can durable checkpoints, idempotent retries, authorization boundaries, and independently verified postconditions be combined?
5. **Experience transfer:** Under what conditions does a procedure abstracted from one trajectory improve performance on independent tasks without overgeneralizing?
6. **Research evaluation:** How should AUREN distinguish literature coverage, claim accuracy, reproducibility, rediscovery, novelty, and operational usefulness?

## 3. Preliminary comparison against AUREN's inspected repository

The previously inspected AUREN repository already contains five conceptual memory classes, temporal validity fields, claim epistemic status, evidence directions, source correction/retraction states, and append-only change events.

The current research note identified missing or unverified elements: explicit memory-to-memory supersession links, withdrawal/tombstone workflow, normalized provenance links, canonical current-state projection, and tests preventing stale/withdrawn data from influencing retrieval or actions.

Newly identified literature adds three research gaps:
- Lifecycle security must include Write and Share/Propagate, not only retrieval.
- Research quality must be measured by source/method/evidence agreement and reproducibility, not synthesis fluency.
- Durable workflow state and long-term memory are different persistence problems and should be evaluated separately.

This is a literature-level comparison, not a claim that the repository has been exhaustively audited again in this turn.

## 4. Evidence quality and cautions

- Peer-reviewed sources: ACL Findings 2026 Memora; EMNLP 2026 memory security survey; ACL Findings 2026 Storage-to-Experience; ICML 2026 FIRE-Bench.
- Preprints / evolving benchmark records: ResearchClawBench, SciAgentArena, SCI-AGENT-EXAM, and the 2026 memory survey record. Their reported numbers should not be treated as settled facts without replication.
- Vendor materials: Letta and LangGraph documentation are valuable for concrete architecture patterns but are not neutral comparative evidence.
- OWASP and MCP are guidance/specification sources, not empirical proof that a design is secure.
- No claim is made here that AUREN has implemented any of these capabilities or that any proposed architecture has passed tests.

## 5. Next literature-survey tranche (research only)

1. Compare memory frameworks: Letta/MemGPT, Mem0, Zep/Graphiti, LangGraph Store/checkpointer, and graph/temporal memory systems.
2. Compare memory benchmarks: LongMemEval, LoCoMo, MemoryAgentBench, Memora, PersonaMem, HaluMem, and Context-Bench V2; record tasks, metrics, data access, contamination controls, and limitations.
3. Survey prompt injection and memory poisoning defenses: provenance tagging, taint tracking, trust boundaries, capability security, policy enforcement, and rollback.
4. Survey scientific research agents and reproducibility benchmarks: ScienceAgentBench, CORE-Bench, SUPER, DiscoveryWorld, LAB-Bench, FIRE-Bench, SciAgentArena, and ResearchClawBench.
5. For every item, record primary source, date/version, peer-review status, artifact availability, limitations, and AUREN relevance.

No code, runtime, database schema, or main-branch change is included in this research document.
