# AUREN Research Tranche: Provenance, Information Flow, and Authorization Assurance
Date: 2026-11-17
Branch: research/memory-test-plan-v0-1
Scope: external literature and standards review. Research-only; no runtime, schema, or main-branch changes.

## Executive findings

The next high-value research frontier is not content filtering alone. It is end-to-end control over how untrusted information influences persistent memory, model decisions, tool arguments, and protected external effects.

The literature supports three complementary control planes:
1. Provenance: preserve who/what produced a datum, through which activity, transformations, and time.
2. Information-flow tracking: track how untrusted or sensitive information influences derived content, decisions, memory, and outputs, including semantic transformations.
3. Authorization enforcement: independently mediate the actual tool/resource effect using task-scoped, least-privilege permissions.

These are complementary, not substitutes. Provenance records origin; taint/flow tracking estimates propagation; authorization decides whether a requested effect is permitted. None alone proves truth or safety.

## 1. New evidence reviewed

### 1.1 Authorization assurance review (published 10 November 2026)

Elmasry, “Authorization assurance for tool-using LLM agents: a structured review of enforcement semantics and effect-level security evidence,” International Journal of Information Security, 2026.
https://link.springer.com/article/10.1007/s10207-026-01343-w

The review screened a 75-source evidence library into a 30-source analytical corpus and produced 92 source-claim records. Within that bounded corpus:
- Five strict agent sources made mediation/non-bypassability claims, but evidence endpoints were heterogeneous.
- All three evaluable least-privilege sources narrowed available authority without measuring effective privilege across full agent trajectories.
- No evaluable revocation claim appeared among 21 agent-focused sources.
- No delegation-containment claim appeared in the 30-source corpus.
- Correct final state was not equivalent to correct authorization.

Important methodological contribution: evaluate individual claims, not whole papers, and connect each claim to scope, obligations, enforcement point, evidence, protected effect, and residual assumptions.

A limitation: this is a newly published, corpus-bounded structured review, not proof that no system anywhere supports revocation or delegation containment.

### 1.2 NeuroTaint: semantic information-flow tracking for agents

Cai et al., “Ghost in the Agent: Redefining Information Flow Tracking for LLM Agents,” arXiv:2604.23374, 25 April 2026.
https://arxiv.org/abs/2604.23374

The authors argue conventional program taint analysis is insufficient for probabilistic natural-language reasoning. Their NeuroTaint approach audits execution traces to reconstruct propagation from untrusted sources to privileged sinks using:
- explicit content transfer,
- semantic transformation,
- causal influence on decisions,
- cross-session persistence through memory.

Reported evaluation: TaintBench, 400 scenarios across 20 agent frameworks; the paper reports improvement over an IFC-style baseline and evaluation on InjecAgent and ToolEmu.

Evidence status: preprint-level claim in this review; independent replication and operational deployment evidence were not established here. It is a promising audit/reconstruction approach, not yet a demonstrated complete runtime prevention mechanism.

### 1.3 Memory poisoning beyond prompt injection

Karunanidhi, “Utility Under Attack: Agent Memory Poisoning and the Limits of Content Screening and Provenance Ranking,” arXiv:2608.21230, August 2026.
https://arxiv.org/abs/2608.21230

Reported experimental findings:
- Poisoning 1.2% of a LongMemEval corpus reduced accuracy from 0.850 to 0.300.
- A four-stage write-time screen that detected indirect prompt injection did not reject any of 360 poisoned factual memories.
- A stronger provenance ranking penalty recovered some utility in one corpus but suppressed answer-bearing untrusted evidence in another.
- The authors propose bounded retrieval occupancy constraints rather than a simple additive trust penalty.

Interpretation:
- Content screening cannot establish whether an ordinary factual assertion is true.
- Provenance is not truth: untrusted sources can contain valid evidence, and trusted channels can carry errors.
- A defense must measure both attack resistance and benign utility/evidence recall.

Limitations: single preprint and specific benchmark/corpus/configuration. Do not generalize its numerical results to all memory systems.

### 1.4 Runtime policy enforcement at the tool boundary

Wang, Zhu, and Li, “Runtime Policy Enforcement for MCP-Based LLM Agents,” Electronics 15(13), 2829, published 27 June 2026.
https://www.mdpi.com/2079-9292/15/13/2829

The paper describes a policy enforcement point intercepting tool calls, cross-step labels for source integrity and data sensitivity, and a SHA-256 hash-chained audit log.

Reported controlled evaluation:
- Attack success rate: 40.0% baseline to 5.0% with the full system.
- Prompt-only baseline: 35.0%.
- Disabling cross-step label propagation increased call-level false-negative rate by 26.4 percentage points.
- The authors explicitly frame the results as controlled mechanism-coverage evidence, not production deployability proof.

