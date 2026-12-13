# AUREN Governance Ledger v0.1

**Status:** additive implementation on PR #119; exact-head CI is required for each new commit. Synthetic v5-to-v6 migration/backup/restore and audit checks are covered by tests; a real user database has not been accessed or migrated.
**Scope:** goal traceability, failure preservation, and contribution provenance. This is a recordkeeping model, not proof that an asserted goal, cause, contribution, or entitlement is true.

## Why this extends the existing ledger

The existing `execution_tasks`, `execution_events`, and `execution_receipts` remain the sole task lifecycle. Migration v6 adds stable goal identifiers and explicit task-goal edges. It does not create a parallel task engine.

## Goal registry and task traceability

- `goals`: stable `goal_id`, parent hierarchy, supersession pointer, owner, scope, priority, and lifecycle status.
- `goal_events`: append-only event records with a per-goal previous-hash link.
- `execution_task_goals`: explicit typed edge from an execution task to a goal: SUPPORTS, MEASURES, CONSTRAINS, or DEPENDS_ON.
- Investigation acceptance now requires at least one link to an ACTIVE goal. A task without a linked active goal cannot enter INVESTIGATED.

The event hash chain is application-generated and tamper-evident only if independently retained/verified. SQLite triggers prevent event update/delete, but a database administrator can replace the database or rewrite schema; this is not a digital signature or external timestamp.

## Failure preservation

- `failure_episodes` records stage, category, impact, evidence reference, and status.
- `failure_relations` represents evidenced CAUSES, CONTRIBUTES_TO, CORRELATED_WITH, and BLOCKS links.
- Correlation is deliberately not represented as causation. Causal edges require an evidence reference.
- The current CLI records failure episodes. Relation adjudication and lifecycle transitions require a later reviewed interface; no causal graph is auto-inferred.

## Contribution provenance and reciprocity

- `contributions` links a contributor's claimed work to an existing task/goal and evidence reference.
- `contribution_rights` separately records rights holder, permission/license, consent evidence, and restrictions.
- `contribution_returns` records proposed/approved/delivered/disputed/non-applicable returns, the recipient, measurement, allocation basis, and evidence.
- These records do not create payment obligations, valuation, or legal ownership. A contribution claim is not proof of authorship or entitlement; independent review and applicable agreements remain necessary.

## Operational commands

Initialize the database using the existing task CLI, then use `tools/auren_governance.py`:

- `goal-create` registers a stable goal.
- `goal-link` links a task to an ACTIVE goal.
- `audit` recomputes each goal event hash chain, runs SQLite integrity/foreign-key checks, and reports orphan tasks and uncovered ACTIVE goals. Coverage gaps are reported, not silently treated as success.
- `failure-add` records a failure episode.
- `contribution-add`, `rights-add`, and `return-add` record contribution, rights, and return evidence separately.

## Required next verification

1. Run exact-head CI and inspect test logs.
2. Add independent verification of goal event hash chains and external immutable checkpoints.
3. Add audited status-transition APIs for goals and failures.
4. Add failure-edge cycle detection and evidence sufficiency review.
5. `audit` now reports orphan tasks and uncovered ACTIVE goals; review and resolve each finding rather than assuming every goal must have a task at all times.
6. Define contribution review, dispute resolution, and rights/return completeness metrics.
7. A synthetic schema-v5 upgrade test now exercises v6 application, pre-migration backup retention, SQLite Online Backup API restore, integrity_check, foreign_key_check, and preservation of an existing task. This is not a substitute for testing against a real user database copy. No production database migration is performed by this PR.

## Research basis

- W3C PROV-O: interoperable representation of entities, activities, agents, and provenance relations: https://www.w3.org/TR/prov-o/
- GitHub artifact attestations: signed build provenance; private repository support depends on plan: https://docs.github.com/en/actions/concepts/security/artifact-attestations
- Inter-rater reliability: Krippendorff alpha with bootstrap intervals; missingness assumptions must be examined: https://pmc.ncbi.nlm.nih.gov/articles/PMC4974794/


## Audit and migration test additions

- `tools/auren_governance.py audit` independently recomputes the per-goal event hash chain instead of trusting stored hashes, runs SQLite integrity and foreign-key checks, and lists orphan tasks and active goals without linked tasks.
- Tests deliberately insert a forged event to confirm the audit detects a broken chain.
- A synthetic schema-v5 database is backed up before v6 initialization; the test verifies task preservation, v6 migration presence, backup restoration, and database integrity. Real-database migration/recovery remains unverified.
- `tools/auren_tasks.py init` now wraps the schema script in `BEGIN IMMEDIATE` / `COMMIT`; a failure midway rolls back partial DDL. A negative test inserts invalid SQL after a table creation and verifies that the table does not survive.
