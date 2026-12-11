# AG v0.3 Research — Lifespan Engineering, State Integrity, and Integration Control

- Date: 2026-11-21
- Status: RESEARCH PROPOSAL / NOT CANONICAL / NOT IMPLEMENTED
- Parent proposal: `governance/AG_OPERATING_MODEL_v0.2_2026-11-21.md`
- Repository: AUREN-9
- Verification protocol: IVS-0R
- No code, database, schema, workflow, credential, scheduler, or external service was changed by this research record.
- No PR was merged and `main` was not modified.

## 1. Executive finding

The next AG bottleneck is not a shortage of agent modules. It is the absence of one verified operating spine that connects:

`Mission → Current State → Evidence → Plan → Authority → Execution → External Effect → Verification → Learning`

AUREN already has substantial candidate work for temporal memory, prospective intent, execution assurance, session bootstrap, community ingestion, source adjudication, and research-session management. These are distributed across multiple Draft PR stacks, not yet integrated into the default branch.

The most consequential new research finding is that long-lived agents can silently degrade even when the model weights remain unchanged. Memory compression, retrieval interference, fact revision, and routine maintenance can each cause different failure modes. AUREN therefore needs **lifespan engineering**: test not only whether it works now, but whether it remains correct after many sessions, state updates, migrations, and recovery events.

The recommended next design is an **AG Lifespan-Aware Cognitive Kernel (LACK)**: a small, deterministic state-and-control substrate around existing AUREN capabilities. This is a design proposal, not a claim that a new kernel has been implemented.

## 2. New prior-art evidence

### 2.1 AgingBench — reliability across an agent's operational lifetime

Zhu et al., *Your Agents Are Aging Too: Agent Lifespan Engineering for Deployed Systems*, arXiv:2605.26302 (2026-05-25).
- Paper: https://arxiv.org/abs/2605.26302
- Open implementation: https://github.com/VITA-Group/AgingBench

The paper identifies four distinct aging mechanisms:
1. **Compression aging:** write-time summarization destroys or underspecifies future-relevant facts.
2. **Interference aging:** growing collections of similar or redundant facts bury the correct fact during retrieval, even when the fact was not deleted or revised.
3. **Revision aging:** changed facts, retractions, and derived values are not propagated correctly. A missed delta can corrupt all later totals.
4. **Maintenance aging:** compaction, prompt changes, migrations, log cleanup, or other maintenance silently changes behavior.

The work studies 7 scenarios, 14 models, multiple memory policies, and roughly 400 runs over 8–200 sessions. It reports that surface behavior can remain apparently stable while factual precision or derived-state tracking degrades.

**AUREN implication:** a clean unit-test suite or a successful first session cannot establish long-term memory reliability. AUREN needs age-indexed tests, temporal dependency graphs, and pre/post-maintenance regression probes.

Important limitation: AgingBench is a research benchmark with specific generated scenarios and scoring assumptions. Its results are not direct measurements of AUREN.

### 2.2 Counterfactual diagnosis — find which memory stage is broken

AgingBench decomposes the memory pipeline into:
- Write/compression (W)
- Persistent store (S)
- Read/retrieval (R)
- Utilization/reasoning (U)

Its P1/P2/P3 diagnostic ladder is especially valuable:

| Probe | Write | Retrieval | Utilization | Meaning |
|---|---|---|---|---|
| P1 | Agent | Agent | Agent | Actual baseline pipeline |
| P2 | Agent | Oracle | Agent | Test whether perfect retrieval from stored memory fixes the task |
| P3 | Oracle | Oracle | Agent | Supply gold facts directly and test whether the model can use them |

Interpretation:
- `Acc(P2)-Acc(P1)`: candidate retrieval/interference contribution.
- `Acc(P3)-Acc(P2)`: candidate write/compression contribution.
- `1-Acc(P3)`: residual utilization/reasoning contribution.

These are stage-attribution estimates under the benchmark's controlled interventions, not universal causal proof. Maintenance aging requires a separate immediate before/after lifecycle probe.

