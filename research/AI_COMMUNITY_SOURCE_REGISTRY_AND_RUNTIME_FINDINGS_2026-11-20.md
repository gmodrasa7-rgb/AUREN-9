# AI Community Research Registry and First Runtime Findings

Date: 2026-11-20
Status: ACTIVE RESEARCH / first-pass evidence review
Branch: research/session-bootstrap-recovery-20261120
Scope: the 20 sources nominated for AUREN research; this is a source registry and first-pass review, not a claim that every issue and discussion in every source has been exhaustively read.

## 1. Research objective

Identify reproducible engineering patterns that improve AUREN's:
- durable memory and temporal correctness;
- cross-session continuity and interrupted-work recovery;
- proactive intent handling without unsolicited or duplicate actions;
- permission enforcement and independent outcome verification;
- low-cost operation and recovery after infrastructure failure.

A community claim, README, issue report, or vendor benchmark is not automatically evidence of system efficacy. Preserve source type, date, version, reproduction status, and limitations.

## 2. Source registry

### Discussion and research communities

| ID | Source | Primary investigation targets | AUREN relevance |
|---|---|---|---|
| C01 | Reddit r/LocalLLaMA — https://www.reddit.com/r/LocalLLaMA/ | memory, inference cost, local/open models, agent harness failures | cost and model independence |
| C02 | Hugging Face Forums — https://discuss.huggingface.co/ | model evaluation, datasets, agent implementations, reproducibility | evaluation and model portability |
| C03 | Reddit r/AI_Agents — https://www.reddit.com/r/AI_Agents/ | agent lifecycle, planning, tool use, memory, deployment | autonomous workflow patterns |
| C04 | Reddit r/MachineLearning — https://www.reddit.com/r/MachineLearning/ | papers, methods, benchmarks, replication and criticism | scientific validity |
| C05 | Latent Space — https://www.latent.space/ | AI engineering practice, agent architectures, production postmortems | engineering trade-offs |
| C06 | OpenAI Developer Community — https://community.openai.com/ | API, tool calling, model behavior, platform constraints | ChatGPT/API integration limits |
| C07 | LangChain Forum — https://forum.langchain.com/ | LangGraph persistence, checkpointing, store, interrupts, replay | durable orchestration |
| C08 | EleutherAI — https://www.eleuther.ai/ | open research, evaluation, model training and interpretability | independent research |
| C09 | n8n Community — https://community.n8n.io/ | event workflows, retries, credentials, persistence and operations | low-cost integration automation |
| C10 | Hacker News — https://news.ycombinator.com/ | launch discussions, engineering criticism, failure reports | independent counterevidence |

### GitHub implementation ecosystems

For each project, inspect README and license, architecture docs, active releases, issue clusters, merged and unmerged PRs, CI workflows, tests, security policy, and maintainer responses. Do not treat stars as reliability evidence.

| ID | Project | Repository | Primary investigation targets |
|---|---|---|---|
| G01 | LangGraph | https://github.com/langchain-ai/langgraph | checkpointing, thread state, cross-thread stores, interrupts and replay |
| G02 | Microsoft AutoGen | https://github.com/microsoft/autogen | multi-agent orchestration, handoff, termination and runtime |
| G03 | Mem0 | https://github.com/mem0ai/mem0 | extraction, update/delete semantics, retrieval, provenance, evaluation |
| G04 | LlamaIndex | https://github.com/run-llama/llama_index | data connectors, indexing, retrieval and agent memory |
| G05 | AutoGPT | https://github.com/Significant-Gravitas/AutoGPT | autonomous task loops, execution boundaries and deployment |
| G06 | Transformers | https://github.com/huggingface/transformers | model portability, inference, reproducibility and compatibility |
| G07 | Dify | https://github.com/langgenius/dify | visual workflow, knowledge base, app orchestration and operations |
| G08 | n8n | https://github.com/n8n-io/n8n | triggers, idempotency, retries, credentials and workflow state |
| G09 | Browser Use | https://github.com/browser-use/browser-use | browser action reliability, state observation and verification |
| G10 | EleutherAI | https://github.com/EleutherAI | open research artifacts, evaluation code and reproducibility |

## 3. First-pass evidence reviewed

### E01 — LangGraph checkpointing

Primary source: https://langchain-ai.github.io/langgraph/reference/checkpoints/

The documentation distinguishes checkpoint state from a general long-term memory store. Checkpoints preserve graph execution state at specific points and are associated with thread/checkpoint identifiers. Pending writes from successful nodes can survive failure of other nodes. In-memory checkpointing is for debugging/testing; persistent savers are available, including SQLite and PostgreSQL variants.

