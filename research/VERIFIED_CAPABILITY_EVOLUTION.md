# AUREN: Verified Capability Evolution (Research Specification)

Status: DESIGN CANDIDATE. This document records a research-derived design; it does not claim AGI, autonomous self-improvement, or validated capability gains.

## 1. Core rule

A change is not an improvement merely because one score rises. Every evolution proposal must report:
- target capability and explicit scope;
- baseline version, model, tools, data, budget, and evaluation set;
- new-task performance;
- retained performance on prior tasks;
- regressions by task family;
- cost and latency delta;
- independent/held-out transfer performance;
- evidence linking the change to the observed effect.

Capability acquisition and capability preservation are separate outcomes. Never collapse them into one score that can hide a severe regression.

## 2. Evidence-gated skill lifecycle

Use explicit states:
- CANDIDATE: generated from an episode; untrusted and not reusable by default.
- OBSERVED: used in a recorded run; outcome and environment recorded.
- REPRODUCED: independently rerun under documented conditions.
- TRANSFER_TESTED: tested on held-out tasks outside the generation episode.
- VERIFIED_SCOPED: accepted only for the tested scope, preconditions, and exclusions.
- SUPERSEDED / REJECTED: retained historically with reason; never silently deleted.

A skill record must include provenance, version, preconditions, steps, expected outputs, failure modes, prohibited scope, tests, costs, and rollback instructions. Self-generated instructions cannot self-certify.

## 3. Memory boundaries

Keep separate logical stores for:
- personal/user context;
- research evidence and citations;
- episodic execution traces;
- procedural skills;
- temporal/world-state observations;
- negative knowledge and known failure modes.

Cross-store retrieval must preserve source identity, trust level, scope, timestamps, and privacy boundaries. A remembered assertion is not automatically a confirmed fact.

## 4. Adaptive retrieval

Treat retrieval strategy as a policy candidate. Record query context, selected strategy, retrieved item IDs, whether each item was actually used, and the resulting task outcome. Compare policies with matched snapshots and held-out tasks. Do not infer causal benefit from correlation or from self-reported use.

## 5. World model and causal tests

Separate:
- prediction: forecast the next observation;
- control: select actions to reach a target;
- causal intervention: estimate how outcomes change under an intervention;
- counterfactual: compare observed outcomes with plausible alternative actions.

Observational prediction alone must not be labeled causal understanding. Record assumptions, confounders, intervention validity, and out-of-distribution limits.

## 6. Independent evaluation

Separate candidate generation from evaluation. Independence is weakened when evaluators share the same model, prompt, source set, assumptions, or see the candidate's conclusion before forming an assessment. Record these dependencies. Use adversarial tests, negative controls, mutation tests, and blind held-out tasks where feasible.

## 7. Evolution gate

A candidate may be promoted only after:
1. deterministic unit/regression tests pass;
2. prior capability retention is measured;
3. held-out transfer is tested;
4. cost and latency are measured;
5. failure and adversarial cases are preserved;
6. an evaluator independent of the generator reviews evidence;
7. rollback is available.

Missing evidence yields HOLD or UNVERIFIED, not PASS.

## 8. Current implementation boundary

This specification does not implement model-weight training, autonomous tool creation, background execution, multi-agent independence, causal discovery, or automatic promotion. Those remain research candidates. No AGI claim is implied.

## 9. Research references to validate before implementation

- SkillsBench (2026): expert-authored skills improved task performance in its benchmark; self-generated skills did not reliably help.
- PAST-Bench (2026): evaluates foundations of recursive self-improvement through memory-use and transfer behavior.
- AgentMemoryBench (2026): distinguishes memory capabilities including online learning, transfer, and repair.
- SWE-ABS (ICML 2026): demonstrates that passing existing tests can overstate semantic correctness.
- V-JEPA 2 (2025): useful world-model precedent, but predictive performance is not by itself causal identification.

References are research leads, not universal guarantees. Recheck the primary papers and benchmark conditions before treating any reported result as an AUREN acceptance threshold.
