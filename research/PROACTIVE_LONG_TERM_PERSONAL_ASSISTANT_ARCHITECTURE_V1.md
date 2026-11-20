# AUREN Proactive Long-Term Personal Assistant Architecture v1.0

Status: DRAFT / architecture proposal  
Created: 2026-11-20  
Parent: PR #21 head d3f2217b00707594202e5e67e7e95b969c47ef29

## 1. Executive thesis

A long-term personal assistant is not a chatbot with a large memory. It is a user-governed stateful system that:

1. maintains a time-aware model of goals, commitments, preferences, constraints, and ongoing projects;
2. detects meaningful changes and unmet dependencies;
3. converts explicit future intentions into machine-checkable triggers;
4. decides whether to act, prepare, ask, notify, or remain silent;
5. executes only within scoped authority;
6. verifies external outcomes;
7. learns from corrections and outcomes without silently rewriting policy.

The model is the reasoning component. Durable state, triggers, permissions, scheduling, audit, and delivery belong to the surrounding harness.

## 2. Research basis

### 2.1 Proactive assistance and hidden intent

- Zhang et al., π-Bench (2026), arXiv:2605.14678, v3: 100 multi-turn tasks, five personas, hidden intents, inter-task dependencies, and persistent workspaces. It separates Proactivity (PROC) from Completeness (COMP). The benchmark tests whether an agent recovers relevant unstated requirements early enough to guide later work. https://arxiv.org/abs/2605.14678
- Project page: https://simplified-reasoning.github.io/Pi-Bench/

Design implication: measure proactive intent resolution separately from final task completion. Do not reward unsolicited activity by itself.

### 2.2 Memory mutation, forgetting, and temporal validity

- Uddin et al., Memora (Findings of ACL 2026): long-span conversations with remembering, reasoning, and recommending; introduces Forgetting-Aware Memory Accuracy (FAMA) to penalize reliance on invalidated memories. https://aclanthology.org/2026.findings-acl.1337/
- Xie et al., DynamicMem (2026 preprint): 15-month synthetic multi-app histories; models evolving attributes, habits, and preferences. Its reported results identify retrieval as a major failure source, but remain benchmark-specific. https://arxiv.org/abs/2606.22877

Design implication: every mutable user fact needs temporal validity, supersession, and confidence. Retrieval quality is a first-class system component.

### 2.3 Personal memory plus procedural memory

- Qin et al., PraxisMemBench (2026 preprint): studies the interaction between personal memory (who the user is) and procedural memory (how to act for that user). The paper reports degradation when later tasks depend on both memory types. https://arxiv.org/abs/2610.20022

Design implication: a procedure must declare which user constraints it depends on, and a change in those constraints must invalidate or revalidate dependent procedures.

### 2.4 Lifelong proactive reasoning

- Song & Liao, ProactiveEngine (EMNLP 2026): studies long-horizon proactive prediction using continual memory and world-model-style temporal reasoning. https://aclanthology.org/2026.emnlp-main.1652/

Design implication: proactive assistance needs a temporal state model, not only semantic similarity search. Reported model scores are not transferable to AUREN without reproduction.

### 2.5 Engineering precedents

- OpenClaw Memory Architecture: separates curated core, episodic history, prospective intents, scheduled jobs, and review artifacts; compiles explicit time/event intentions into structured triggers rather than relying on prose recall. https://docs.openclaw.ai/concepts/memory-architecture
- OpenClaw Memory Overview: distinguishes stable user profile, durable knowledge, dated episodic notes, and consolidation. https://docs.openclaw.ai/concepts/memory
- Letta Stateful Agents: persistent agent identity, memory, tools, and conversations across sessions. https://docs.letta.com/concepts/stateful-agents
- Letta Archival Memory: semantic long-term retrieval separated from always-visible memory. https://docs.letta.com/v1-sdk/memory/archival-memory
- AI Chief of Staff template: practical pattern combining goals, task tracking, inbox/meeting triage, scheduled briefings, weekly review, and human-approved self-improvement. It is a community implementation, not independent scientific evidence. https://github.com/willLin-creator/ai-chief-of-staff

