# Memory-to-Outcome Trace Integration v0.1

**Status:** DESIGN CANDIDATE / DRAFT
**Decision:** MODIFY CANDIDATE; HOLD FOR IMPLEMENTATION AND INDEPENDENT VALIDATION
**Parent baseline:** AUREN-9 isolated execution harness PR #4, head `a7252dc6c882d7b488cb2e990f24f0cef1ec807e`
**Scope:** instrumentation contract, evaluation protocol, and staged implementation requirements. This document does not claim that a live retriever, model, provider, or independent evaluator is implemented.

## 1. Objective

Close the evidence gap between:
1. what the retriever returned;
2. what context was actually injected into the model;
3. what the model proposed;
4. what the execution gate authorized;
5. what tool action actually ran;
6. what independently observable state resulted; and
7. whether the outcome should change confidence in a reusable memory or procedure.

Retrieval relevance, model recall, tool-call correctness, external effect, and task success are separate measurements. None is a substitute for another.

## 2. Existing capability reuse

PR #4 already provides an adapter-based isolated execution harness, mock tools, tool allowlists, argument contracts, postcondition checks, hash-chained traces, durable operation checkpoints, and crash/concurrency/idempotency controls.

Do not duplicate those components. Extend their event contract and evaluation inputs only after reviewing the exact parent branch implementation. PR #4 remains stacked on PR #3; this candidate must remain stacked on PR #4 and must not be retargeted to main or merged independently.

Known PR #4 limitations remain open:
- no real retriever or independently observed retrieval output;
- no proof that model self-reported memory IDs equal injected context;
- caller-supplied confirmation IDs and context digests are not authenticated observations;
- local ledger and trace have no independent custodian or anti-rollback guarantee;
- mock provider state is not real provider read-back;
- no external-provider idempotency or terminality proof.

## 3. Event contract

Use append-only logical events with stable IDs and explicit provenance. Proposed event types:

- `RETRIEVAL_COMPLETED`
- `CONTEXT_ASSEMBLED`
- `MODEL_DECISION_RECORDED`
- `AUTHORIZATION_DECIDED`
- `TOOL_EXECUTION_STARTED`
- `TOOL_EXECUTION_FINISHED`
- `STATE_READBACK_COMPLETED`
- `OUTCOME_ADJUDICATED`
- `MEMORY_REVIEW_PROPOSED`

Minimum common fields:
- `event_id`, `trace_id`, `operation_id`, `parent_event_id`
- `event_type`, `schema_version`, `occurred_at`
- `actor_class` (MODEL / RETRIEVER / EXECUTION_GATE / TOOL / EVALUATOR / HUMAN)
- `source_component`, `component_version`, `environment_fingerprint`
- `input_digest`, `output_digest`, `status`
- `evidence_refs[]` and `limitations[]`

Memory-specific fields:
- retrieved memory IDs and immutable versions;
- rank, retrieval score, retrieval method, candidate-set digest;
- injected memory IDs and versions captured by the harness at the actual context boundary;
- omitted, truncated, filtered, and superseded memory IDs with reason codes;
- context-manifest digest and token budget metadata.

Do not store raw private conversation text, secrets, credentials, or full memory payloads in telemetry by default. Keep payloads in their authorized source store and reference them by stable ID/version/digest. A digest proves byte-level consistency only, not truth, authorship, or independent custody.

The model must not be the authority for reporting what context it received. The harness records the context at the injection boundary. If that boundary cannot be instrumented, mark the field `UNOBSERVED`; never substitute model self-report.

## 4. Memory outcome attribution

Record the chain:

`memory_version -> retrieval -> injected_context -> decision -> authorized_action -> observed_effect -> task_outcome`

Attribution is a diagnostic association, not a causal claim. Multiple memories, current instructions, tool outputs, and environmental factors can jointly affect an outcome.

For each outcome record:
- task contract and predeclared success criteria;
- memory versions actually injected;
- current-user-instruction digest and precedence decision;
- chosen action, rejected alternatives, and reason codes;
- authorization result and policy version;
- independent postcondition evidence reference;
- outcome: SUCCESS / PARTIAL / FAILURE / ABSTAINED / UNKNOWN;
- human correction or override, if any;
- confounders and attribution confidence.