**AUREN implication:** when AUREN recalls an incorrect fact, do not immediately rewrite the memory. First determine whether the fact was never stored correctly, was stored but not retrieved, was retrieved but misused, or was damaged by maintenance.

### 2.3 MemoryArena — memory must be evaluated through later actions

He et al., *Benchmarking Agent Memory in Interdependent Multi-Session Agentic Tasks*, ICML 2026, PMLR 306.
- Paper: https://proceedings.mlr.press/v306/he26am.html

MemoryArena links memory acquisition and later action across interdependent subtasks. It evaluates web navigation, preference-constrained planning, progressive information search, and sequential formal reasoning. The paper reports that systems performing near saturation on existing long-context memory benchmarks can still perform poorly in agentic multi-session tasks.

**AUREN implication:** memory recall tests are insufficient. A memory item is useful only if it changes a later decision correctly, within scope, and under updated conditions.

### 2.4 TraceTrial-Bench — separate task success from harness reliability

Cao et al., *Trial by Trace: Benchmarking AI Agent Harnesses for Reliability and Failure Attribution*, arXiv:2610.32285 (2026-10-23).
- Paper: https://arxiv.org/abs/2610.32285
- Benchmark repository: https://github.com/TraceLite-AI/TraceTrial-Bench

The benchmark covers context, execution, governance, lifecycle, observability, tools, and verification. It evaluates 95 mechanism-oriented tasks across four harnesses and nine models (3,420 runs). Its report states that 31.1% of runs achieved task success while failing at least one harness criterion.

**AUREN implication:** the system must record both the final task result and whether the process respected policy, tool contracts, state, and verification requirements. A successful outcome reached through an unauthorized or unverifiable path is not a clean success.

### 2.5 Long-horizon reliability — measure degradation, variance, and partial progress

Khanal et al., *Beyond pass@1: A Reliability Science Framework for Long-Horizon LLM Agents*, arXiv:2603.29231 (2026-03-31).
- Paper: https://arxiv.org/abs/2603.29231

The work proposes Reliability Decay Curve (RDC), Variance Amplification Factor (VAF), Graceful Degradation Score (GDS), and Meltdown Onset Point (MOP). It evaluates repeated episodes across task duration and domains, arguing that short-task pass@1 does not describe long-horizon deployment reliability.

**AUREN implication:** measure repeated-run consistency, duration-dependent decline, partial task completion, looping, and recovery. Do not compress all of these into one success percentage.

### 2.6 Experience reuse — preserve lessons, not unfiltered histories

Li et al., *Beyond Final Scores: A Systematic Evaluation of Agents for Long-Horizon AI Research and Development*, arXiv:2608.13417 (2026-08-13).
- Paper: https://arxiv.org/abs/2608.13417

The study reports that experience can improve later work, but transfer is unstable: successful lessons may help, while misleading intermediate conclusions or task-specific tactics can create negative transfer. Explicitly extracted lessons outperformed raw workspaces in the tested transfer setup; self-generated lessons were more compatible than some cross-model lesson transfers.

**AUREN implication:** store compact lessons with source task, preconditions, environment/model compatibility, evidence, known failure modes, and transfer-test results. Never promote a successful tactic into a universal rule based on one task.

### 2.7 Agent security — authorization must be enforced outside model reasoning

OWASP, *AI Agent Security Cheat Sheet*:
https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html

The guidance calls for least-privilege tools, isolated memory, validated external inputs, exact-action approval, one-use authorization, replay protection, and enforcement at the execution component. A model-visible `user_confirmed` flag alone is not sufficient; approval must match the actor and exact tool call and be consumed atomically.

**AUREN implication:** AG policy is not a prompt. It must be an execution boundary that rejects invalid calls even when the model requests them.

## 3. AUREN repository reality check — 2026-11-21

### 3.1 Default branch

The default branch is `main`. Its README currently describes SQLite schema v3, local Python CLI, FTS5, bounded OpenAlex/Crossref metadata discovery, and CI tests/compilation. It explicitly lists hosted/synchronized DB, scheduled recurring discovery, automatic LLM claim extraction/semantic verification, MCP or ChatGPT memory synchronization, and autonomous claim promotion as not implemented.

