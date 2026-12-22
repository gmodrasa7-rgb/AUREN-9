# Evidence-Gated Recursive Experience Learning v1

**Status:** implementation candidate on a feature branch; not merged and not yet CI-verified.

## Purpose

This is a persistent harness-level learning loop. It does not modify foundation-model weights and does not claim AGI. It turns verified execution experience into candidate procedural lessons, then tests whether those lessons improve later task outcomes.

## Research basis

- AMA-Bench (ICML 2026): long-horizon agent memory must preserve causal and objective information, not only similarity-retrieved text. https://proceedings.mlr.press/v306/zhao26bs.html
- MemoryArena (ICML 2026): memory and action must be evaluated together across interdependent sessions. https://proceedings.mlr.press/v306/he26am.html
- DejaVuBench (Dec 2026): retained experience does not guarantee improved success; effects vary and can be unstable. https://arxiv.org/abs/2612.10884
- Execute-Distill-Verify (2026): separate execution, lesson distillation, and independent verification to reduce self-confirmation. https://arxiv.org/abs/2606.24428
- PAST-Bench (2026): compare fresh-session behavior with and without retained experience and trace whether the intended memory pathway caused the gain. https://arxiv.org/abs/2608.04003

## Implemented behavior

1. Records episodes with task family, executor, distinct verifier, outcome, bounded score, and evidence reference.
2. Requires at least two distinct same-family source episodes before a lesson can be proposed.
3. Evaluates candidate lessons on paired held-out cases, using the same case IDs for baseline and candidate.
4. Rejects duplicate case IDs, invalid scores, missing fields, and executor/verifier identity collisions.
5. Promotes only when the mean candidate gain meets the configured threshold and no individual regression exceeds the configured bound.
6. Appends hash-linked audit events and provides a ledger integrity check.

## Quick start

```bash
python tools/experience_learning.py --db private/auren-experience.sqlite init

python tools/experience_learning.py --db private/auren-experience.sqlite record \
  --episode-id run-001 --task-family research \
  --executor-id agent-a --verifier-id reviewer-b \
  --outcome failure --score 0.2 --evidence-ref issue://123

python tools/experience_learning.py --db private/auren-experience.sqlite record \
  --episode-id run-002 --task-family research \
  --executor-id agent-a --verifier-id reviewer-c \
  --outcome success --score 0.8 --evidence-ref pr://456

python tools/experience_learning.py --db private/auren-experience.sqlite propose \
  --candidate-id lesson-001 --task-family research \
  --lesson "Candidate procedure, narrowly scoped and falsifiable." \
  --source-episode-ids run-001 run-002
```

The evaluation input is private JSONL. Each line contains:
```json
{"case_id":"heldout-001","baseline_score":0.4,"candidate_score":0.6,"executor_id":"agent-a","verifier_id":"reviewer-b"}
```

Then run:
```bash
python tools/experience_learning.py --db private/auren-experience.sqlite evaluate \
  --candidate-id lesson-001 --results private/heldout-results.jsonl
python tools/experience_learning.py --db private/auren-experience.sqlite verify-ledger
python -m unittest tests.test_experience_learning -v
```

Default promotion gate: at least 5 paired cases, mean gain >= 0.02, and maximum per-case regression <= 0.20. These are conservative initial engineering defaults, not validated universal thresholds. Calibrate them against task-specific baselines and report confidence intervals before production use.

## Explicit boundaries

- This tool does not schedule itself, call an LLM, execute arbitrary actions, or modify model weights.
- The verifier ID is a declared identity field; this implementation cannot cryptographically prove reviewer independence.
- Scores are only as trustworthy as the evaluator and evidence references supplied by the caller.
- Hash chaining detects accidental or local tampering only if the chain head is anchored externally; it is not a trusted timestamp or immutable remote witness.
- The current version does not implement rollback of an installed agent policy. Promotion records a candidate state only.
- Do not put raw conversations, credentials, personal records, or private benchmark labels in public Git.

## Next integration gates

1. Run tests and static analysis in CI.
2. Add a real evaluator adapter for one bounded AUREN task family.
3. Compare baseline, candidate, and no-memory control on locked held-out tasks across multiple seeds.
4. Measure task success, regressions, retention, transfer, cost, and recovery.
5. Add rollback and policy version pinning before automatic activation.
6. Add scheduled execution only after the evaluator and rollback path are proven.

## Acceptance rule

A lesson is not "learned" because it was written to memory. It is learned only when a later, held-out task shows a reproducible improvement, with no unacceptable regressions and an auditable evidence path.
