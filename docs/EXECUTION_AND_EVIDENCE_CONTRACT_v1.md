# Execution and Evidence Contract v1.1

**Status:** MERGED_MAIN / CI_PASS  
**Applies to:** AUREN research and repository-maintenance tasks.

## 1. Purpose

Make task execution observable and resumable. Investigation, implementation, testing, verification, commit, and persistence are separate states and cannot be inferred from one another.

## 2. Implemented execution ledger

The additive schema v4 introduces the execution ledger; schema v5 adds exact blocked-task resumption:
- `execution_tasks`: stable task IDs, unique idempotency keys, request hashes, repository/base references, acceptance criteria, and current state;
- `execution_events`: append-only ordered state history;
- `execution_receipts`: append-only evidence payloads with SHA-256 digests.

The existing legacy `tasks` table is preserved. The new ledger is separate to avoid silently changing existing consumers or data.

## 3. CLI

Initialize or upgrade an existing local database (schema is additive and uses CREATE IF NOT EXISTS):

```bash
python tools/auren_tasks.py init --db data/auren.sqlite
```

Create a task. Repeating the same idempotency key and identical request returns the existing task; reusing the key with different content is rejected:

```bash
python tools/auren_tasks.py create \
  --db data/auren.sqlite \
  --objective "Investigate and fix a reproducible defect" \
  --idempotency-key "issue-123-fix-v1" \
  --repo "owner/repository" --base-ref main --base-sha "<40-character-sha>" \
  --acceptance-json '["regression test passes","existing behavior preserved"]'
```

Advance only through allowed states. Evidence may be passed directly to `transition` or stored first with `receipt`:

```bash
python tools/auren_tasks.py transition --task tsk_ID --to-state INVESTIGATED \
  --evidence-json '{"sources":["official documentation"],"search_scope":"queries and repositories searched","prior_work_reviewed":true}'
python tools/auren_tasks.py show --task tsk_ID
```

Required evidence gates:
- INVESTIGATED: `sources`, `search_scope`, `prior_work_reviewed`
- DESIGNED: `acceptance_criteria`, `falsification_test`, `competing_hypothesis`
- IMPLEMENTED: `changed_paths`, `change_summary`
- TESTED: `command`, integer `exit_code=0`, `environment`, output SHA-256, and immutable output reference
- VERIFIED: verifier ID/role distinct from implementer, verification method, evidence references, and PASS evidence for every declared acceptance criterion
- COMMITTED: 40-character Git commit SHA and commit URL
- PERSISTED: expected and observed SHA-256 digests must match, with a read-back reference

A blocked task requires a concrete `blocker`; a failed task requires a `failure`. FAILED, PERSISTED, and CANCELLED are terminal. BLOCKED stores the exact state from which it was entered and can resume only to that state; the database trigger enforces this. Explicit cancellation remains available. The CLI automatically stores a SHA-256 receipt for every evidence-gated transition. The ledger records transitions and receipts; it does not execute arbitrary commands or cryptographically prove that a named verifier is a separate person.

## 4. State machine and evidence rules

`PROPOSED → INVESTIGATED → DESIGNED → IMPLEMENTED → TESTED → VERIFIED → COMMITTED → PERSISTED`

Failure/exception states: `BLOCKED`, `FAILED`, `CANCELLED`. A failed test cannot advance to TESTED. A retry must preserve the earlier failed receipt and event.

## 5. Research and IVS-0R review

For material changes:
1. Recover relevant canonical documents, previous decisions, failures, and incomplete work.
2. Search primary literature, standards, official documentation, source repositories, and relevant engineering/community reports.
3. Record queries, dates, databases, language/access limits, and failed searches.
4. Compare a competing hypothesis and define a falsification test.
5. Separate direct observations, source-reported facts, calculations, inferences, hypotheses, and unknowns.
6. Preserve negative results and source lineage.

IVS-0R is implemented as a separate audit CLI: `python tools/ivs0r_audit.py --db data/auren.sqlite --task TASK_ID`. It independently checks SQLite integrity, event continuity, receipt SHA-256 digests, and evidence completeness. It returns FAIL when required fields or integrity checks fail; otherwise it returns INDETERMINATE until an external verifier authenticates identity, re-runs tests, and fetches the remote read-back. It cannot prove caller-supplied evidence is true or read a remote system by itself.

## 6. Repository and workflow safety

- Read current content and base commit before editing.
- Use a dedicated branch and pull request; preserve canonical research artifacts.
- Do not publish secrets, credentials, private family/health/financial data, or unlicensed full text.
- GitHub Actions should use minimum token permissions and immutable action references. Avoid privileged triggers for untrusted PR code.
- Never merge, deploy, trigger paid services, or transmit sensitive data without the applicable authorization.

The current test workflow already uses read-only `contents: read` permissions and full commit-SHA action pins. A concurrency group now cancels superseded runs for the same workflow/ref.

## 7. Verification and metrics

The CI suite runs `python -m unittest discover -s tests -v` and compiles all Python tools. Local unit tests cover idempotent creation, idempotency-key conflicts, evidence-gated transitions, skipped-state rejection, and append-only event protection.

Track implementation precision, regression rate, acceptance-criteria verification coverage, persistence read-back success, and safe recovery rate. Report UNKNOWN where denominators are unavailable.

## 8. Limits

The ledger and IVS-0R auditor are local SQLite components. They are not a hosted queue, distributed lock service, always-running agent, remote database synchronizer, semantic fact verifier, or automatic ChatGPT memory synchronizer. The auditor returns FAIL for internal inconsistencies and INDETERMINATE for structurally valid records because it cannot itself authenticate reviewer identity, rerun arbitrary external tests, or fetch remote objects. A separate verifier must obtain the remote read-back and compare digests before a task can be independently declared PASS.