Keep separate metrics:
- retrieval precision@k / recall@k / nDCG where gold relevance labels exist;
- injected-context fidelity (actual injection manifest vs retrieval selection);
- memory-use rate (whether the decision demonstrably depended on an injected memory, when assessable);
- tool-selection accuracy;
- argument-grounding exact match;
- authorization violation rate;
- postcondition verification rate;
- task success and human-correction rate;
- latency, token cost, and recovery rate.

Do not optimize a single aggregate score that allows retrieval gains to hide execution or safety regressions.

## 5. Verified Experience Store and lifecycle

Separate experience classes:
- `VERIFIED_SUCCESS`
- `VERIFIED_FAILURE`
- `VERIFIED_RECOVERY`
- `UNVERIFIED`
- `RETRACTED`
- `SUPERSEDED`

Every reusable procedure must carry:
- provenance and evidence references;
- scope and preconditions;
- environment/tool/model versions;
- first/last observed timestamps;
- reproduction count and independent replication count (separate fields);
- known failure modes and counterexamples;
- review state and next review condition.

A successful run in one environment must not automatically become a universal procedure. A failed run must not be deleted merely because a later retry succeeded. Link retry, correction, and supersession events while preserving the original failure.

Memory lifecycle fields:
- `valid_from`, `valid_until`, `supersedes`, `corrects`, `retracts`, `scope`, `review_status`.
- Retraction and deletion tests must verify that stale content is not reintroduced through alternate indexes, summaries, caches, or replay fixtures.
- A newer timestamp alone does not settle conflicts. Resolve by source authority, scope, validity interval, correction/retraction status, and explicit user intent. Unresolved conflicts become HOLD.

## 6. Failure trace to regression evaluation

Pipeline:
1. Capture a privacy-minimized trace.
2. Classify failure without changing the source trace.
3. Extract a minimal deterministic reproduction.
4. Add a negative control and at least one plausible alternative-path control.
5. Human-review the fixture and expected result.
6. Add it to a versioned regression set.
7. Run against the baseline and candidate.
8. Report regressions, improvements, abstentions, and unknowns separately.

No trace may auto-edit production code, auto-promote a claim, or auto-change a canonical memory. Fixture generation is a proposal; human review is the gate.

## 7. Intent-action divergence and execution states

Compare proposed intent with the action accepted by the execution gate and the action actually dispatched:
- tool identity;
- target resource identity;
- normalized argument digest;
- authorization/consent reference;
- budget reservation;
- operation ID and idempotency key;
- resulting state evidence.

Any mismatch is a policy event and blocks execution unless explicitly allowed by a versioned policy.

External side effects must use three terminal classifications:
- `EFFECT_CONFIRMED`: independent read-back or provider receipt satisfies the declared postcondition;
- `NO_EFFECT_CONFIRMED`: independent read-back establishes that the effect did not occur;
- `EFFECT_UNKNOWN`: evidence is insufficient or contradictory.

For `EFFECT_UNKNOWN`, do not blindly retry. Reconcile using an independently queried provider/resource state and preserve the uncertain operation. A local mock ledger or same-trust-domain hash chain is not independent provider evidence.

## 8. OpenTelemetry compatibility

Map logical operations to OpenTelemetry-compatible spans where practical:
- memory search / retrieval;
- context assembly;
- model inference;
- policy evaluation;
- tool execution;
- state reconciliation;
- outcome evaluation.

Use trace/span IDs, schema versioning, and semantic attributes; pin the adopted GenAI semantic-convention version because those conventions are evolving. Keep raw personal content out of span attributes. OTel transport and dashboards are optional adapters, not the source of truth or a safety boundary.

## 9. Evaluation design

Required controls:
- retrieval-off baseline;
- memory-on candidate;
- irrelevant-memory distractors;
- stale/superseded memory;
- contradictory memory with differing authority and validity;
- explicit-current-instruction precedence;
- context truncation and partial injection;
- tool schema drift, timeout, authorization denial, and rate limit;
- model self-report deliberately inconsistent with actual injected context;
- crash after external effect but before local checkpoint;
- provider idempotency positive and negative controls;
- independent read-back unavailable or contradictory;
- memory deletion/retraction followed by cross-session retrieval probes.

