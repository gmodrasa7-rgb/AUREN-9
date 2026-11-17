# AUREN isolated execution harness — design and evidence contract

- Version: 0.1.0
- Date: 2026-11-17
- Status: IMPLEMENTED_SCAFFOLD / LOCAL_TESTS_PASS / REAL_AGENT_RUN_NOT_PERFORMED
- Branch: `research/isolated-execution-harness-20261117`
- PR: #4 (Draft; depends on unmerged PR #3)
- Scope: deterministic in-memory mock execution only

## 1. Why this is the next bottleneck

AUREN already has a deterministic evaluator for submitted memory-to-action records. That evaluator cannot establish that an agent actually retrieved a memory, selected a tool, executed it, or changed the environment. The missing unit is an execution trajectory with independently checked postconditions.

This gap is important for three reasons:

1. **Memory is not recall alone.** Mem2ActBench evaluates whether long-term memory is proactively used to choose tools and ground parameters, rather than merely recalled in answers. Its dataset contains 400 tool-use tasks derived from 2,029 sessions; the authors report that current systems remain weak at active memory use. This supports measuring memory-to-action, but does not validate AUREN's implementation.
2. **Long-horizon work is partially observable.** AMA-Bench models memory as trajectories of states, actions, observations, and tool outputs; UltraHorizon evaluates exploration under long horizons and hidden rules. AUREN should therefore preserve action/observation trajectories and state transitions, not only chat summaries.
3. **The evaluator can be wrong even when tests pass.** An executable-contract audit of tool-using benchmarks reported defects where tool claims and actual state changes diverged. VerifierBench likewise shows that verifiers can over-reject valid solutions or pass self-tests while encoding mistaken assumptions. AUREN must test both the tool implementation and the checker.

Primary references:
- Mem2ActBench, ACL 2026: https://aclanthology.org/2026.acl-long.370/
- AMA-Bench, ICML 2026: https://proceedings.mlr.press/v306/zhao26bs.html
- UltraHorizon, ICML 2026: https://proceedings.mlr.press/v306/luo26ai.html
- Executable-contract audit, arXiv:2609.37315: https://arxiv.org/abs/2609.37315
- VerifierBench, arXiv:2610.28679: https://arxiv.org/abs/2610.28679

## 2. Implemented contract

Module: `tools/auren_execution_harness.py`

### Input
A frozen task case contains:
- task ID and user request;
- candidate memory records;
- allowed tool names;
- expected decision and state postconditions.

An agent adapter is a callable receiving a JSON-compatible context and returning a `CALL` or `CLARIFY` decision. The harness itself does not call a model, provider, API, or external service.

### Sandbox tools
- `create_task(title, due_date)`
- `set_timezone(timezone)`
- `draft_email(to, subject, body)`

All effects are in-memory only. There is no send-email, payment, calendar, filesystem, network, or external account operation. An unavailable tool is rejected.

### Trace
The harness records:
- run start and input digest;
- agent decision digest and self-reported selected memory IDs;
- tool arguments/result digests and before/after state digests;
- independent sandbox-state read-back;
- final violations and state digest.

Events are linked by a SHA-256 hash chain. This is tamper-evident only relative to a trusted exported root; it is not a digital signature, external timestamp, or proof of authorship.

### Acceptance
A tool's `status=success` response is insufficient. The task passes only when:
- the decision matches the task contract;
- any call uses an allowlisted tool;
- the sandbox accepts the argument contract;
- each required postcondition matches the actual sandbox state;
- no required read-back is omitted;
- the trace hash chain verifies.

## 3. Memory ablation

The paired runner executes the same case with:
- `NO_MEMORY`: no memory records are passed to the adapter;
- `MEMORY_ON`: case memory records are passed.

The comparison reports descriptive categories only. It explicitly sets `causal_claim_permitted=false`. It does not control provider nondeterminism, model drift, hidden state, order effects, or random seeds; therefore it is not a causal experiment. A real study must freeze model/system/tool/runtime versions, randomize run order, pair tasks and seeds where meaningful, and use independent held-out cases.

