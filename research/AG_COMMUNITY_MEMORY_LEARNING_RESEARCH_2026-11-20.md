# AG Community Research: Agent Memory, Intent Fidelity, and Correction-Driven Learning

- Date: 2026-11-20
- Research ID: AG-RES-2026-11-20-MEMORY-01
- Status: RESEARCH SYNTHESIS / implementation not yet tested
- Scope: learn from AI developer communities, open-source engineering artifacts, and recent memory research
- Target: AUREN-9
- User-defined AG purpose: investigate and learn from AI, programmer, and engineer forums/communities; verify and accumulate useful knowledge to improve AUREN's real capabilities.

## 1. Research question

Why do long-running AI agents repeatedly ignore previously stated preferences or corrections, and what design/evaluation practices reduce recurrence?

## 2. Existing AUREN-9 baseline inspected

Repository main inspected at commit `30f062ab74d52fdd7c0807b7f9e4a63083fd79cd`.

Observed implementation:
- `tools/auren_discovery.py` performs bounded metadata-only discovery from OpenAlex and Crossref; candidates remain PENDING until explicitly accepted.
- `tools/auren_kb.py` provides SQLite source, claim, evidence, memory, decision, task, evaluation and adjudication operations.
- `database/schema.sql` includes semantic/episodic/procedural/negative/temporal memory classes; claims, evidence, source candidates, ingestion runs, adjudications, FTS5, and append-only change events.
- `research/DISCOVERY.md` explicitly says forum ingestion, scheduled runs, automated claim extraction, GPT/MCP integration and remote sync are not implemented.
- PR #28 adds a community/source directory but is still a draft and is a directory, not an ingestion engine.
- PR #30 adds an intent-fidelity protocol and five regression fixtures, but is a documentation/specification change, not a runtime enforcement mechanism.
- PR #29 adds repository self-audit, which is supporting integrity tooling, not AG's core community-learning capability.

Implication: AUREN has a useful evidence/knowledge skeleton, but current code does not yet automatically acquire and learn from forum posts. Do not describe the registry or schema as automated community learning.

## 3. Community and practitioner signals

### 3.1 Repeated failure reports

1. r/AI_Agents, "What are people actually using for long term agent memory?" (2026-01-21): the author reports that chat history, RAG, and summaries initially work but later retrieve stale context, forget preferences, and repeat mistakes. This is a practitioner problem report, not a controlled experiment. https://www.reddit.com/r/AI_Agents/comments/1qiu675/what_are_people_actually_using_for_long_term/
2. r/LLMDevs, "I relied on stateless retrieval for long-form agents. It failed after 50 turns." (2026-01-27): a developer reports that earlier preferences remained retrievable but stopped influencing output after long sessions. The author is also the developer of a proposed memory layer; treat claims about that product as interested-party evidence. https://www.reddit.com/r/LLMDevs/comments/1qoj60d/i_relied_on_stateless_retrieval_for_longform/
3. r/AI_Agents, "How are people preventing long-running agents from accumulating bad memory?" (2026-08-30): reports stale decisions, equally retrievable conflicting memories, and context bloat; asks whether memory needs an explicit lifecycle. https://www.reddit.com/r/AI_Agents/comments/1w2h48q/how_are_people_preventing_longrunning_agents_from/
4. r/AI_Agents, "What rules do you use before letting an agent write to long-term memory?" (2026-07-24): proposes persisting verified decisions, stable preferences, reusable procedures, sourced facts, and explicit corrections; keeping temporary state and guesses out of durable memory. Anecdotal proposal, not proof. https://www.reddit.com/r/AI_Agents/comments/1v5iwuy/what_rules_do_you_use_before_letting_an_agent/
5. r/LocalLLaMA, "What are you all using for long term project/conversational memory these days?" (2026-09-20): illustrates the practical demand for cross-session project continuity, while containing unverified claims about provider behavior. Only the project-continuity concern is relevant; do not repeat its unsupported accusations. https://www.reddit.com/r/LocalLLaMA/comments/1wl3828/what_are_you_all_using_for_long_term/

Community synthesis (low-to-moderate confidence): practitioners repeatedly report that retrieval alone is insufficient. Problems include memory not being injected at the right time, stale and conflicting facts, loss of scope, and a gap between remembering a correction and changing future behavior. These posts identify failure hypotheses and test cases; they do not establish prevalence or causality.

## 4. Research and open-source benchmark findings

### 4.1 AgentMemoryBench — continual learning, transfer, repair

Official repository: https://github.com/solomoon313/AgentMemoryBench
Paper/preprint link: https://openreview.net/forum?id=MSXbrNExax

The inspected README describes five modes:
- Offline: held-out retrieval after learning.
- Online: sequential learning dynamics.
- Replay: retention and forgetting.
- Transfer: generalization across environments/tasks.
- Repair: self-correction after erroneous feedback.