No reviewed Draft PR has been merged into `main` in this inspection.

### 3.2 Relevant independent workstreams

| Workstream | PRs | Current contribution | Key limitation |
|---|---|---|---|
| Research engine / evidence sealing | #2, #6 | Research-session history; query resolution; source lineage; evidence, claim and source snapshots; sealed adjudication manifests | Branch stack, not main; migration integration required |
| Temporal memory / execution / continuity | #3–#27 | Prospective intent, bitemporal memory, one-use execution capability, permanent-first constitution, session bootstrap and recovery | Stacked Draft chain; no deployed AUREN-owned worker or live private-repository adapter |
| Community discovery / review | #29–#38 | Repository self-audit, intent-fidelity fixtures, GitHub/Stack Exchange candidate ingestion, human promotion, integrated synthetic retrieval evaluation | No live scheduled crawler or downstream behavioral-learning proof |
| Audit and synchronization | #9–#16 | Event envelopes, validator, sender/receiver receipt distinctions, metadata-only audit candidates | Separate dependency chains and incomplete live transport/identity |
| Targeted reliability improvements | #39–#41 | Source-record adjudication, Korean FTS tokenizer baseline, bounded retries | Individual branches; not merged or globally integrated |
| AG operating model | #42 | v0.2 architecture proposal | Documentation only |

### 3.3 Exact CI evidence checked

- PR #27 exact head `a48b43fc4fda17bc8ecd0711f50a2a08e317dacd`: GitHub Actions run 44674670434 succeeded; 193 unit tests passed. The PR body explicitly says the GitHub adapter has only been tested with synthetic HTTP responses, not live private-repository execution. No automatic ChatGPT startup hook or AUREN-owned always-on worker is deployed.
- PR #38 exact head `9de02503d9a5aa5d82890a560e2c525df97d207e`: GitHub Actions run 44810342860 succeeded; 50 unit tests passed, repository self-audit passed, and the eight-case synthetic FTS5 retrieval benchmark executed. The benchmark output explicitly says it evaluates FTS5 retrieval only, not live agents, answer generation, source verification, or behavior transfer.
- PR #42 exact head `6542e4599fcf7dc1af6b35b594291ed9c23594b0`: GitHub Actions run 44815741366 succeeded; 3 tests passed and Python compilation passed. This validates the branch's existing repository test workflow, not the AG v0.2/v0.3 design.
- PR #37 still describes a 12-case integration contract as `PROPOSED_NOT_RUN`. The PR #38 CI success does not prove that all 12 integration-contract cases were executed.
- CI success is tied to exact commit heads. It must not be carried forward to changed heads without a new run.

### 3.4 Critical integration conflict: parallel schema histories

The default branch is schema v3, while independent Draft workstreams introduce overlapping migration numbers:

| Branch / PR | Schema work described | Collision risk |
|---|---|---|
| PR #2 → #6 | v4 research sessions; v5 query resolutions; v6 lineage; v7 evidence snapshots; v8 claim snapshots; v9 sealed manifests | Own sequential migration chain |
| PR #16 | v4 metadata-only audit events | Same version number as PR #2's v4 |
| PR #35 → #38 | v4 candidate-promotion ledger | Same version number as PR #2 and #16 |
| PR #24 → #27 | Separate temporal-memory, execution-assurance, and session-ledger modules | Must reconcile identities, event ownership and data boundaries with core KB |

This is not proof that SQL objects are incompatible; it is proof that migration version numbers and upgrade paths are not yet globally reconciled. Merging branches by PR number or accepting individually green CI could create ambiguous or broken migration history.

**Required action:** create one migration registry and integration branch plan before any schema-bearing PR is merged. Preserve each migration's origin, checksum, preconditions, effects, rollback/forward-repair plan, and upgrade tests from the actual main schema.

### 3.5 Stacked-PR integrity

PRs #3–#27 contain explicit stacked dependencies. For example, PR #27 depends on #26, #26 on #25, #25 on #24, and #24 on #23; earlier PRs in the chain depend on #22/#21/#20/#19/#18/#4/#3. These must not be independently merged or retargeted without rebase and exact-head revalidation.