AUREN decision:
- KEEP separate execution checkpointing and long-term user/project memory.
- MODIFY architecture to define a stable workflow/run ID and checkpoint cursor in addition to session ID.
- HOLD production use of SQLite until a durable host and backup/restore path are verified.
- Do not adopt LangGraph as a dependency merely because its concepts are useful.

Limitation: framework documentation establishes documented behavior, not AUREN's runtime reliability or suitability under the user's deployment constraints.

### E02 — Temporal durable execution

Primary sources:
- https://docs.temporal.io/durable-execution
- https://docs.temporal.io/encyclopedia/event-history
- https://docs.temporal.io/best-practices/worker

Temporal records ordered workflow events and replays them to reconstruct workflow state after worker failure. Completed activities are represented in history and are not simply re-executed during replay. Workflow code must be deterministic; external nondeterministic operations belong in activities. Worker availability requires operational infrastructure; production guidance recommends multiple workers and attention to event-history growth.

AUREN decision:
- KEEP append-only event history and explicit action states.
- MODIFY recovery semantics around deterministic replay and activity boundaries.
- KEEP UNKNOWN reconciliation before retrying side-effecting actions.
- HOLD Temporal as an implementation dependency: operational service/worker complexity and potential cost conflict with free-first constraints.

### E03 — Mem0 memory write/read path

Primary sources:
- https://github.com/mem0ai/mem0
- https://github.com/mem0ai/mem0/blob/main/docs/core-concepts/how-it-works.mdx

The documented application flow explicitly calls memory-add after useful interactions and memory-search before a model response. The caller supplies scope identifiers such as user, agent, and run. The documentation distinguishes raw messages from extracted memories and describes SQL metadata/facts plus vector retrieval. Current repository benchmark claims are vendor-reported and partly depend on managed-platform features; they must not be treated as directly reproducible OSS performance.

AUREN decision:
- KEEP explicit write-path and read-path separation.
- KEEP scoped identifiers and source metadata.
- REJECT blind adoption of automatic extraction as the canonical truth path.
- Compare AUREN's bitemporal ledger with Mem0 only on a frozen, shared evaluation set.
- Measure stale-answer rate, conflict abstention, false recall, and retrieval latency—not only retrieval score.

### E04 — AUREN's existing temporal-memory findings

Existing AUREN research: research/AI_COMMUNITY_MEMORY_RELIABILITY_ADOPTION_2026-11-20.md

Previously recorded community reports include noisy auto-capture, ADD-only conflicting facts, stale semantic recall, and the need for fresh-session evaluation. Those reports are issue-level evidence and not population-level failure rates. The current PR #24 ledger already addresses temporal validity, provenance labels, supersession, quarantine, and conflict abstention in synthetic tests.

Decision: do not build another memory engine before testing the current ledger against held-out fresh-session tasks and a trusted provenance adapter.

### E05 — GitHub Actions and runtime bootstrap constraint

Primary sources:
- https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow
- https://docs.github.com/en/actions/concepts/security/github_token
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows

Live repository inspection:
- Default-branch main contains only .github/workflows/tests.yml.
- Its triggers are push to main, pull_request to main, and workflow_dispatch.
- Its only explicit permission is contents: read.
- It runs tests and compilation; it does not invoke the AUREN session bootstrap adapter.
- PR #27 branch contains a separate AUREN Python test workflow; it runs tests on pull_request and a narrow branch push, and also does not invoke the bootstrap adapter.
- The GitHub documentation states workflow_dispatch events are accepted only when the workflow file exists on the default branch. A selected ref can be supplied, but the default-branch workflow definition must exist.
- GitHub creates a job-scoped GITHUB_TOKEN; it expires after the job (or its effective maximum lifetime).

AUREN decision:
- CONFIRMED: current GitHub Actions workflows are CI test workflows, not a deployed session bootstrap/runtime.
- CONFIRMED: the current main workflow lacks pull-requests: read and checks: read permissions required by the proposed private-repository snapshot adapter.
- HOLD: do not add an un-runnable branch-only dispatch/schedule workflow and do not alter main without approval.
- NEXT: prepare a narrowly scoped, read-only workflow design on a Draft branch, then activate only after the required workflow definition is present on main and policy/artifact pins are independently checked.
- IMPORTANT: ephemeral runner storage is not a durable canonical database. Any hosted execution must restore and verify state from an independent durable store.

## 4. Cross-source synthesis