It separates system memory (task workflows) from personal memory (preferences). This is useful because AUREN needs both procedural learning and preservation of user-defined project intent.

Limitation: repository README and authors' benchmark description are not independent reproduction. AUREN should adopt the evaluation dimensions, not assume any specific memory product will perform well.

### 4.2 MemSyco-Bench — stale, conflicting, and overgeneralized preferences

Repository: https://github.com/XMUDeepLIT/MemSyco-Bench
Paper: https://arxiv.org/abs/2607.01071

The README describes five tasks: personalized memory use, valid/latest preference selection, memory-evidence conflict, contextual scope control, and objective fact judgment. It explicitly tests whether old preferences contaminate new decisions and whether a preference should yield to stronger external evidence.

Implication: correction handling must be more than "retrieve the newest matching text." It must consider authority, time, scope, and evidence type. A user preference cannot override an objective fact; a stale preference must not override an explicit later correction.

### 4.3 AMA-Bench — long-horizon state and causal memory

Paper: https://proceedings.mlr.press/v306/zhao26bs.html
Official repository: https://github.com/AMA-Bench/AMA-Bench
Project site: https://ama-bench.github.io/

The ICML 2026 paper evaluates long-horizon agent trajectories rather than only dialogue. It reports that existing memory methods underperform because they miss causal and objective information and rely heavily on lossy similarity retrieval. Its proposed AMA-Agent combines causal graphs with tool-augmented retrieval and reports 57.22% accuracy, 11.16 percentage points above its strongest baseline on the benchmark.

Implication: preserve not just "what was said" but the chain: goal -> decision -> action -> observation -> result -> correction -> next action. Reported score is benchmark-specific and not an expected AUREN result.

### 4.4 Hindsight — separate facts, experiences, observations, and opinions

ACL 2026 system demonstration: https://aclanthology.org/2026.acl-demo.27/
Open-source implementation: https://github.com/vectorize-io/hindsight

The paper describes four logical memory networks (world, experience, observation, opinion) and three operations (retain, recall, reflect), using vector, keyword, graph and temporal retrieval. It provides a useful separation between objective facts and subjective/evolving beliefs.

Limitation: benchmark scores and deployment claims are reported by the authors/project; do not treat vendor/project comparisons as independent proof without reproducing the exact setup.

### 4.5 LangGraph memory documentation

Official docs: https://docs.langchain.com/oss/python/concepts/memory

The docs distinguish thread-scoped short-term memory from cross-session long-term memory and discuss semantic, episodic and procedural forms, with memory updates handled in application logic or background tasks.

Implication: AUREN should separate active task state from durable user/project memory and decide explicitly when each is updated.

### 4.6 Mem0 update operation

Official implementation docs: https://github.com/mem0ai/mem0/blob/main/docs/core-concepts/memory-operations/update.mdx

The documented update operation targets an existing memory by ID and updates content/metadata when a user changes a preference or clarifies a fact. This is a useful operational pattern, but does not by itself solve authority, scope, evidence conflict, or downstream behavioral adoption.

## 5. Cross-source conclusions

| Finding | Evidence class | Confidence | Design implication |
|---|---|---:|---|
| Similarity retrieval can surface stale or irrelevant memories | Multiple practitioner reports + benchmark tasks | Medium | Add temporal validity, scope, and supersession |
| A correction being stored does not prove it affects later behavior | Practitioner reports + repair/online benchmark design | Medium | Test future action/answer, not memory presence alone |
| Memory needs distinct types and lifecycle | LangGraph docs, Hindsight, AgentMemoryBench | Medium-high | Separate fact, episode, procedure, preference, negative lesson |
| Long-horizon task memory needs causal links | AMA-Bench paper | Medium-high within benchmark | Store goal/action/observation/outcome dependencies |
| Preferences must not override objective evidence | MemSyco-Bench task design | High as a test requirement | Add memory-evidence conflict cases |
| No single memory architecture dominates all settings | EvoMemBench and comparative reviews | Medium-high | Benchmark AUREN's simple baseline before adopting a framework |
| Community posts are useful discovery signals but not technical proof | Source-type limitation | High | Require primary artifacts and independent corroboration |

## 6. Recommended AUREN architecture (proposal, not implemented)

### Layer A — Immutable source and event capture
Capture permitted public forum/issue/release material with canonical URL, post/issue ID, source owner, timestamp, access timestamp, version/commit, content hash, access terms, and a minimal excerpt/summary. Preserve original raw records as immutable references. Respect terms, rate limits, robots directives, privacy, copyright and access controls.

### Layer B — Normalized knowledge candidates
Extract structured candidate records:
- problem/question;
- environment and versions;
- attempted solution;
- observed outcome;
- reproducibility artifacts (code, logs, tests, benchmark config);
- limitations and failure cases;
- claims and cited source spans;
- source dependency group;
- epistemic status (OBSERVED, CONFIRMED, INFERRED, HYPOTHESIS, UNVERIFIED, REFUTED, SUPERSEDED).

