# Continuity Recovery and Evidence Contract v1

Status: PROPOSED IMPLEMENTATION CONTRACT
Date: 2026-12-19
Scope: AUREN-9 continuity, private conversation recovery, research handoff, and IVS-0R verification.

## 1. Non-negotiable invariants

1. Recover existing canonical state, prior decisions, failures, counterexamples, and unfinished work before starting a new research cycle.
2. Preserve original sources. Derived summaries must retain source locators, timestamps, content hashes where available, and extraction status.
3. Never treat an assistant-generated summary as direct evidence when the original source is required. Label it INFERRED or UNVERIFIED.
4. Keep private conversation exports, personal data, and raw user files outside public GitHub. Public artifacts may contain only sanitized summaries, pseudonymous case IDs, and non-sensitive evidence pointers.
5. Distinguish OBSERVED, CONFIRMED, INFERRED, HYPOTHESIS, UNVERIFIED, REFUTED, and SUPERSEDED.
6. No task is VERIFIED without an external read-back or an independent verification receipt appropriate to the effect.
7. Missing history, inaccessible sources, and failed searches remain explicit gaps. They must never be interpreted as evidence of absence.
8. A safety, governance, memory, or automation task must not silently replace Project Intersection's founding research objective: voluntary coexistence, independent persistence, reciprocal development, and shared flourishing among distinct agents.

## 2. Session-start recovery gate

Before substantive research or implementation, construct a recovery packet containing:

- current repository, branch, commit, and dirty/uncommitted state when accessible;
- canonical research objective and current question;
- last accepted decisions and superseded decisions;
- open hypotheses and competing explanations;
- failures, negative results, counterexamples, and regression links;
- unfinished tasks with exact status and dependencies;
- latest prior-art search receipt and unresolved search fronts;
- unavailable sources and uninspected date ranges;
- next action with an acceptance test.

If a required source is unavailable, continue only with clearly bounded work and mark the missing dependency. Do not claim full recovery.

## 3. Evidence and memory record

Each memory record should be represented using the existing schema where possible. Required logical fields:

- record_id, record_type, created_at, valid_from, valid_to;
- source_locator, source_hash, source_kind;
- evidence_state and confidence rationale;
- claim_or_event, project_question, affected_artifact;
- supersedes, contradicts, depends_on, recurrence_of;
- privacy_classification and retention_policy;
- verification_receipt and last_read_back.

Do not add a new memory class until the existing five classes have been inspected for overlap. Prefer relations and typed records over duplicate parallel registries.

## 4. Conversation export ingestion

- Use explicit conversation-ID allowlists for private export ingestion.
- Preserve source export unchanged in private storage.
- Parse the selected visible conversation path separately from alternative branches.
- Keep tool calls/results and attachments in separate typed records; do not silently discard execution evidence.
- Exclude hidden reasoning and non-user-visible internal content from ordinary transcript memory.
- Fail closed on malformed or ambiguous current-node ancestry.
- Alternative branches require explicit opt-in and must be labelled as alternatives.
- Record counts for conversations, messages, branches, tool events, attachments, skipped records, and parse failures.
- Reconcile imported counts against source metadata and emit a machine-readable receipt.

## 5. Research-first loop

1. Read canonical corpus and previous search receipt.
2. State the unresolved question and competing hypotheses.
3. Search original studies, replications, null results, disconfirmations, and adjacent-field methods.
4. Verify bibliographic identity at publisher/original source; record full-text versus abstract-only access.
5. Deduplicate by DOI/study lineage, not DOI alone.
6. Record exact query, source, date, exclusions, access gaps, and new knowledge delta.
7. Persist to the existing canonical register, read back, and verify the saved revision.
8. Only then select experiments, simulations, or implementation tasks.

Saturation is question × mechanism × discipline × contrary-evidence-front specific, reversible, and never asserted globally.

## 6. Failure-to-regression workflow

For every confirmed recurring failure:

1. assign a pseudonymous case ID;
2. link the original private source locator outside public GitHub;
3. classify the failure and impact;
4. record at least one competing root-cause explanation;
5. define the correction/control;
6. create a regression test that fails before the correction and passes after it;
7. verify the exact commit/CI run;
8. sample independently to estimate false positives and missed cases.

A drafted rubric, open issue, green CI, or successful synthetic test is not proof that the full historical audit is complete.

## 7. External side-effect recovery

For operations with external effects:

- assign stable effect_id and idempotency key;
- persist intent and outbox event atomically;
- record attempt number and provider response;
- on timeout, mark OUTCOME_UNKNOWN and query the provider before retrying;
- deduplicate inbound events through an inbox ledger;
- perform external read-back after success;
- preserve irreconcilable outcomes for manual adjudication.

Do not claim exactly-once delivery unless the external provider and consumer semantics establish it.

## 8. Evaluation protocol

Build a private, access-controlled evaluation set from recoverable conversations. Keep gold labels separate from indexed memories.

Measure at minimum:

- evidence Recall@k and Precision@k;
- temporal/supersession accuracy;
- decision and constraint retrieval accuracy;
- failure/counterexample reuse rate;
- abstention accuracy when evidence is absent;
- task-resumption success;
- false-completion rate;
- independent reproduction rate;
- privacy leakage rate.

Use LongMemEval and LoCoMo as external task references, not as substitutes for a Korean user-specific evaluation set. Compare every change against a fixed baseline and report confidence intervals where sample size permits. Do not optimize a single aggregate score at the expense of privacy, temporal correctness, or false completion.

## 9. Acceptance criteria

This contract is not complete merely because it is committed.

- A clean session restart reconstructs the canonical objective, latest decisions, open failures, and next task from persisted state.
- A malformed or ambiguous conversation export fails closed with a visible receipt.
- A superseded fact is not returned as current.
- A known failure is retrieved before a matching risky operation.
- An unavailable source is reported as unknown, not absent.
- A task with no external read-back cannot reach VERIFIED.
- Private raw conversation data never appears in public artifacts.
- The recovery packet links to the current Project Intersection research question and does not replace it with infrastructure work.

## 10. Current known gaps (must remain open until tested)

- Full private conversation export has not been audited in this change.
- Local user database has not been accessed or migrated.
- Google Drive backup/restore has not been tested end-to-end.
- ChatGPT automatic synchronization and always-on agent execution are not established.
- LongMemEval/LoCoMo and Korean-specific evaluation have not been run against the user's corpus.
- PR #125 and PR #123 remain separate pending changes; this contract does not imply they are merged.
- Project Intersection E008 remains uncompleted and E009's negative result remains preserved.

## 11. Required next execution

1. Review and integrate this contract with existing AGENTS.md, autonomous research loop, and prior-art-first policy; resolve conflicts rather than creating parallel rules.
2. Complete the private historical failure audit under Issue #113 using an explicit coverage manifest.
3. Run the evaluation protocol on a privacy-preserving sample.
4. Execute restart, backup/restore, and external-effect fault-injection tests.
5. Publish sanitized results and exact verification receipts; keep private evidence private.
