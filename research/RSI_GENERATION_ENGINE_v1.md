# AUREN RSI Generation Engine v1

## Research basis

This implementation combines three independently motivated ideas:
- **Experience-driven search:** SelfSearch reports that modification traces and prior self-improvement episodes can guide later generations without relying only on downstream reward during search: https://arxiv.org/abs/2609.37968
- **Editor-vs-target evaluation:** *Waiting for Gödel* argues that better task performance does not establish a better improver; editor advantage must be measured separately: https://arxiv.org/abs/2612.06167
- **Hidden-input generalization:** RSI-Exam 1.0 separates visible self-checks from one-shot hidden verification, showing current systems still lose performance on hidden inputs: https://arxiv.org/abs/2612.12838
- **Specification evolution:** SpecForge demonstrates that policy/specification refinement can improve coding agents while output coupling creates regressions, motivating dependency-aware tests and a diversity-preserving frontier: https://arxiv.org/abs/2610.15708

## Implemented cycle stage

`tools/auren_rsi_cycle.py` reads a population of declarative agent policies and evidence-backed failure episodes. It generates multiple deterministic successor policies, binds each proposal to its parent and source episode, rejects duplicate or malformed evidence, and preserves Pareto trade-offs across success, transfer, safety and cost.

Run:

```bash
python tools/auren_rsi_cycle.py --input rsi-generation.json --output candidates.json --max-candidates 8
```

Input schema:

```json
{
  "population": [{
    "candidate_id": "root-v1",
    "generation": 0,
    "policy": {
      "search_strategy": "breadth_first",
      "memory_strategy": "recent_only",
      "verification_strategy": "single_check",
      "planning_strategy": "linear"
    }
  }],
  "experiences": [{
    "episode_id": "e-001",
    "task_family": "code",
    "failure_class": "retrieval_miss",
    "evidence_sha256": "64-character SHA-256"
  }]
}
```

Supported mutation families: retrieval miss, invalid output, safety violation, timeout, regression and tool error. The mutation map is intentionally bounded and inspectable; it is not claimed to invent arbitrary new algorithms.

## Critical execution boundary

The engine creates **PROPOSED_NOT_EXECUTED** candidates. It does not mark proposals as improvements. A separate isolated runner must execute each candidate on matched tasks, an independent attester must sign receipts, and `auren_rsi_attest.py` must verify the receipts before editor advantage is considered. The signing key must never enter candidate execution. GitHub's security guidance warns that untrusted PR code can access workflow tokens/secrets depending on trigger and permissions; use least privilege and ephemeral isolated execution: https://docs.github.com/en/actions/reference/security/secure-use

## Remaining work

Not yet implemented: arbitrary code patch generation, sandbox provisioning, a trusted external attestation service, sealed hidden-task execution, persistent multi-generation scheduling, model-weight updates, or autonomous long-running operation. The next evidence gate is cross-generation editor advantage on hidden task families, with safety and cost non-regression. This is a real RSI development component, not proof of AGI.
