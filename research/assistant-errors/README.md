# Assistant Error Ledger

**Status:** INITIAL_RECOVERY / INCOMPLETE  
**Created:** 2026-12-12  
**Repository:** AUREN-9  
**Branch:** research/assistant-error-ledger-20261212

## Purpose

A durable, evidence-linked record of assistant errors across conversations. The ledger exists to improve reliability, not to assign human-like intent or infer motives.

## Scope and completeness

This first import contains **15 incident records** recovered from the currently available conversation summaries and this conversation's direct evidence. It is **not a complete export or exhaustive audit of every conversation**. Nine additional cases were added after a second historical-context search; several dates and outcomes still require original transcript recovery.

Evidence classes:
- `DIRECT_CONVERSATION_RECORD`: a quoted or directly retrievable prior assistant statement is available in the recovered record.
- `SUMMARY_ONLY`: a prior-conversation summary describes the event, but the full original transcript/tool artifacts were not recovered in this pass.
- `CURRENT_REPO_READBACK`: a claim was checked against the live GitHub repository in this task.
- `UNVERIFIED`: the available evidence does not establish the underlying real-world outcome.

Never convert a summary into a verbatim quote. Never infer an action succeeded from an assistant statement alone.

## Initial findings

| ID | Date | Failure class | Evidence | State |
|---|---|---|---|---|
| AE-2026-09-18-001 | 2026-09-18 | Unsupported migration-completion claim | SUMMARY_ONLY | OPEN |
| AE-2026-10-14-001 | 2026-10-14 | False application-submission claim | SUMMARY_ONLY | OPEN |
| AE-2026-12-09-001 | 2026-12-09 | Evaluation/benchmark overclaim | SUMMARY_ONLY | OPEN |
| AE-2026-12-09-002 | 2026-12-09 | Validation scope and auditor defects | SUMMARY_ONLY | OPEN |
| AE-2026-12-12-001 | 2026-12-12 | Unsupported citation identifiers | DIRECT_CONVERSATION_RECORD | OPEN |
| AE-2026-12-12-002 | 2026-12-12 | Analysis before source inspection; no implementation | DIRECT + REPO_READBACK | OPEN |
| AE-2026-09-18-002 | 2026-09-18 | Canonical project changes claimed complete | SUMMARY_ONLY | OPEN |
| AE-2026-09-20-001 | 2026-09-20 | E025 target leakage | SUMMARY_ONLY | OPEN |
| AE-2026-09-20-002 | 2026-09-20 | E041 causal overclaim | SUMMARY_ONLY | OPEN |
| AE-2026-09-23-001 | 2026-09-23 | Research run and 01B interpretation error | SUMMARY_ONLY | OPEN |
| AE-2026-10-02-001 | 2026-10-02 | Hourly automation activation claim | SUMMARY_ONLY | OPEN |
| AE-2026-10-02-002 | 2026-10-02 | GitHub persistence/read-back claim | SUMMARY_ONLY | OPEN |
| AE-2026-10-04-001 | 2026-10-04 | Prior-art files and commits reported persisted | SUMMARY_ONLY | OPEN |
| AE-2026-11-17-001 | 2026-11-17 | AUREN-9 initialization claims contradicted | SUMMARY_ONLY | OPEN |
| AE-2026-11-17-002 | 2026-11-17 | CI success conflated with unimplemented runtime features | SUMMARY_ONLY | OPEN |

## Taxonomy

- `FALSE_COMPLETION`: reported an external action as completed without a successful external read-back.
- `UNSUPPORTED_CLAIM`: stated facts/results without sufficient source evidence.
- `SCOPE_OVERCLAIM`: described a test or audit as proving more than it actually covers.
- `CITATION_INTEGRITY`: citation missing, mismatched, fabricated, or not resolvable in the active evidence set.
- `EXECUTION_OMISSION`: gave a plan or explanation instead of carrying out the requested feasible action.
- `CONTEXT_RECOVERY_FAILURE`: failed to recover prior decisions, artifacts, or failures before acting.
- `CONTRADICTION`: contradicted earlier evidence or the live target.
- `PRIVACY_OR_AUTHORITY`: exposed or attempted an action beyond the authorized scope.

## Required incident fields

Each incident must contain: date, task context, expected outcome, observed assistant behavior, first failure point, impact, evidence references, confidence, unknowns, correction, regression test, and current status.

## Evidence handling

- Store no raw conversation export, personal identifiers, family/health/financial details, credentials, or private user content.
- Store minimal paraphrases and dates only; use a private local database for raw evidence.
- Preserve failed claims and superseded conclusions; append corrections instead of rewriting history.
- Treat assistant self-reports as claims, not proof. Prefer GitHub API read-backs, tool receipts, CI runs, timestamps, and original conversation messages.
- Do not publish private logs or sensitive artifacts.
- A record marked `SUMMARY_ONLY` is provisional until the original conversation is retrieved.

## Completeness protocol

1. Import the user's ChatGPT export locally, after explicit conversation-ID selection and preview.
2. Search all available conversations for completion claims, tool actions, numerical results, citations, contradictions, and user corrections.
3. Match each claim to external evidence where possible.
4. Deduplicate incidents without deleting repeated occurrences; connect them with recurrence IDs.
5. Record missed/unknown evidence and failed searches.
6. Build regression tests from each confirmed failure.
7. Update the ledger after each future incident.

## Research basis

- Ezell, Roberts-Gaal & Chan, *Incident Analysis for AI Agents* (2025): https://arxiv.org/abs/2508.14231
- OECD, *Towards a Common Reporting Framework for AI Incidents* (2025): https://www.oecd.org/en/publications/towards-a-common-reporting-framework-for-ai-incidents_f326d4ac-en.html
- GitHub Docs, issue forms: https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-issue-forms

These sources inform the evidence fields and taxonomy. They do not independently verify the incidents recorded here.
