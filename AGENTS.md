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

## Required knowledge-to-action order

For research and consequential technical decisions, the mandatory sequence is:

**INVESTIGATE → VERIFY → REFINE → ACCUMULATE → COMPUTE**

This sequence is a gate, not a slogan. Do not begin substantive synthesis, design selection, or implementation reasoning from internal recall alone when external evidence can materially affect correctness.

1. **Investigate:** define the question and scope; search primary sources, official documentation, source code, issues/PRs, and relevant practitioner evidence through more than one query or route where feasible. Record search scope, date, queries, access failures, and missing evidence.
2. **Verify:** inspect originals and versions; distinguish independent sources from copied citations; seek counterevidence and competing explanations; check methods, limitations, code/tests, and reproducibility. Never treat search-result volume as independent corroboration.
3. **Refine:** preserve originals; separate observations, source claims, calculations, inferences, hypotheses, and unknowns; deduplicate without erasing conflicting evidence; retain scope and temporal boundaries.
4. **Accumulate:** use existing canonical AUREN sources/claims/evidence/memory and execution ledgers. Preserve provenance, locator, version/hash, status, supersession, failures, and checkpoints. Independently read back persistent writes. Do not create parallel databases, task queues, evidence ledgers, or verifiers.
5. **Compute:** only then synthesize, calculate, design, code, or execute using the retrieved and verified evidence plus appropriate external tools. Record inputs, versions, environment, outputs, and tests.
6. **Re-verify and loop:** test the result independently. New questions return to investigation. New evidence that changes a conclusion triggers review of dependent claims and decisions.

### Context and memory constraints

- Treat context as a working window, not the canonical memory store. Retrieve a compact task packet from durable records: goal, scope/authorization, repository and commit, current state, evidence, contradictions/failures, unknowns, and next action.
- Use the packet as an index, not as a substitute for original evidence. Reopen source records before changing consequential conclusions.
- Search exact identifiers first, then existing full-text retrieval and bounded fallbacks. Expand queries when recall may be incomplete; record NOT_FOUND or INDETERMINATE rather than guessing.
- Preserve raw originals separately from refined summaries. A summary, embedding, or retrieval hit is not proof of source truth.
- Design for external-resource failure: record unavailable sources, backup/restore state, and the last independently verified checkpoint.

### Evidence and status gates

- Search failure is not evidence of nonexistence.
- Multiple pages derived from one original source do not count as independent corroboration.
- Do not promote discovery candidates or rule-based tallies into confirmed facts without review.
- Keep retrieval metrics separate from answer correctness, scientific validity, and end-to-end task success.
- Use NOT_RUN, UNKNOWN, INDETERMINATE, and NOT_ESTABLISHED where evidence is absent; never convert these to PASS.
- Any benchmark claim must state numerator/denominator or sample count, dataset version/hash, code revision, environment, and evaluation method.

The detailed operating protocol is [External Extended Intelligence Operating Protocol v0.1](research/EXTERNAL_EXTENDED_INTELLIGENCE_OPERATING_PROTOCOL_v0.1_KO.md).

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


## Enforcement status

This contract is agent-facing repository guidance. It is not, by itself, a machine-enforced runtime gate. The currently observed CI job runs unit tests and Python compilation; it does not verify that every agent actually followed the investigate → verify → refine → accumulate → compute sequence. Report this distinction explicitly until a separate CI policy checker or execution wrapper is implemented and tested.
