# AUREN-9 Agent Operating Contract

This file is the repository-level execution contract. Apply it to every task and every agent working in this repository.

## Mandatory execution loop

1. Recover the canonical prior state, related conversations/records available to the operator, open issues/PRs, prior failures, and incomplete work.
2. Inspect the live repository and target system before proposing changes. Treat the live target as authoritative over remembered summaries.
3. Search primary literature, official documentation, source repositories, and relevant engineering practice. Record exact URLs, versions, dates, and search failures for material technical decisions.
4. State the acceptance criteria internally as observable outcomes. Separate observed facts, source claims, calculations, inferences, hypotheses, and unknowns.
5. Implement the smallest end-to-end change that meets the request. Prefer a working test or a real read/write operation over another planning document.
6. Run focused tests and regression tests. Preserve failed attempts and their causes.
7. Independently read back the changed object from the target system and verify its identifier, revision, and content. A successful write response alone is not completion.
8. Report only changed files/objects, exact revision identifiers, tests and outcomes, external read-back evidence, and unresolved blockers.

## Communication constraints

- Do not repeat the user's request as an introduction.
- Do not add generic disclaimers, self-defensive caveats, or obvious distinctions that do not change the next action.
- Do not substitute a roadmap, explanation, or benchmark harness for the requested operational outcome.
- Do not claim a feature is absent/present without inspecting the current source and tests.
- Do not report a task complete because a document was written, a PR was opened, or a workflow was merely queued.
- If a real blocker exists, state the exact blocker and continue with all independent work that remains possible.
- Ask a question only when an essential decision or permission is unavailable; do not ask for information already present in the repository or available context.

## Evidence and memory

- Preserve negative results, regressions, superseded facts, and unresolved questions with provenance.
- Store facts with source, timestamp, scope, status, and validity. Newer values supersede older values without erasing history.
- Keep user conversation exports private. Never commit raw conversations, private qrels, API keys, tokens, or personal data.
- Import private conversation data only into a local/private database with explicit allowlisting and a preview before write.
- Do not invent ground truth. Memory-retrieval benchmarks require manually curated relevance labels or a published benchmark with its license and version recorded.
- Distinguish retrieval metrics from answer accuracy and full agent task success.

## Completion criteria

A material implementation is complete only when:
- the intended source change exists at the canonical target;
- focused and regression tests pass;
- the resulting state has been read back independently;
- evidence is retained in the task record;
- remaining limitations are expressed as concrete untested cases, not generic disclaimers.

## Required outcome metrics

Track, where applicable:
- retrieval: Hit@k, Precision@k, Recall@k, MRR, nDCG@k;
- answer quality: correctness, evidence faithfulness, abstention accuracy;
- execution: acceptance-criteria recall, externally verified action precision, unsupported-success rate;
- reliability: regression rate, recovery rate, idempotency violations, persistence digest match rate;
- efficiency: latency percentiles, throughput, resource use.

Every metric must include numerator/denominator or sample count, benchmark/data version, and evaluation environment. Mark unavailable metrics UNKNOWN rather than estimating them.


## Native systems architecture policy

- Keep Python for high-level research, orchestration, model/provider integration, and fast experimentation.
- Prefer Rust for new deterministic native control-plane components that require explicit memory/thread control, Windows API integration, reliable task-state transitions, permission enforcement, or low-latency local services.
- Do not rewrite existing Python modules merely because Rust is lower-level. Profile first; migrate one bounded responsibility at a time behind a versioned IPC or reviewed C ABI.
- Preserve one authoritative writer per SQLite database and reuse existing schemas/ledgers unless measured evidence justifies a reviewed migration.
- Prefer documented Windows user-mode APIs and UI Automation. Do not introduce kernel drivers, administrator privileges, unrestricted shell execution, or model-controlled raw pointers for ordinary desktop automation.
- Keep unsafe Rust and FFI boundaries small, documented, and tested. Use process isolation for the first cross-language boundary where practical.
- Treat Zig as a benchmark challenger, LLVM as compiler infrastructure, WASM/WASI as an optional plugin sandbox, eBPF as Linux-specific instrumentation, and CUDA/assembly as specialized tools only after profiling.
- Any language/runtime migration requires baseline measurements, equivalence tests, rollback, independent read-back, and explicit status for NOT_RUN/UNKNOWN. Native code is not presumed faster or safer without workload-specific evidence.
- Canonical rationale and staged migration: `research/NATIVE_SYSTEMS_CORE_ARCHITECTURE_v0.1_KO.md`.