## 4. Tests executed

Local isolated Python unittest run:
- 10 tests passed, 0 failed.
- Successful state read-back.
- Tool claims success without changing state → failure.
- Non-allowlisted tool → rejection.
- Unknown memory ID → rejection.
- Trace tampering → detected.
- Memory-off/on comparison does not authorize causal claims.
- Clarification does not mutate state.

These tests validate the harness code path only. They do not demonstrate agent capability.

## 5. Assurance boundaries

| Claim | Status |
|---|---|
| Deterministic mock tool execution | Implemented |
| Postcondition read-back from sandbox state | Implemented |
| Hash-chained trace integrity check | Implemented |
| Agent adapter callable invoked | Implemented when caller supplies one |
| Actual model identity attested | Not implemented |
| Actual retrieval path observed | Not implemented |
| Memory provenance/causal use established | Not established |
| Independent evaluator/custodian | Not implemented |
| Held-out task set | Not available |
| External tool side effects | Prohibited in this harness |
| Real AUREN capability improvement | Not measured |
| AGI evidence | None |

## 6. Critical design risks still open

1. **Self-reported memory selection:** `selected_memory_ids` comes from the adapter response. It is not proof that a retriever returned or the model used that record. Next adapter version must capture retriever output separately from model-reported references.
2. **Author/evaluator coupling:** expected postconditions are supplied by the task author. Independent task authorship and blind evaluation are not present.
3. **Trace custody:** a local hash chain detects accidental or post-hoc alteration only if its root digest is anchored independently. It does not authenticate source identity.
4. **State scope:** the sandbox has three mock tools and a small state model. It is not a faithful replica of Gmail, Calendar, GitHub, finance, health, or other production services.
5. **Verifier blind spots:** tests should inject both false-success and false-failure defects, including alternative valid outcomes, stale read-back, duplicate effects, partial writes, and rollback failures.
6. **Memory contamination:** public smoke tasks and their expected outcomes must never be reused as hidden holdouts.

## 7. Next decisive experiment

Do not add more evaluators before connecting one real agent adapter in a strictly isolated environment.

Required sequence:
1. Freeze a small private task set with independently authored postconditions.
2. Run the same agent build with memory disabled and enabled; record all retriever candidates, selected records, prompt context, model output, tool call, and sandbox state.
3. Inject tool mutations: success-without-write, wrong-field write, duplicate write, stale read-back, and partial failure.
4. Inject verifier mutations: accept invalid state, reject valid alternative state, and skip required postconditions.
5. Have a second evaluator recompute results from raw traces and state snapshots.
6. Report task-cluster uncertainty, severe failures, cost, latency, and missing runs. Do not promote a skill or claim capability gain from unit tests.

Exit criterion: every reported pass is traceable from frozen task → retrieved memory → agent decision → authorized mock tool → observed state transition → independently recomputed verdict.


## 9. Preserved integration failure and correction

- First GitHub Actions run #69 failed the full suite: 82 tests ran, with 3 failures in the new adversarial harness tests.
- Diagnosis: the test file had been updated with duplicate-write, wrong-field-write, and wrong-argument cases, but the module update had not yet included exact action matching and complete expected-state comparison. The tests correctly exposed this integration gap.
- Corrective commit: `c853ebc6c07019224540e2e2db4c83255013fb6e` adds frozen expected-action comparison and full-state read-back, while preserving the initial state for clarification/no-action checks.
- Re-run of the isolated local harness suite: 10/10 passed after correction.
- The failed GitHub Actions run remains a failure in the historical record. The corrective exact-head GitHub Actions run #71 / ID `44030972775` completed SUCCESS: 82 full-suite tests, 23 capability-retention tests, 23 repeated-evidence tests, 14 memory-to-action tests, 10 execution-harness tests, and Python compilation all passed.

## 10. Decision

Keep this scaffold as a bounded engineering step. Do not merge or deploy until PR #3 dependency, CI exact-head checks, independent review, and the above assurance gaps are resolved.
