# Execution and Evidence Contract v1.0

**Status:** PROPOSED_IMPLEMENTATION  
**Applies to:** AUREN research and repository-maintenance tasks  
**Purpose:** Prevent investigation, recommendation, implementation, testing, verification, and persistence from being reported as interchangeable states.

## 1. Mandatory task record

Every material task must have a stable task ID and record:

- objective and acceptance criteria;
- canonical source/repository and exact base commit;
- prior decisions, failed attempts, and unresolved dependencies reviewed;
- source/evidence references and search scope;
- competing explanations and at least one falsification test;
- planned file changes and risk classification;
- actual commands/tools invoked and their outputs;
- changed paths, commit/PR identifiers, test results, and remaining limitations.

Do not place secrets, credentials, private personal data, or unlicensed source text in task records.

## 2. Non-interchangeable lifecycle states

A task may advance only when its exit condition is evidenced:

| State | Meaning | Minimum evidence |
|---|---|---|
| PROPOSED | A candidate action exists | Written objective and rationale |
| INVESTIGATED | Relevant sources and prior work examined | Source list, scope, date, search failures |
| DESIGNED | Change and acceptance criteria specified | Change plan and falsification test |
| IMPLEMENTED | Files or system state changed | Exact paths and resulting diff/commit |
| TESTED | Tests actually executed | Command, environment, exit code, output |
| VERIFIED | Acceptance criteria independently checked | Separate verification result and evidence |
| COMMITTED | Change committed to a named ref | Commit SHA and URL |
| PERSISTED | Canonical record updated and retrievable | Read-back of the stored record |
| BLOCKED | A concrete dependency prevents progress | Blocker, attempted alternatives, next action |

A task can be partially complete. Report each state separately. Never infer TESTED from IMPLEMENTED, VERIFIED from TESTED, or PERSISTED from COMMITTED.

## 3. Research and IVS-0R review

Before material implementation:

1. Recover the relevant canonical documents, previous decisions, failures, and incomplete work.
2. Search primary literature, standards, official documentation, source repositories, and relevant engineering/community reports.
3. Record search queries, dates, databases, language/access limits, and unsuccessful searches.
4. Compare at least one plausible competing hypothesis.
5. Define a result that would falsify or materially weaken the preferred explanation.
6. Separate direct observation, source-reported fact, calculation, inference, hypothesis, and unknown.
7. Preserve negative results and disagreements; do not promote self-generated or same-lineage agreement to independent evidence.

IVS-0R review is a review discipline, not a claim that a formal external IVS-0R engine ran. Record the actual checks performed.

## 4. Change safety and repository boundaries

- Read the current file and branch before editing; never overwrite from a remembered or partial copy.
- Prefer a dedicated branch and reviewable pull request over direct default-branch mutation.
- Preserve canonical source files, historical results, negative results, and provenance.
- Do not silently move, delete, rewrite, or merge canonical research artifacts.
- Do not publish private AUREN data into a public repository.
- Do not merge a pull request, trigger a paid service, expose secrets, or transmit sensitive data to an external service without the required explicit authorization.
- If a write or test tool is unavailable, mark the exact stage BLOCKED; provide a reproducible local handoff rather than claiming completion.

## 5. Verification requirements

For code changes, select checks appropriate to the change and record:

- syntax/compile checks;
- focused unit or regression tests;
- full test suite when feasible;
- data/schema migration and backward-compatibility checks when applicable;
- negative and boundary cases;
- clean read-back of changed files and repository ref after the write.

A green test suite proves only the tested behavior in the recorded environment. It does not establish scientific validity, production reliability, or independent replication.

## 6. Completion report format

Use this compact report:

```text
TASK_ID:
OBJECTIVE:
CANONICAL_BASE:
STATUS:
SOURCES_AND_SEARCH_SCOPE:
COMPETING_HYPOTHESIS:
FALSIFICATION_TEST:
CHANGED_PATHS:
IMPLEMENTATION_EVIDENCE:
TEST_COMMANDS_AND_RESULTS:
INDEPENDENT_VERIFICATION:
COMMIT_OR_PR:
PERSISTENCE_READBACK:
UNRESOLVED_AND_BLOCKED:
NEXT_DISCRIMINATING_ACTION:
```

Only claim completion for the stages with evidence. If no repository write occurred, say so explicitly.

## 7. Metrics and failure handling

Track at minimum:

- implementation precision: accepted changes / all attempted changes;
- regression rate: changes causing previously passing checks to fail / tested changes;
- verification coverage: acceptance criteria independently checked / total criteria;
- persistence success: records successfully read back / records intended to persist;
- recovery: proportion of failed changes that can be reverted or safely retried.

Do not fabricate rates when denominators or observations are missing. Record UNKNOWN.

On failure, preserve the failure output, identify trigger and impact, revert only when safe, and add a regression test or explicit unresolved item. A retry must not erase the original failure.

## 8. Current capability boundary

This contract does not itself implement autonomous scheduling, remote database synchronization, semantic fact verification, automatic ChatGPT memory synchronization, or an always-running agent. Those capabilities remain unimplemented until separately coded, tested, and documented.