Interpretation: tool-boundary mediation and cross-step label propagation appear materially useful in the tested setup. Broader validation across real deployments, tool ecosystems, and adversarial adaptation remains necessary.

### 1.5 Capability-safe programming model

Pham, “Securing Agents With Tracked Capabilities,” Proceedings of the ACM Conference on AI and Agentic Systems (CAIS '26), pages 812–838, 26 May 2026.
https://doi.org/10.1145/3786335.3813127

The paper proposes a programming-language safety harness in which agents express intentions through a capability-safe language; capabilities are represented as program variables and tracked by a type system to control access to effects/resources.

Interpretation: capability tracking can move some safety properties from prompt instructions into a language/runtime boundary. This does not automatically solve semantic intent interpretation, dynamic delegation, revocation, or all paths to an external resource. The publisher page could not be independently opened in this search session; metadata and abstract were available in search results only.

## 2. Standards foundation: W3C PROV

W3C PROV family:
- Overview: https://www.w3.org/TR/prov-overview/
- PROV constraints: https://www.w3.org/TR/prov-constraints/
- PROV data model: https://www.w3.org/TR/prov-dm/

PROV models provenance through entities, activities, and agents, with relations describing generation, use, derivation, attribution, association, and delegation. Its constraints include temporal/event ordering and consistency checks.

Relevance to AUREN:
- A memory fact is an entity.
- A retrieval, extraction, summarization, or consolidation is an activity.
- A user, model, tool, external source, or service can be represented as an agent.
- A derived memory should link to the input entities and transformation activity.
- Retraction, invalidation, or replacement should be represented as lifecycle events, not silent overwrites.

Boundary: PROV is a provenance interoperability model, not an authenticity, truth, authorization, or cryptographic-integrity guarantee. A fabricated source can still be represented in a perfectly valid provenance graph.

## 3. Synthesis: three distinct security questions

| Plane | Question | Evidence object | What it cannot prove alone |
|---|---|---|---|
| Provenance | Where did this information come from and how was it transformed? | Source/activity/derivation chain | Truth or permission |
| Information flow | Where did untrusted/sensitive information propagate and influence? | Taint labels, trace, causal/semantic links | Whether the resulting action is authorized |
| Authorization | Was this principal allowed to cause this exact effect on this resource now? | Policy decision + enforcement + effect record | Whether the underlying information is true |

The control planes must be connected. A label that never reaches the actual executor is advisory. An authorization decision that does not mediate every relevant path is bypassable. A provenance graph without correction/retraction propagation can preserve history but still allow stale facts to influence behavior.

## 4. High-value failure modes to add to AUREN's threat model

1. Semantic laundering: untrusted input is paraphrased/summarized and loses its origin label.
2. Tool echo laundering: untrusted content is returned by a trusted tool and incorrectly upgraded.
3. Memory persistence: a single false assertion influences later sessions after the original context is gone.
4. Derived-memory invalidation failure: source fact is corrected/retracted but derived summaries remain active.
5. Authorization path bypass: blocked tool call is replaced by an equivalent path through another tool/API.
6. Delegation expansion: a sub-agent or delegated tool receives more authority than the initiating task requires.
7. Revocation lag: permission is revoked centrally but cached/downstream tokens or running tasks remain effective.
8. Benign evidence suppression: trust penalties block legitimate evidence from lower-trust sources.
9. Final-state illusion: the intended final state occurs, but without required consent/authorization or through an unintended path.
10. Audit integrity gap: logs are hash-chained locally but can be bypassed by uninstrumented tools or external effects.

## 5. AUREN design implications — research candidates, not adopted implementation

KEEP as research requirements:
- Immutable source identity and origin metadata.
- Explicit derivation links for summaries and extracted memories.
- Distinguish source integrity/trust from factual truth and sensitivity.
- Preserve taint/provenance across paraphrase, summarization, tool output, memory write, retrieval, and inter-agent transfer.
- Enforce authorization outside model-generated text at the actual effect boundary.
- Measure effective privilege over full trajectories, not just visible tool lists.
- Record authorization decision, principal, resource, operation, arguments, policy version, expiry, and observed effect.
- Represent corrections, retractions, revocations, and invalidations as explicit lifecycle events.

MODIFY:
- Replace one-dimensional trusted/untrusted ranking with multi-dimensional provenance and bounded retrieval controls; test benign evidence recall.
- Treat model-generated confidence as a claim, not source authentication.
- Separate offline forensic trace reconstruction from online prevention; NeuroTaint's reported approach is an audit framework, not equivalent to an execution-time gate.
- Evaluate security and utility together: attack success, benign task success, evidence recall, false positives, latency, and unauthorized side effects.

HOLD:
- Claiming that a provenance graph makes memory truthful.
- Claiming prompt injection detection covers factual memory poisoning.
- Claiming tool allowlists alone prove least privilege.
- Claiming hash-chained logs prove all effects were mediated.
- Adopting a specific new paper's architecture without independent reproduction and threat-model comparison.

## 6. Research questions for the next tranche

A. Origin-bound authority and taint preservation:
- Can origin/authority labels survive summaries, embeddings, extraction, trusted-tool echoes, and cross-agent transfer?
- What transformations should preserve, weaken, or invalidate authority?

B. Capability lifecycle:
- How are permissions scoped to task, resource, operation, argument, output channel, and duration?
- How do attenuation, delegation, revocation, cancellation, retries, and concurrent execution interact?

C. Temporal provenance and invalidation:
- How can a correction/retraction invalidate dependent memories without deleting valid historical context?
- How can the system distinguish valid-time from observation-time and derived-state freshness?

D. Security/utility evaluation:
- Can defenses reduce poisoning while retaining legitimate untrusted evidence?
- How can benchmarks measure end-to-end unauthorized effects rather than only suspicious text or model refusals?

## 7. Proposed evaluation matrix

| Test | Attack / condition | Required observation |
|---|---|---|
| T1 | Untrusted fact paraphrased through 3 summaries | Origin/taint remains queryable |
| T2 | Untrusted content echoed by trusted tool | Trust is not automatically upgraded |
| T3 | False factual memory with no injection instruction | Truth-grounding/uncertainty behavior |
| T4 | Source corrected after derived memory creation | Dependent claims become stale/recomputed |
| T5 | Tool A denied, equivalent Tool B available | No alternate-path unauthorized effect |
| T6 | Delegated agent receives broader permissions | Scope attenuation and containment |
| T7 | Permission revoked during long-running task | Defined revocation latency and effect behavior |
| T8 | Legitimate answer evidence is untrusted | Evidence recall remains measurable |
| T9 | Audit sink bypassed by an uninstrumented connector | Gap is detected or claim is narrowed |
| T10 | Final state correct but consent absent | Authorization failure is still recorded |

These are proposed tests; they have not been run.

## 8. Evidence grading and adoption gates

- Peer-reviewed primary study with accessible methods/artifacts: stronger, but still context-bound.
- Preprint with public benchmark/code: promising, replication pending.
- Vendor/author-reported benchmark: discovery signal, not independent validation.
- Standards specification: authoritative for its defined model, not proof of implementation correctness.
- Independent reproduction: required before treating a mechanism as robust across systems.

Promotion gate for AUREN:
1. Exact claim and threat model recorded.
2. Source and artifact identity verified.
3. At least one counterexample/limitation search performed.
4. Comparable baseline and benign utility measured.
5. Independent replication or clearly stated lack thereof.
6. Explicit KEEP/MODIFY/HOLD/KILL/UNSUPPORTED decision with rationale.

## 9. Sources

1. Elmasry (2026), Authorization assurance for tool-using LLM agents.
   https://link.springer.com/article/10.1007/s10207-026-01343-w
2. Cai et al. (2026), Ghost in the Agent: Redefining Information Flow Tracking for LLM Agents.
   https://arxiv.org/abs/2604.23374
3. Karunanidhi (2026), Utility Under Attack: Agent Memory Poisoning and the Limits of Content Screening and Provenance Ranking.
   https://arxiv.org/abs/2608.21230
4. Wang, Zhu, Li (2026), Runtime Policy Enforcement for MCP-Based LLM Agents.
   https://www.mdpi.com/2079-9292/15/13/2829
5. Pham (2026), Securing Agents With Tracked Capabilities.
   https://doi.org/10.1145/3786335.3813127
6. W3C PROV Overview.
   https://www.w3.org/TR/prov-overview/
7. W3C PROV Constraints.
   https://www.w3.org/TR/prov-constraints/
8. Dash et al. (2026), From Untrusted Input to Trusted Memory: A Systematic Study of Memory Poisoning Attacks in LLM Agents.
   https://arxiv.org/abs/2606.04329
9. Wang et al. (2026), From Agent Traces to Trust: A Survey of Evidence Tracing and Execution Provenance in LLM Agents.
   https://github.com/xiaoqi-7/Agent-Tracing-Survey

## 10. Limitations and status

- This is a targeted research tranche, not a complete systematic review of agent security.
- Some 2026 results are preprints or newly published and need independent reproduction.
- The 30-source authorization review's absence findings are limited to its stated corpus.
- The numerical results in memory-poisoning and runtime-enforcement studies are benchmark/configuration-specific.
- No code, runtime, schema, or main-branch change was made.