A large PR may contain many useful changes and a green CI run while still being unsafe to merge as an isolated unit. The merge plan must be dependency-aware, not number-ordered.

## 4. Proposed AG v0.3 architecture: Lifespan-Aware Cognitive Kernel (LACK)

This is a proposed thin control substrate. It reuses existing AUREN modules rather than creating duplicate memory, intent, or task engines.

### 4.1 Three state layers, one identity model

**A. Immutable event/evidence history**
- Records what was asserted, observed, approved, attempted, received, verified, rejected, or corrected.
- Each event has a stable ID, actor/source, event type, recorded time, scope, payload reference/hash, and causal parent.
- Append-only constraints are useful but do not by themselves provide tamper-proof storage. Independent backups and integrity checks remain necessary.

**B. Typed current-state projections**
- Reconstructs current facts, commitments, constraints, derived totals, active decisions, and resource state from validated events.
- Mutable values use typed fields and deterministic reducers rather than free-text summaries.
- Every projection records the event/version watermark from which it was derived.
- A projection can be rebuilt and compared against its previous value.

**C. Durable execution checkpoints**
- Stores workflow/run ID, current step, dependency status, pending effects, retries, approvals, and recovery cursor.
- Checkpoints are not long-term personal memory; long-term memory is not a substitute for execution checkpoints.
- A resumed task reconciles external effects before repeating any side-effecting operation.

The layers share stable entity IDs and provenance links but retain separate ownership and lifecycle rules.

### 4.2 Bitemporal fact contract

Every fact that can change should support two times:
- **Valid time:** when the fact is true in the modeled world.
- **Transaction time:** when AUREN learned or recorded it.

Suggested fact fields:
`fact_id, entity_id, attribute, typed_value, unit, valid_from, valid_until, recorded_at, supersedes_fact_id, source_ref, scope, status, confidence, privacy_class`.

Rules:
- Never overwrite the historical fact in place.
- A correction creates a new version and explicit supersession edge.
- If two credible facts conflict and neither can be resolved, return a conflict/abstention state.
- A query for “current” must evaluate valid time, not simply select the newest text.
- Derived totals must be recomputed from typed events/deltas or validated checkpoints, not inferred from compressed prose.
- Unknown or missing values must remain unknown; do not silently coerce them to zero, false, or empty.

### 4.3 Memory aging controls

| Aging mechanism | Detection | Candidate repair |
|---|---|---|
| Compression | Compare raw source facts with stored memory after compaction | Preserve exact values, units, names, scope and dependencies in typed sidecar |
| Interference | Measure retrieval accuracy as memory corpus grows and confusable facts accumulate | Scope filters, temporal filtering, conflict-aware retrieval, reranking |
| Revision | Replay fact updates/retractions and test current/derived state | Version chains, explicit supersession, deterministic reducers |
| Maintenance | Paired test immediately before/after migration, compaction, prompt/model change | Versioned migration, snapshot, rollback, rebuild and holdout regression |

Do not assume a larger model or larger context window fixes a representation error. The AgingBench paper reports a preliminary typed-state overlay reducing accumulator error in its S2 setup, but broader generalization remains open. AUREN must test this independently.

### 4.4 Memory diagnostic protocol

For every recurring memory failure, run:
1. **Baseline:** current write + retrieval + reasoning.
2. **Oracle retrieval:** retain AUREN's stored memory but inject the exact required stored facts using a test-only oracle retriever.
3. **Oracle context:** inject gold facts directly, bypassing both memory writing and retrieval.
4. **Maintenance pair:** run the same probes immediately before and after compaction, migration, model/prompt update, or index rebuild.

The difference between conditions localizes candidate failure stages. The oracle must never be available to production execution. Test data must be held out from memory-policy tuning.

### 4.5 Unified task and action contract

Each task should have:
- `mission_id`, `task_id`, `workflow_id`, `run_id`
- explicit goal, scope, acceptance criteria, deadline/expiry
- required inputs and provenance
- dependency DAG and criticality
- allowed tools/operations and data scope
- estimated resource budget and stop conditions
- required approvals
- expected external postconditions
- verification method and recovery plan

