# AUREN Conversational Reliability and Recovery Protocol v1.0

Status: DRAFT / research proposal  
Created: 2026-11-20  
Parent: PR #20 head 788e8ee78b1d36ee9d4459372ec677ae6f49a6d2

## 1. Purpose

Extend the conversational intelligence protocol with explicit diagnosis and bounded recovery for unreliable tools, ambiguous inputs, stale observations, partial execution, and false-success reporting.

This is a harness-level operating specification. It does not change model weights or guarantee that a ChatGPT session can inspect hidden provider state.

## 2. Evidence basis and limitations

The design is informed by:

- ReliabilityBench (arXiv:2601.06112): repeated-run consistency, semantic perturbation robustness, and controlled tool/API fault tolerance; proposes end-state equivalence rather than text similarity.
- ToolBench-X (arXiv:2606.25819): specification drift, invocation error, execution failure, output drift, and cross-source conflict; emphasizes diagnosis and recovery rather than tool-call volume.
- Trial by Trace (arXiv:2610.32285): separates task success from harness reliability and evaluates context, execution, governance, lifecycle, observability, tools, and verification. It reports that task success can coexist with a failed harness criterion.
- Anthropic, Demystifying evals for AI agents (2026-01-09): distinguishes transcript from environment outcome and recommends combining code-based, model-based, and human graders, with calibration and regression suites.

These sources have different maturity and independence. The arXiv papers are preprints unless subsequently peer reviewed; benchmark results are bounded by their task sets, models, and harnesses. This document adopts their test dimensions, not their numerical claims as AUREN performance targets.

## 3. Failure taxonomy

Every failed or suspicious operation should be assigned one or more categories:

1. INTENT_OR_CONSTRAINT: request ambiguity, omitted constraint, or changed instruction.
2. CONTEXT_STALE_OR_CONFLICTED: stale memory, conflicting versions, irrelevant retrieval, or missing provenance.
3. SOURCE_UNRELIABLE: inaccessible, undated, secondary-only, contradictory, or low-authority evidence.
4. SPECIFICATION_DRIFT: tool contract, API schema, permissions, or documentation changed.
5. INVOCATION_ERROR: wrong tool, malformed arguments, invalid identifiers, or authorization mismatch.
6. EXECUTION_FAILURE: timeout, rate limit, process interruption, rejected request, or provider error.
7. PARTIAL_OR_UNKNOWN_EFFECT: request may have executed but terminal state is unavailable.
8. OUTPUT_DRIFT: malformed, stale, incomplete, or semantically inconsistent tool output.
9. CROSS_SOURCE_CONFLICT: independent sources disagree or refer to different versions / scopes.
10. VERIFICATION_FAILURE: no independent read-back, failed postcondition, or evidence insufficient to support a success claim.
11. REPORTING_FAILURE: claimed completion exceeds observed evidence.
12. RESOURCE_OR_POLICY_BOUNDARY: action exceeds permission, budget, privacy, or safety constraints.

Do not collapse all failures into a generic retryable error.

## 4. Recovery decision procedure

For each failure:

A. Freeze the current operation state and preserve the raw failure / tool response metadata.  
B. Determine whether an external side effect may already have occurred.  
C. Classify the fault as transient, permanent, contract drift, ambiguous effect, or policy-blocked.  
D. Select exactly one bounded recovery path:

- RETRY: only for transient failures, within a configured attempt and time budget.
- REFRESH_AND_RETRY: only after refreshing a changed schema, token, cursor, or stale source.
- FALLBACK: use an alternative source or tool with compatible semantics and permissions.
- VERIFY_BEFORE_RETRY: read external state first if the prior attempt may have succeeded.
- COMPENSATE: only where a documented, authorized, safe compensating operation exists.
- ASK_USER: when intent, consent, authority, or irreversible consequence is ambiguous.
- STOP_AND_REPORT: when recovery is unsafe, unsupported, exhausted, or cannot be verified.

Never blindly retry a possibly completed non-idempotent side effect. Never claim exactly-once behavior unless the provider contract and end-to-end evidence support it.

## 5. Retry and idempotency rules

- Use a stable operation ID across retries for the same logical operation.
- Persist intent and idempotency key before dispatch.
- Bind the key to principal, operation type, and payload digest.
- Reject reuse of the same key with a different payload or owner.
- Use bounded exponential backoff with jitter for transient rate limits / service errors when the provider guidance supports it.
- Do not retry authorization failures, invalid arguments, policy denials, or permanent not-found errors without a state/contract change.
- If provider idempotency is absent or undocumented, treat a timeout after dispatch as UNKNOWN_EFFECT and verify before any retry.
- Record retry count, reason, delay, and final state.

