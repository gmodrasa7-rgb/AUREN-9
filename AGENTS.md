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

For material research or implementation decisions, record at least one competing hypothesis and a falsification test. Preserve the test result, including negative results.

## Purpose-drift gate (mandatory)

Before every major task, material scope change, and task close, create or update the task's six-question record and run `python tools/purpose_drift_gate.py <record.json>`. Keep the record with the canonical task evidence; do not create a separate report when an existing task record can hold it.
For tasks managed by `tools/auren_tasks.py`, the `PROPOSED` → `INVESTIGATED` transition additionally requires the six-question record embedded as `purpose_gate` in the investigation receipt. The transition is rejected unless the gate permits progress; its full verdict is stored in the append-only receipt/event ledger. Re-evaluate the gate at each material scope change and task close; the initial transition check does not authorize later scope changes.
Before each gated transition, compute the task/transition/evidence binding with `python tools/auren_tasks.py purpose-binding --task <task_id> --to-state <target_state> --evidence-json '<stage evidence JSON>'`. Put the returned `scope_digest` into the six-question record. The digest binds the record to the task objective, repository/base, acceptance criteria, target state, and exact stage evidence; stale or cross-scope records are rejected.

The six questions are:
1. What concrete top-level objective does this task advance, through what causal path, and what user-relevant outcome should change?
2. Have relevant canonical artifacts, prior decisions, failures, and unfinished work been recovered and reconciled before creating anything new?
3. Are research, design, execution, external read-back, and independent verification recorded as distinct states?
4. What baseline, metric, denominator, and post-change observation demonstrate improvement? If measurement is not possible, record the observable proxy and keep improvement unverified.
5. Which failures, missing observations, contradictory evidence, and untested conditions remain open?
6. Was a lower-cost, lower-maintenance, or more direct method considered, and is a clearly superior simpler method available?

Each answer must be PASS with evidence references, OPEN with a named evidence gap, or FAIL with a corrective action. The executable gate enforces record completeness and decision consequences; it does not authenticate or assess the relevance of cited evidence.

- FAIL on questions 1–3 blocks scope expansion.
- OPEN on questions 1–3 pauses scope expansion until the required evidence is recovered.
- OPEN on question 4 prohibits claims of demonstrated improvement.
- OPEN on question 5 must remain visible in the final report; it is not proof that the unknown is harmless.
- FAIL on question 5 blocks the task when an unknown or failure was improperly declared resolved.
- FAIL on question 6 redirects work to the simpler or more effective alternative.
- Never treat document, commit, PR, or test counts as user-relevant improvement.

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
- For material evidence receipts, compute and retain a SHA-256 digest; verify the digest on read-back rather than trusting a successful write response.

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

## IVS-0R response and research continuity

For substantive user requests, also follow [IVS-0R Response and Research Continuity v1.1](research/IVS-0R_RESPONSE_AND_RESEARCH_CONTINUITY_v1_1.md). Recover the actual objective and available prior context before answering; preserve the user's terminology; distinguish observed/source-reported/calculated/inferred/hypothesis/unknown; use competing hypotheses and discriminating falsification tests when uncertainty matters; answer the actual question before adjacent explanation; and do not substitute generic templates, meta-documentation, or a roadmap for executable work. Deeper analysis is warranted when it can change a decision, expose a failure, or improve an outcome—not merely to increase response length. Keep harness and governance work subordinate to the underlying research objective.