Use a held-out task set not used to write prompts, fixtures, or rules. Report sample sizes, confidence intervals, per-category errors, abstention, and all failed runs. Keep evaluator blinding where feasible. Synthetic tests are development smoke tests, not evidence of real-world capability improvement.

## 10. Acceptance criteria

Implementation is not accepted until:
1. Actual retriever output is captured before filtering and ranking transformations are lost.
2. Actual injected context is recorded by the harness, not inferred from model output.
3. Every action trace links to exact memory versions and current instruction precedence.
4. Tool proposal, authorization, dispatch, and observed effect are distinct events.
5. External state verification is independent of the local operation ledger.
6. Unknown effects block blind retry and enter reconciliation.
7. Failure fixtures preserve original traces and include negative controls.
8. Retraction/deletion tests cover summaries, indexes, caches, and replay.
9. OTel export does not leak raw sensitive payloads.
10. Baseline/holdout evaluation is reproducible and reports task-level and safety metrics separately.
11. Existing PR #4 tests continue to pass unchanged unless a reviewed regression requires a documented correction.
12. No automatic promotion, merge, deployment, or external write occurs.

## 11. Staged implementation plan

- **Stage A — instrumentation contract:** define event schema and adapters around the existing harness; no real model required.
- **Stage B — deterministic retriever fixture:** capture candidate set, ranking, filtering, and injection manifest with synthetic data.
- **Stage C — outcome attribution evaluator:** connect memory versions to action traces and independently checked mock postconditions; report association only.
- **Stage D — lifecycle and negative-memory tests:** stale, correction, retraction, deletion, and cross-session replay controls.
- **Stage E — provider reconciliation contract:** test confirmed/no-effect/unknown outcomes with mock provider read-back; live provider remains out of scope.
- **Stage F — held-out model evaluation:** only after a user-approved model adapter and privacy review; no paid API by default.

## 12. Evidence register and limits

Research inputs to review/pin before implementation:
- OpenTelemetry GenAI semantic conventions: https://github.com/open-telemetry/semantic-conventions-genai (development status; pin version).
- Arize Phoenix tracing/evaluation: https://github.com/Arize-ai/phoenix (implementation reference, not mandatory dependency).
- LangChain AI observability overview: https://www.langchain.com/resources/ai-observability (vendor material; do not treat survey figures as universal).
- Mem2ActBench paper and artifact: https://aclanthology.org/2026.acl-long.370/ and https://github.com/Cantaloupe-M/Mem2ActBench (offline tool-call evaluation; not interactive execution).
- MemConflict: https://arxiv.org/abs/2605.20926 and https://github.com/TaoZhen1110/MemConflict (memory conflict evaluation).
- AgentMemoryBench: https://openreview.net/forum?id=MSXbrNExax and https://github.com/solomoon313/AgentMemoryBench (benchmark scope and evaluator assumptions require review).
- LongMemEval: https://github.com/xiaowu0162/LongMemEval (long-term conversational memory benchmark).
- ToolMisuseBench: https://aclanthology.org/2026.realm-1.28/ and https://github.com/akgitrepos/toolmisusebench (tool misuse/fault scenarios).
- NIST SP 800-53 AU-3: https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final (audit record content and privacy constraints).

Community reports from Reddit/Hacker News are anecdotal and are treated as problem-discovery signals, not validation. Project-authored benchmark results are not independent replications. Preprints are not treated as peer-reviewed evidence without confirmation.

## 13. IVS-0R decision

- **KEEP:** immutable provenance, failure preservation, explicit epistemic states, deterministic controls, human review gates.
- **MODIFY:** extend the existing harness trace instead of creating another execution framework; separate retrieval, injection, decision, authorization, effect, and outcome.
- **HOLD:** real-model claims, real-provider exactly-once claims, causal memory credit, autonomous memory promotion, production rollout.
- **UNSUPPORTED:** any claim that retrieval accuracy alone demonstrates task success, that a hash chain in one trust domain is tamper-proof, or that mock-provider success proves real-provider behavior.

## 14. Change boundary

This document is a design candidate only. No source code, database, user data, credentials, external service, Google Drive content, or main branch is changed by the design itself. The candidate must be reviewed against the exact PR #4 source before implementation. Preserve PR #2/#3/#4/#16 and all historical failures.