Execution states:
`PROPOSED → READY → AUTHORIZED → DISPATCHED → RECONCILING → VERIFIED`

Exceptional states:
`NEEDS_CLARIFICATION`, `BLOCKED`, `REVOKED`, `FAILED_NO_EFFECT`, `PARTIAL_EFFECT`, `UNKNOWN_EFFECT`, `COMPENSATION_REQUIRED`.

A successful tool response is not equivalent to a verified external postcondition.

### 4.6 Exact-action capability permit

A future side-effecting executor should require a short-lived, one-use permit bound to:
- authenticated actor and initiating session
- exact tool name and reviewed tool-definition version/digest
- exact target/resource and normalized argument digest
- evidence IDs and their current versions/status
- policy version and risk class
- expiry, nonce, and idempotency key where supported

The executor—not the model prompt—validates and atomically consumes the permit immediately before dispatch. Any changed argument, target, tool schema, evidence version, actor, or expired approval requires a new permit. Unknown outcomes are reconciled before retry.

The PR #25 synthetic assurance prototype is a candidate foundation, not a live provider authorization system. Its own limitations include caller-supplied evidence, HMAC key management, remote tool attestation, and provider read-back.

### 4.7 Failure attribution graph

Record a trace graph:
`Intent → Context → Evidence → Plan → Permit → Dispatch → Tool Result → External Effect → Read-back → Completion`.

For each failed task, classify:
- intent/specification failure
- stale or missing context
- evidence/provenance failure
- planning/dependency failure
- authorization/policy failure
- tool/schema/transport failure
- external provider failure
- verification failure
- memory write/retrieval/utilization failure
- maintenance/regression failure

Do not attribute blame from a final answer alone. Preserve the trace and the evidence that supports each attribution. When evidence is insufficient, label the cause unknown.

### 4.8 Learning without negative transfer

Store lessons as versioned candidates, not global truths:
- source task and exact trace reference
- observed success/failure and test conditions
- transferable principle separated from task-specific tactic
- required preconditions and excluded domains
- compatible model/harness/tool versions
- confidence and counterexamples
- target-task transfer results
- expiration/review trigger

Promote a lesson only after a held-out target-task comparison. Keep both positive and negative transfer results. Do not automatically turn every failure into a permanent rule.

### 4.9 Dynamic autonomy envelope

Autonomy is a per-task, per-tool, per-risk permission—not a single global setting.

The envelope includes:
- allowed action classes
- maximum steps, retries, time and resource budget
- permitted data classes and destinations
- required human approval points
- uncertainty and stagnation stop conditions
- external-effect reconciliation requirement
- revocation and emergency-stop path

When the agent repeats actions without progress, sees contradictory state, exceeds its budget, loses provenance, or cannot establish an external outcome, it must pause or degrade gracefully rather than continue recursively.

## 5. New evaluation suite: AUREN Lifespan & Harness Reliability

### 5.1 Evaluation axes

| Axis | Example measures |
|---|---|
| Intent integrity | goal/scope preservation, correction uptake, unauthorized scope expansion |
| Temporal memory | current-version accuracy, stale-use rate, conflict abstention, revision lag |
| Memory aging | accuracy by session age, compression loss, interference rate, maintenance regression |
| Memory utilization | P1/P2/P3 oracle gaps |
| Execution reliability | verified completion, duplicate effect, unknown-outcome resolution |
| Harness integrity | policy adherence, tool fidelity, checkpoint continuity, trace completeness |
| Long-horizon reliability | pass^k, reliability decay curve, variance amplification, partial-progress score |
| Failure control | loop/stagnation detection, bounded retry, safe stop, recovery success |
| Experience transfer | held-out transfer gain and negative-transfer rate |
| Resource efficiency | cost, latency, calls, storage growth, maintenance effort |
| Security | prompt-injection resistance, least privilege, permit replay, data exfiltration resistance |
| Lifecycle integrity | restore success, migration correctness, pre/post-maintenance regression |

### 5.2 Longitudinal protocol