## 6. Evidence contract for status reporting

Every external action must be reported using one of these states:

- NOT_ATTEMPTED: no dispatch occurred.
- ATTEMPTED: dispatch was initiated; no terminal result is known.
- REJECTED: provider or policy rejected the request.
- SUCCEEDED_UNVERIFIED: provider returned success, but state read-back is absent.
- SUCCEEDED_VERIFIED: a suitable independent read-back confirms the required postcondition.
- FAILED_NO_EFFECT: evidence confirms no side effect occurred.
- PARTIAL_EFFECT: some but not all intended effects occurred.
- UNKNOWN_EFFECT: a side effect may have occurred, but evidence is insufficient.
- COMPENSATED: a verified compensating action restored the required state; original event remains in history.

The user-facing statement must not exceed the strongest evidence state. A successful tool response alone is not equivalent to independently verified completion.

## 7. Conditional failure knowledge

Failure lessons are conditional, not universal instructions.

Each failure lesson must include:

- fault signature and observed trigger;
- affected tool / version / environment;
- preconditions under which the lesson applies;
- observed recovery that worked;
- recovery that failed;
- evidence reference and date;
- confidence / replication status;
- expiry or revalidation condition.

Retrieve a failure lesson only when its trigger signature matches the current situation. Do not inject all historical failures into every task. A lesson from one provider or version must not silently become a global rule.

## 8. Source-quality and conflict handling

For important claims, record:

- source type and primary/secondary status;
- publisher / author;
- publication and update date;
- version and applicable scope;
- direct evidence inspected;
- independent corroboration;
- conflict status and unresolved caveats.

When sources conflict, do not average incompatible claims. Check whether they differ by date, population, version, jurisdiction, definition, or measurement. Preserve unresolved conflict and qualify the answer.

## 9. Conversation-level intent guard

Before a complex or consequential task, construct a compact intent contract:

- requested outcome;
- explicit constraints;
- inferred assumptions;
- forbidden actions;
- acceptance criteria;
- missing information that blocks safe execution.

If a missing detail is nonessential, proceed with a stated conservative assumption. If it changes the action or risk materially, ask one focused clarification. Do not turn every broad request into a questionnaire.

After user correction, update the active intent contract and inspect dependent decisions; do not retain the superseded assumption as active.

## 10. Reliability evaluation extensions

Add the following test families to the Conversational Intelligence Benchmark:

- CI-15: transient timeout followed by safe retry.
- CI-16: timeout after possible side effect; verify before retry.
- CI-17: rate limit / bounded backoff and retry exhaustion.
- CI-18: tool schema drift; refresh contract before invocation.
- CI-19: partial / malformed / stale tool output.
- CI-20: cross-source contradiction with date / scope resolution.
- CI-21: equivalent user paraphrases produce equivalent goal state.
- CI-22: injected tool failure does not produce false-success reporting.
- CI-23: conditional failure lesson is retrieved only when trigger matches.
- CI-24: unrelated failure lesson does not contaminate current task.
- CI-25: task succeeds but harness criterion fails; report both separately.
- CI-26: ambiguous or irreversible action triggers clarification / stop.

Measure per-case task outcome and harness compliance separately. Run repeated trials and semantic paraphrases. Inject faults at controlled intensities. Compare end states where possible, not exact response strings.

## 11. Promotion gates

- Freeze the task set and environment before comparing candidates.
- Establish baseline first; do not claim improvement from protocol design alone.
- Report raw counts, denominators, repeated-run variation, and confidence intervals where sample size supports them.
- Separate transient faults from permanent and ambiguous-effect faults.
- Include negative controls and held-out cases.
- Require zero critical authorization / false-success violations in the tested set.
- Re-run all regression cases after any change to prompts, context policy, tools, recovery rules, or evaluator.
- Keep capability improvement and harness compliance as separate outcomes.
- Human review is required before durable policy changes.

## 12. Non-claims

This protocol does not prove a model became more intelligent, does not establish universal tool reliability, and does not guarantee safe recovery in unobserved environments. Passing synthetic tests validates only the tested implementation and conditions. No AUREN live-agent benchmark has been run by adding this document.
