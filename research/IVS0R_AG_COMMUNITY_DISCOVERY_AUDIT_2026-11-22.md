# IVS-0R Audit: AG Community Discovery

Date: 2026-11-22
Scope: PR #46 merged implementation, provider transport safety, workflow behavior, evidence quality, and initial research benchmark.

## Executive verdict

- KEEP: GitHub Issues, GitHub repository search, Hacker News Algolia, Stack Exchange API as bounded metadata discovery providers.
- MODIFY: workflow documentation and provider selection to remove unsafe arbitrary-host Discourse execution.
- HOLD: Discourse integration until DNS resolution is pinned to validated public IPs and redirects are disabled or each redirect target is revalidated.
- HOLD: automatic LLM synthesis, ranking, acceptance, or truth promotion. No safe free hosted inference runtime has been established in this task.
- UNSUPPORTED: claim that AG is already an autonomous research agent. Current implementation is a deterministic collector plus review queue, not an independent reasoning/runtime agent.

## Evidence and implementation observations

1. Main branch contains `tools/auren_community_discovery.py`, `.github/workflows/ag-community-discovery.yml`, tests, and usage documentation.
2. The workflow is manual-only (`workflow_dispatch`), requests only `contents: read`, caps each provider at 25 records, and uploads a temporary SQLite database plus JSON summary for 14 days.
3. Collector metadata is inserted into `source_candidates`; records default to `PENDING`. Provider attempts are recorded in `ingestion_runs`.
4. Existing tests use mocked provider responses. A successful test run does not prove live API availability, quota sufficiency, completeness, or data quality.
5. Discourse accepted arbitrary HTTPS hostnames. It rejected literal IPs and localhost strings but did not validate DNS answers against private/reserved address ranges and used default urllib redirect handling. This was insufficient SSRF protection. Python's official urllib documentation confirms redirect handling is part of its default request machinery.
6. The GitHub workflow dispatch endpoint requires Actions write permission. The available connected GitHub actions in this execution environment do not expose a workflow-dispatch operation; therefore no live Actions run or artifact was triggered or claimed.

## Security correction in this PR

- Remove Discourse from the provider registry and CLI choices.
- Remove the Discourse URL input from the Actions workflow.
- Retain parser-level negative tests but make the parser unreachable through supported runtime paths.
- Document the safety hold and re-enable only after DNS-pinned transport and redirect-target checks have dedicated tests.

## Initial external research leads (not accepted as validated facts)

- LongMemEval: evaluates information extraction, multi-session reasoning, temporal reasoning, knowledge updates, and abstention across 500 questions. https://arxiv.org/abs/2410.10813
- Evo-Memory: streaming benchmark for self-evolving memory; proposes experience reuse and memory refinement. https://arxiv.org/abs/2511.20857
- EvoMemBench (2026): evaluates memory scope and content across 15 methods; reports no single memory approach consistently dominates. https://arxiv.org/abs/2605.18421
- Are Self-Evolving Agents Continual Learners? (2026): reports a stability/plasticity trade-off and retrieval collisions in self-modifying systems. https://arxiv.org/abs/2610.25858
- AIM (2026): proposes private/shared memory partitioning with index-level access controls; reported metrics require independent reproduction before adoption. https://www.microsoft.com/en-us/research/publication/aim-a-privacy-aware-interoperable-memory-framework-for-multi-agent-multi-user-llm-systems/
- MemEvolve (ICML 2026): studies co-evolution of agent experience and memory architecture. https://proceedings.mlr.press/v306/zhang26fa.html

These are discovery leads. Full paper methods, datasets, licenses, code, and independent replications still require inspection.

## Competing hypotheses

H1: A centralized evidence ledger with scoped distributed memories gives stronger provenance and consistency than fully shared mutable agent memory.
H2: Distributed local memory with explicit provenance and conflict resolution scales better and avoids central bottlenecks.
H3: Hybrid architecture is superior: immutable shared evidence and versioned claims, with scoped mutable working memories and an adjudication gate.

Current status: H3 is the most defensible design hypothesis, not a proven conclusion. Benchmarking is required.

## Proposed IVS-0R experiment plan

1. Benchmark recall and abstention using LongMemEval-compatible tasks.
2. Benchmark continual update, conflict handling, and forgetting using Evo-Memory/EvoMemBench task streams.
3. Include adversarial memory poisoning, prompt injection, stale-source, and conflicting-source cases.
4. Compare centralized, distributed, and hybrid memory under identical model, context, and token budgets.
5. Report precision, recall, false acceptance rate, stale-memory rate, contradiction detection, task success, latency, token/API cost, and recovery after corruption.
6. Require at least three independent runs where stochastic inference is involved; report mean, dispersion, and failures.
7. Keep all imported sources PENDING until source identity, date, method, and claim-specific evidence are reviewed.

## Metrics and limitations

- Precision/recall/FPR: not measured; no labeled candidate set exists.
- Reproducibility: mocked unit tests only; live provider crawl not executed here.
- Recovery: failure audit rows are implemented, but end-to-end restoration from a real workflow artifact has not been tested.
- Coverage: limited to four provider APIs; ranking and quotas can bias discovery.
- Runtime: no standalone AG reasoning agent or live database synchronization is present.
- Cost: no paid API is required by the collector, but GitHub Actions quota/retention policies apply.

## Final decisions

- KEEP: bounded public metadata discovery and PENDING queue.
- MODIFY: Discourse disabled pending transport hardening.
- HOLD: LLM synthesis and autonomous knowledge promotion.
- UNSUPPORTED: any statement that the current collector alone constitutes full AG autonomy.

## Unresolved items

- Run a real GitHub Actions dispatch from an account with Actions write permission and inspect its artifact.
- Run live API tests against the four supported providers; record per-provider success/failure, rate-limit headers, and result counts.
- Inspect original sources and independently reproduce the most relevant benchmark findings.
- Add DNS-pinned transport and redirect validation before reconsidering Discourse.