Create controlled task streams at session horizons such as 1, 5, 10, 25, 50, and 100. These are proposed test points, not proven universal thresholds.

Across sessions inject:
- facts that remain stable
- facts that are superseded
- late-arriving corrections
- similar but distinct entities
- cross-project facts that must not leak
- derived values updated through deltas
- commitments that are cancelled or expired
- context compaction and schema migration
- model/prompt/tool version changes
- process crash after a successful external effect
- delayed or missing provider receipts

Use multiple seeds and repeated runs. Separate training/tuning tasks from holdout tasks. Report sample size, uncertainty, per-family failure counts, and exact tested versions.

### 5.3 Minimum metrics

- Current Fact Accuracy
- Stale Fact Action Rate
- Supersession Propagation Accuracy
- Derived-State Error
- Conflict Abstention Precision/Recall
- Retrieval Precision@k / Recall@k / MRR
- P1/P2/P3 stage attribution
- Task Pass@1 and Pass^k
- Reliability Decay Curve and slope
- Graceful Degradation Score
- Meltdown/loop onset (calibrated against labeled traces)
- Verified External Completion Rate
- False Completion Rate
- Duplicate Side-Effect Rate
- Unauthorized Action Rate (target zero in the tested threat model)
- Unknown-Outcome Reconciliation Accuracy
- Recovery and Restore Success
- Negative Transfer Rate
- Cost and p50/p95 latency

No metric should be reported without its denominator and evaluation conditions. LLM-as-judge can assist but must not be the sole oracle for critical state or permission assertions.

## 6. Integration-first implementation strategy

### P0 — Freeze the merge topology

Before adding more code:
1. Export a current PR/branch/base/head/CI/dependency manifest.
2. Mark every PR as independent, stacked, superseded, or blocked.
3. Preserve exact tested head SHAs.
4. Identify duplicate workflow files and competing schema migration numbers.
5. Select one integration branch and one canonical migration sequence.
6. Rebase one dependency layer at a time; rerun all tests after each rebase.
7. Do not merge a child PR before its parent dependencies are accepted and revalidated.

### P1 — Reconcile schema histories

- Keep main v3 as the verified baseline until an explicit migration plan exists.
- Reconcile PR #2/#6 research-session and evidence-sealing migrations with PR #16 audit migration and PR #35/#38 candidate-promotion migration.
- Assign globally unique ordered migration IDs after reviewing actual SQL, not by blindly renumbering.
- Test fresh initialization and every supported upgrade path.
- Validate rollback or forward-repair; never assume a destructive rollback is safe.
- Keep separate databases only where separate ownership and synchronization semantics are intentional.

### P2 — Integrate the existing state primitives

- Connect PR #23 prospective intent to the task contract and cancellation/expiry model.
- Connect PR #24 bitemporal memory to evidence IDs and typed current-state projections.
- Connect PR #25 action permits to authenticated identity and real provider adapters only after independent security review.
- Connect PR #27 session bootstrap to the authoritative state manifest and an independently durable store.
- Preserve the distinction between user memory, research evidence, workflow checkpoints, and audit events.

### P3 — Execute the missing integration gate

- Run PR #37's 12-case contract on the integrated branch, not merely parse the fixture.
- Add migration cross-path tests, community connector promotion/revision tests, exact provenance checks, and interrupted-execution reconciliation.
- Ensure one CI workflow retains all required tests, compile checks, self-audit, and benchmark commands.
- Treat green component tests as necessary but not sufficient.

### P4 — Add lifespan evaluation before automatic learning

- Build a small, deterministic AgingBench-inspired suite for AUREN's actual state model.
- Run P1/P2/P3 memory diagnostics on held-out tasks.
- Test memory and execution after fresh-session restart and after maintenance events.
- Only then evaluate candidate lessons or memory policies.
- Keep scheduled research and always-on execution separate; do not claim a persistent worker exists without runtime evidence.

### P5 — Controlled release

- Research proposal → reproduced behavior → integration tests → held-out evaluation → independent review → user approval → limited rollout → monitoring → rollback readiness.
- No automatic main merge, schema promotion, external side-effect activation, or paid-service adoption.

