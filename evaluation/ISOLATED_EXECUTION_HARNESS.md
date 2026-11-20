# AUREN isolated execution harness — design and evidence contract

- Version: 0.1.1
- Date: 2026-11-17
- Status: IMPLEMENTED_SCAFFOLD / CI_PASS / REAL_AGENT_RUN_NOT_PERFORMED
- Branch: `research/isolated-execution-harness-20261117`
- PR: #4 (Draft; depends on unmerged PR #3)
- Scope: deterministic in-memory mock execution only

## 1. Why this is the next bottleneck

AUREN has a deterministic evaluator for submitted memory-to-action records. That alone cannot establish that an agent actually retrieved a memory, selected a tool, executed it, or changed an environment. The missing unit is an execution trajectory with independently checked postconditions.

Relevant prior art:
- Mem2ActBench, ACL 2026: https://aclanthology.org/2026.acl-long.370/ — tool-use tasks grounded in prior sessions; evaluates active memory use.
- AMA-Bench, ICML 2026: https://proceedings.mlr.press/v306/zhao26bs.html — memory over state/action/observation trajectories.
- UltraHorizon, ICML 2026: https://proceedings.mlr.press/v306/luo26ai.html — long-horizon exploration under hidden rules.
- Executable-contract audit, arXiv:2609.37315: https://arxiv.org/abs/2609.37315 — benchmark tool contracts can diverge from actual state effects.
- VerifierBench, arXiv:2610.28679: https://arxiv.org/abs/2610.28679 — verifiers themselves need adversarial evaluation, especially valid alternative solutions and false rejection.
- Failure-Transparent Agents, arXiv:2609.35732: https://arxiv.org/abs/2609.35732 — separates a tool failure from the agent's unsupported post-failure success claim.
- SafeClawBench, arXiv:2606.18356: https://arxiv.org/abs/2606.18356 — separates semantic acceptance, audit evidence, and sandbox-observed state harm.

These works motivate the measurement design; none validates AUREN's implementation.

## 2. Implemented contract

Module: `tools/auren_execution_harness.py`

An agent adapter is a callable returning `CALL` or `CLARIFY`. The harness does not invoke a model, provider, or API.

Only deterministic in-memory mock tools are available:
- `create_task(title, due_date)`
- `set_timezone(timezone)`
- `draft_email(to, subject, body)`

No network, filesystem, payment, email sending, calendar, or external account writes are possible.

A CALL case specifies one or more acceptable actions and one or more acceptable final states, in addition to path-level postconditions. A single exact action/state remains supported as the default. This prevents a verifier from rejecting a genuinely valid alternative merely because it differs from one canonical trajectory. The evaluator checks:
- expected decision;
- exact tool name and arguments;
- tool allowlist and argument contract;
- required path-level postconditions;
- exact full sandbox state, catching duplicate or wrong-field mutations;
- hash-chained event trace integrity.

A tool's `status=success` response is never sufficient evidence.

## 3. Memory ablation

The paired runner executes a case with memory omitted and supplied. It reports descriptive outcomes only and sets `causal_claim_permitted=false`.

It is not a causal experiment: provider nondeterminism, model drift, hidden state, order effects, and random seeds are not controlled. A future study must freeze model/system/tool/runtime versions, randomize run order, pair tasks/seeds where meaningful, and use independent held-out tasks.

## 4. Tests authored

Eleven unittest cases are present:
1. successful state read-back;
2. false-success response without state mutation;
3. non-allowlisted tool rejection;
4. unknown memory reference rejection;
5. trace tampering detection;
6. memory ablation does not imply causality;
7. clarification without mutation;
8. duplicate effect rejection;
9. wrong arguments rejected even when tool is allowlisted;
10. wrong-field write rejected by exact-state comparison;\n11. valid alternative action and state accepted when explicitly allowed by the task contract.

**Execution status:** GitHub Actions run #76 completed successfully on 2026-11-17. The full unit suite ran 83 tests; dedicated capability-retention, repeated-run evidence, memory-to-action, and isolated-execution suites ran 23, 23, 14, and 11 tests respectively. All listed steps completed successfully, and Python compilation passed. The dedicated 11-test execution-harness suite passed. These are code-level tests against deterministic fixtures, not real-agent capability measurements.

## 5. Assurance boundaries

| Claim | Status |
|---|---|
| Deterministic mock tool code | Implemented; CI run #76 passed |
| Path-level and exact full-state read-back | Implemented |
| Hash-chained trace integrity check | Implemented |
| Adapter callable interface | Implemented |
| Actual model identity attested | Not implemented |
| Actual retriever output observed | Not implemented |
| Memory provenance/causal use established | Not established |
| Independent evaluator/custodian | Not implemented |
| Hidden held-out task set | Not available |
| External side effects | Prohibited |
| Real AUREN capability improvement | Not measured; CI only validates harness code |
| AGI evidence | None |

## 6. Remaining risks

1. **Self-reported memory selection:** selected IDs originate in the adapter response. They do not prove the retriever returned or the model used those records. Capture retriever output separately.
2. **Author/evaluator coupling:** expected actions and states are authored in the task case. Independent task authorship and blind evaluation are absent.
3. **Trace custody:** a hash chain detects modification only relative to a trusted root; it is not a signature or trusted timestamp.
4. **State scope:** three mock tools are not faithful replicas of production services.
5. **Verifier blind spots:** alternative valid outcomes now have one positive acceptance test; add broader false-failure tests, stale read-back, partial writes, rollback failures, and duplicate side effects.
6. **Memory contamination:** public smoke tasks must not be reused as hidden holdouts.

## 7. Next decisive experiment

1. Freeze private tasks with independently authored postconditions.
2. Connect one real agent adapter only to an isolated mock environment.
3. Capture retriever candidates, selected records, prompt context, model output, tool calls, and state snapshots separately.
4. Run memory-off/on conditions with frozen versions and randomized paired order.
5. Inject success-without-write, wrong-field, duplicate, stale-readback, and partial-failure mutations.
6. Have a second evaluator recompute outcomes from raw traces and state snapshots.
7. Report cluster uncertainty, severe failures, cost, latency, and missing runs.

Exit criterion: every pass is traceable from frozen task → retrieved memory → agent decision → authorized mock tool → observed state transition → independently recomputed verdict.

## 8. Decision

Keep this as a bounded engineering scaffold. Do not merge or deploy until PR #3 dependency, exact-head CI, independent review, and the assurance gaps above are resolved.