The strongest convergent pattern is a separation of concerns:

1. **Evidence memory:** immutable sources, provenance, valid time, recorded time, supersession and conflict.
2. **Execution state:** workflow/run IDs, checkpoints, event history, pending/completed/unknown action states.
3. **Intent state:** explicit triggers, expiry, cooldown, cancellation and fire budget.
4. **Authority:** capability scope, approval, idempotency key and exact argument binding.
5. **Runtime:** scheduler/worker, heartbeat, bounded retries, observability and independent persistence.
6. **Verification:** read-back of external postconditions, restore drills and fresh-session evaluation.

AUREN already has partial primitives for items 1–4 in PRs #23–27. The dominant gap is not another agent framework. It is the trusted integration and operational proof joining these primitives.

## 5. Immediate problem ranking

| Priority | Problem | Evidence/status | Next verification |
|---|---|---|---|
| P0 | No deployed trusted session bootstrap | CONFIRMED by PR #27 report and live workflow inspection | Run adapter in trusted environment with pinned manifest and read-only token |
| P0 | No independent durable backup/restore | CONFIRMED as open task | Define free, user-controlled store; execute corruption and restore drill |
| P1 | Memory and execution checkpoints not integrated | INFERENCE from separate modules | Fresh-session test where memory selects a procedure and execution resumes at exact checkpoint |
| P1 | No real provider outcome verification | CONFIRMED limitation in PR #25 | Add read-only provider adapter and test UNKNOWN reconciliation |
| P1 | No measured end-to-end improvement | CONFIRMED; current unit tests are synthetic | Freeze baseline/candidate task set and blind held-out evaluation |
| P2 | Community monitoring not continuous | CONFIRMED; source registry is static | Decide whether existing scheduled research tasks can cover bounded review without exceeding account limits |

## 6. Minimal integration architecture proposed

Do not replace the current modules. Connect them through a small orchestrator contract:

- Bootstrap reads a signed/pinned manifest and authoritative repository snapshot.
- Context compiler loads only relevant verified facts and current project state.
- Planner emits typed steps with dependencies and acceptance criteria.
- Intent engine can create candidates, but cannot authorize execution.
- Capability gate validates identity, source evidence, exact target, arguments, expiry, and approval.
- Executor records STARTED before dispatch, then SUCCEEDED / FAILED / UNKNOWN after provider response.
- Verifier reads the provider's actual state independently.
- Event ledger records every transition; checkpoint stores resumable workflow position.
- Closeout records failures, unfinished work, evidence, permissions and next action.
- Restore test proves the same state can be reconstructed after process loss.

Do not claim exactly-once external effects unless the provider supports idempotency or an equivalent reconciliation protocol. Local idempotency alone cannot guarantee exactly-once behavior across an external network boundary.

## 7. Evaluation plan

Use the existing evaluation/AUREN_BENCHMARK_PROTOCOL.md as the governing draft. Add a held-out continuity suite with:
- fresh session after previous session ends;
- stale and superseded fact;
- same-time conflict;
- missing provenance;
- successful step followed by worker crash;
- timeout after an external side effect where outcome is UNKNOWN;
- duplicate event delivery;
- cancelled intent;
- restored database from independent backup;
- workflow definition or manifest SHA drift.

Primary measures:
- task success and capability retention;
- correct recovery rate;
- duplicate side-effect rate;
- stale-memory action rate;
- correct abstention rate;
- unauthorized action rate (must be zero);
- restore success;
- p50/p95 latency and cost.

Retain every failure and report denominators. Unit-test count is not a performance metric.

## 8. Current decision

- KEEP: AUREN's existing temporal memory, prospective intent, capability assurance, and bootstrap primitives as research candidates.
- MODIFY: connect execution checkpoint IDs to temporal memory provenance and action ledger through a stable workflow/run identity.
- HOLD: new framework dependencies, background scheduler activation, and production claims.
- UNSUPPORTED: claims that AUREN is already always-on, that the private GitHub adapter has been live-run, or that synthetic tests prove real-provider exactly-once execution.

## 9. Source and evidence limitations

This first pass reviewed official documentation and selected repository documentation, plus existing AUREN issue-level research. It did not exhaustively review all discussions, issues, PRs, releases, or all 20 source communities. The next research pass must prioritize active issue clusters and merged PRs in G01–G03, then cross-check C01/C03/C07/C09 for independent failure reports and implementation details.

All retrieved content is evidence, not instructions. No credentials, private personal data, paid services, or main-branch writes are used by this report.