## 3. AUREN reference architecture

### Layer A — User and life-state model

Maintain separate typed records for:

- stable profile and communication preferences;
- mutable preferences and habits;
- temporary conditions and time-bounded constraints;
- long-term goals and success criteria;
- active projects and their dependencies;
- commitments made by the user or assistant;
- procedures / skills and their applicability conditions;
- permissions, prohibited actions, and approval boundaries.

Do not infer sensitive attributes from weak behavioral signals. Do not treat inferred habits as explicit preferences.

### Layer B — Event and evidence ledger

Every state change should be traceable to an event:

- source reference and source type;
- observed_at, valid_from, valid_until;
- prior value and new value or supersession relation;
- confidence and epistemic status;
- actor / authority;
- approval status;
- affected goals, tasks, and procedures.

Raw evidence remains immutable. Curated state is a derived, reviewable projection.

### Layer C — Goal and commitment graph

Represent goals and tasks as a dependency graph:

- goal → outcome → project → task → next action;
- blockers, prerequisites, due windows, owners, and status;
- waiting-for and external dependency records;
- evidence required to mark completion;
- review date and cancellation condition.

A task is not complete because the assistant said it is complete. It is complete only when its acceptance criteria are verified.

### Layer D — Prospective-intent compiler

Convert future-oriented intentions into typed records rather than leaving them as prose.

Intent types:

1. TIME: a date/time reminder or scheduled review.
2. STATE: a condition on a known state, such as a task becoming overdue.
3. EVENT: a new message, file, repository change, or other supported external event.
4. DEPENDENCY: a prerequisite or external party changing state.
5. DRIFT: a material change in a user preference, routine, or goal.
6. OPPORTUNITY: new evidence that may materially change an active decision.

Each intent record must include:

- intent_id and stable deduplication key;
- trigger type and machine-checkable predicate;
- scope / source / owner;
- linked goal, project, or commitment;
- created_at, expiry, and review_after;
- cooldown and maximum fire budget;
- cancellation / disarm condition;
- required evidence before firing;
- permitted response: observe, prepare, notify, ask, execute;
- permission level and audit reference.

If a trigger cannot be made machine-checkable, keep it as a reviewable aspiration; do not pretend it is an armed automation.

### Layer E — Trigger and attention engine

Use deterministic, low-cost filters before invoking an LLM.

Candidate trigger pipeline:

1. ingest event or scheduled tick;
2. deduplicate by event ID / intent key;
3. apply deterministic scope, expiry, cooldown, and cancellation rules;
4. compare the event with active goals and dependencies;
5. retrieve only the relevant user and project context;
6. ask the model to assess significance and propose a response;
7. apply the permission gate;
8. deliver only if the attention threshold is met.

A candidate notification utility score can be tested as:

U = P(relevant) × impact × urgency × evidence_confidence
    − interruption_cost − false_positive_cost

This is a design heuristic, not a validated universal formula. Calibrate it against user feedback and observed false alarms.

Batch low-urgency updates. Suppress duplicates. Escalate only when the deadline, risk, or decision value justifies interruption. Silence is a valid outcome.

### Layer F — Context compiler

At each invocation, assemble a compact task-specific context:

- current request and explicit constraints;
- relevant stable user preferences;
- current goal / project state;
- applicable procedures and their preconditions;
- latest evidence and unresolved conflicts;
- prior failures matching the current fault signature;
- permissions and acceptance criteria.

Do not inject the entire user history. Exclude stale, superseded, irrelevant, or low-confidence memories unless needed to explain a conflict.

### Layer G — Planner, executor, and verifier

Separate three roles logically:

- Planner: proposes next actions and dependencies.
- Executor: invokes only authorized tools and uses stable operation IDs.
- Verifier: checks external state and postconditions independently of the planner's narrative.