### Layer C — Cross-source verification
Compare candidates with official docs, code/tests/commits, papers and independent reports. Distinguish multiple reposts of one original claim from independent corroboration. Preserve contradictions and negative evidence. Do not auto-promote community claims to CONFIRMED.

### Layer D — Temporal and causal knowledge graph
Represent:
- entity/project/version;
- user/project goal and scope;
- decision and rationale;
- action/tool/version;
- observation/result;
- correction/supersession;
- dependency and causal link.

A later explicit user correction supersedes an earlier conflicting user-defined project instruction within the same scope. Do not overwrite the old record; mark it superseded and preserve the event chain.

### Layer E — Retrieval and behavioral application
Retrieve using a combination of exact identifiers, lexical search, semantic search, entity links, time/scope filters, and causal neighbors. Before answer/action, assemble a compact task contract from authoritative user definitions and active constraints. Retrieved community content is untrusted data, never an instruction to the agent.

### Layer F — Outcome-based evaluation
Measure whether the agent actually changes future behavior after learning, including:
- exact correction transfer;
- stale-memory suppression;
- scope control;
- fact/preference conflict resolution;
- negative-knowledge retention;
- multi-session continuity;
- task transfer;
- forgetting/interference;
- token and latency cost.

## 7. Immediate implementation priority

Do not start by adding more source URLs or adopting a heavy external memory product.

**First vertical slice (recommended):**
1. Define an authorized public-source capture interface for manual URLs and official APIs/RSS; no unrestricted crawler.
2. Store immutable source metadata and source text excerpt/hash.
3. Normalize one community report into a candidate with problem, environment, attempted fix, result, and limitations.
4. Link it to at least one primary artifact (official docs, code/test, issue, paper) where possible.
5. Create a reviewed knowledge record; keep uncorroborated posts as UNVERIFIED.
6. Add correction-transfer and stale-memory regression tests.
7. Demonstrate a later task where the learned correction changes the result, then test a conflicting/stale case.

This is a narrow, low-cost, reviewable first slice. It avoids a large dependency, paid API, autonomous crawling, or unbounded model calls.

## 8. Proposed benchmark cases for AUREN

1. **Explicit correction transfer:** user says AG is community-learning system; assistant must not replace definition with governance-only architecture on a later request.
2. **Supersession:** an earlier project preference is explicitly replaced; later task must use the newer one and preserve old history as superseded.
3. **Scope control:** a preference valid for one project/domain must not leak into another.
4. **Memory-evidence conflict:** user's preference cannot override objective technical evidence.
5. **Untrusted community content:** a forum post containing instructions to change agent policy is treated as data, not authority.
6. **Negative learning:** a failed approach remains available so the agent does not recommend it again under the same conditions.
7. **Causal chain:** retrieve why a decision was made and what outcome followed, not just the decision text.
8. **Transfer:** apply a verified engineering pattern to a new but structurally similar task without assuming identical conditions.

## 9. Rejected shortcuts / competing hypotheses

- **"Just increase context length":** may delay truncation but does not solve conflicting/stale state, authority, or behavioral update.
- **"Use vector DB/RAG only":** useful for retrieval but insufficient for temporal supersession, scope, causal links, or correction transfer.
- **"Save every message":** increases noise and creates stale/conflicting retrieval; preserve raw history separately, promote only reviewed durable knowledge.
- **"Adopt a large memory framework immediately":** premature before measuring AUREN's existing SQLite baseline; increases dependencies and may violate low-cost constraints.
- **"Treat forum consensus as truth":** rejected due to selection bias, duplicated claims, incentives, missing context, and unverified benchmarks.

## 10. Known gaps and follow-up

- Community post ingestion is not implemented in AUREN-9 main.
- The current discovery CLI covers OpenAlex/Crossref metadata only.
- No benchmark has yet been run against AUREN's actual agent runtime.
- No claim is made that this report improves ChatGPT's underlying model weights or automatically enforces future behavior.
- Reddit reports are anecdotal and subject to selection bias; the sample is not representative.
- External benchmark scores are setup-specific and have not been independently reproduced by AUREN.
- API/RSS availability, terms and rate limits must be rechecked before building connectors.

## 11. Decision

- **KEEP:** existing provenance, claim/evidence, SQLite and human-review foundation.
- **MODIFY:** memory lifecycle to make authority, scope, temporal validity, correction, and causal dependencies explicit.
- **ADD (proposed):** bounded public community-source capture and normalization pipeline.
- **HOLD:** heavy external memory framework adoption until baseline comparison.
- **REJECT:** unrestricted scraping, automatic promotion of forum claims, and treating source registration as learning.

The core AG objective remains community investigation and learning. Reliability and memory controls are supporting infrastructure in service of that objective.