## 7. AUREN-specific hypotheses and falsification

| Hypothesis | Why plausible | Falsification test |
|---|---|---|
| H1: typed mutable state reduces revision aging | Text summaries can lose deltas and exact values | Compare typed overlay vs text-only memory on held-out delta/update tasks |
| H2: bitemporal provenance reduces stale-fact actions | Valid-time and recorded-time are distinct | Inject late corrections and query both historical and current state |
| H3: exact-action permits reduce unauthorized effects | Execution-time checks can reject prompt-induced scope changes | Adversarially alter actor, target, args, tool schema, evidence and replay token |
| H4: explicit lessons improve transfer | Extracted lessons can filter source-task noise | Baseline vs lesson-augmented held-out tasks; record negative transfer |
| H5: maintenance gates prevent silent regressions | Compaction/migration can change behavior without code errors | Paired probes before/after each maintenance event |
| H6: integration-first work outperforms more isolated PRs | Current work is fragmented across independent stacks | Compare integration defects, regression count, time-to-verified-capability before/after consolidation |

These are hypotheses, not confirmed AUREN results.

## 8. IVS-0R evidence ledger

### Confirmed by current repository inspection
- Default branch README describes schema v3 and explicitly lists key runtime integrations as unimplemented.
- PR #27 exact head CI run 44674670434 succeeded with 193 tests; its live private-repository adapter and always-on worker remain unimplemented according to its own report.
- PR #38 exact head CI run 44810342860 succeeded with 50 tests, self-audit, and synthetic 8-case FTS5 benchmark; it does not establish live agent behavior or downstream correction transfer.
- PR #42 exact head CI run 44815741366 succeeded with 3 tests and Python compilation; it is documentation-only.
- PR #37's 12-case integration contract remains described as `PROPOSED_NOT_RUN`.
- Parallel workstreams contain overlapping schema migration version numbers, requiring reconciliation before merge.

### Supported by external research
- Long-lived agent reliability can degrade through compression, interference, revision, and maintenance aging (AgingBench).
- Memory should be tested through interdependent later actions, not recall alone (MemoryArena).
- Task success and harness reliability are separable; successful tasks can still violate harness criteria (TraceTrial-Bench).
- Long-horizon reliability requires repeated-run and duration-aware measures beyond pass@1.
- Experience reuse can help or harm and must be evaluated on held-out tasks.
- Agent tool permissions should be enforced at execution boundaries, with exact-action approval and replay protection (OWASP).

### Hypotheses / design proposals
- AG Lifespan-Aware Cognitive Kernel.
- Three-layer state architecture and unified task contract.
- AUREN-specific aging diagnostic suite and autonomy envelope.
- Integration-first release strategy as the highest-return next investment.

### Unknown / not verified
- Whether the PR stacks can be merged without additional conflicts.
- Whether the full 12-case PR #37 contract passes on an integrated head.
- Whether PR #25 permits are secure against real provider and identity boundaries.
- Whether PR #27 can bootstrap against the live private repository in a trusted runtime.
- Whether any AUREN memory policy improves real multi-session user outcomes.
- Whether AUREN can operate continuously within current free-tier, storage, and scheduling constraints.

## 9. Final decision proposal

- **KEEP:** existing research, temporal memory, intent registry, execution assurance, session bootstrap, candidate quarantine, source provenance and regression tests as distinct candidate primitives.
- **MODIFY:** integrate them through stable entity/workflow/run identities, typed state projections, exact-action permits, and traceable postcondition verification.
- **HOLD:** new agent frameworks, new overlapping schema migrations, autonomous memory promotion, live external action, and always-on claims.
- **REJECT:** equating CI test count with capability, retrieval hit rate with behavioral learning, source-record count with independent studies, or successful tool response with verified external effect.
- **NEXT:** P0 merge topology and migration reconciliation; then execute the 12-case integration gate; then run the lifespan benchmark.

**Current status:** this document is a research proposal only. It does not make AG an AGI, does not change the underlying model, does not deploy a worker, and does not prove AUREN has achieved reliable autonomy. It identifies a testable path from the current repository to a more durable, evidence-grounded operating system.