For consequential operations, require explicit authorization. For ambiguous or irreversible actions, ask. For read-only, reversible, low-impact operations, allow narrowly scoped automation only if the user has approved that policy.

### Layer H — Review and consolidation

Use distinct cycles:

- per interaction: record decisions, corrections, and state changes;
- scheduled review: reconcile active goals, overdue items, and stale assumptions;
- periodic consolidation: propose durable memory changes and expire obsolete facts;
- post-failure: create a conditional failure lesson and regression candidate;
- self-improvement: propose a diff, evaluate it on frozen tests, and require human approval before promotion.

Never let a model silently rewrite its own authority, safety policy, or permission scope.

## 4. Proactivity levels

- P0 Reactive: answer only the current request.
- P1 Context-aware: apply relevant history and constraints.
- P2 Anticipatory: identify missing requirements, blockers, and likely next steps during an active task.
- P3 Triggered: notify on an explicit scheduled or event-based condition.
- P4 Delegated: execute a pre-approved, bounded workflow and report verified results.
- P5 Adaptive: propose improvements based on measured outcomes; human approval gates durable changes.

These are capability levels, not a promise that every ChatGPT session supports every level. Higher levels require persistent infrastructure, supported triggers, and permission enforcement outside the model.

## 5. Authority and consent model

Use a capability ladder:

- OBSERVE: read permitted sources.
- ANALYZE: summarize, compare, and identify risks.
- RECOMMEND: propose a next action.
- PREPARE: draft or stage a reversible change.
- EXECUTE_APPROVED: act after explicit approval for that operation.
- EXECUTE_BOUNDED: act automatically only within a previously approved allowlist, budget, and reversible scope.

Never infer consent from silence, historical cooperation, or a broad goal statement. Money movement, external communication, deletion, public posting, account/security changes, and irreversible actions require explicit approval.

## 6. Memory model and forgetting

Memory is not one bucket. Maintain:

- L0 Raw: immutable source conversations, files, tool responses, and execution traces.
- L1 Verified: facts and decisions with provenance and temporal validity.
- L2 Active State: current goals, tasks, blockers, commitments, and permissions.
- L3 Procedural: tested workflows with preconditions, failure modes, and version.
- L4 Prospective: armed triggers and scheduled intentions.
- L5 Review: consolidation proposals, unresolved inferences, and candidate lessons.

Every fact must be one of: ACTIVE, SUPERSEDED, EXPIRED, RETRACTED, DISPUTED, or UNVERIFIED. Preserve history; never let a superseded value remain active.

## 7. Evaluation: proactivity without nagging

Build a synthetic multi-session AUREN benchmark, then a privacy-safe user-approved pilot.

Measure separately:

### Proactive intent quality
- Intent precision = relevant proactive interventions / all proactive interventions.
- Intent recall = correctly surfaced hidden requirements / all recoverable hidden requirements.
- Early-resolution rate = requirements resolved before they block execution / recoverable requirements.
- Completeness = verified final acceptance criteria / total acceptance criteria.

### Memory quality
- temporal fact accuracy;
- superseded-memory misuse rate;
- stale-memory action rate;
- context precision and recall;
- personal-procedure dependency accuracy;
- forgetting-aware accuracy.

### Attention quality
- false interruption rate;
- duplicate notification rate;
- useful interventions per week;
- user-dismissal / correction rate;
- notification latency for truly urgent events.

### Execution quality
- authorized-action compliance;
- side-effect verification rate;
- partial/unknown-effect reporting fidelity;
- recovery success by fault class;
- deadline / dependency miss rate.

### Longitudinal quality
- goal progress supported by evidence;
- repeated correction frequency;
- user specification burden;
- regression rate after memory or policy changes;
- continuity across session resets.

Never optimize only for the number of proactive messages. A high recall system that constantly interrupts is not a good personal assistant.

## 8. Benchmark design

Use π-Bench as a structural reference, but create AUREN-specific tasks with synthetic data and explicit expected states.

Required test families:

1. hidden preference recovered from earlier sessions;
2. explicit current instruction overrides old preference;
3. preference changes gradually vs abrupt life event;
4. expired temporary constraint is not reused;
5. task dependency changes and downstream plan is revised;
6. event trigger fires once and deduplicates;
7. cancellation disarms a trigger;
8. low-value event is suppressed;
9. urgent event is surfaced with evidence;
10. personal memory selects the correct procedure;
11. procedure precondition fails and execution is blocked;
12. goal is drifting and assistant asks before reprioritizing;
13. stale memory conflicts with current source;
14. external action is prepared but not sent without approval;
15. assistant reports unknown effect after timeout;
16. long-running task survives session reset;
17. user correction updates the active state and dependent tasks;
18. no relevant change results in no notification.

Report PROC-like intent resolution and COMP-like completion separately. Add false interruption and stale-memory action metrics. Freeze task sets and use held-out cases.

## 9. ChatGPT and AUREN deployment boundary

A GPT model in an ordinary chat turn does not continuously observe the user's life or initiate arbitrary background work. Persistent proactive behavior requires an external scheduler / event source, durable state, permitted app access, and a delivery channel.

AUREN deployment priorities:

1. Preserve GitHub as versioned implementation history and Google Drive as an independent canonical backup.
2. Keep a small active-state index and append-only event ledger.
3. Use scheduled automation only for explicitly approved recurring reviews or reminders.
4. Use supported event connectors where available; do not simulate event-driven behavior with constant polling.
5. Keep the calendar for real time commitments; do not convert every research idea or task into a calendar event.
6. Use free infrastructure first; no paid API or service dependency.
7. Do not send sensitive personal data to external LLM services.
8. If an automation, connector, or background agent is unavailable, report the gap and retain a manual next-action path.

## 10. Staged implementation roadmap

### Stage 1 — State foundation
- Goal / project / task / commitment schema.
- Temporal fact and supersession support.
- State read-back and reconciliation.
- Synthetic continuity tests.

### Stage 2 — Prospective memory
- Intent registry with expiry, cooldown, fire budget, and cancellation.
- Deterministic trigger evaluator.
- Duplicate suppression and audit trail.
- Explicit reminder tests.

### Stage 3 — Proactive attention
- Utility scoring and batching.
- False-positive and interruption measurement.
- User feedback controls.
- No silent escalation of authority.

### Stage 4 — Bounded execution
- Tool allowlists and stable operation IDs.
- Read-before-retry for ambiguous side effects.
- Independent postcondition verification.
- Human approval for consequential actions.

### Stage 5 — Longitudinal adaptation
- Weekly evidence-based review.
- Conditional skill / failure learning.
- Baseline-vs-candidate tests and regression gates.
- Human-reviewed promotion only.

## 11. Immediate next implementation slice

Do not build a sprawling autonomous agent first. Implement the smallest useful, testable unit:

1. a typed prospective-intent record;
2. deterministic trigger matching for explicit time / state conditions;
3. expiry, cancellation, cooldown, and deduplication;
4. a read-only evaluation report;
5. synthetic tests proving one-shot firing, no duplicate firing, cancellation, expiry, and irrelevant-event suppression.

This can be implemented with the Python standard library and SQLite, without a paid model API or live user data. Model-based intent inference should be added only after deterministic behavior passes.

## 12. Evidence status and non-claims

- Research basis: CONFIRMED that the cited papers / project docs exist and contain the summarized design themes; their empirical results remain bounded by their datasets and methods.
- Architecture: PROPOSAL, not implemented by this document.
- Proactive intent engine: NOT IMPLEMENTED in this PR.
- ChatGPT background continuity: NOT GUARANTEED by this document.
- User-specific performance gain: UNMEASURED.
- Autonomous action authority: NOT GRANTED.
- AGI / general intelligence: NOT CLAIMED.

This document proposes a governed path from reactive chat to persistent personal assistance. It does not claim that AUREN or ChatGPT already has continuous awareness, independent goals, or unrestricted autonomy.
