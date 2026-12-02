# Continuity Record Template

Status: TEMPLATE — copy one record per non-trivial task. Do not store secrets or unnecessary personal data.

## Identity
- task_id:
- project_id:
- title:
- status: PLANNED | RUNNING | BLOCKED | COMPLETED | FAILED | CANCELLED
- updated_at_utc:
- owner_or_actor:

## Objective and acceptance
- objective:
- acceptance_criteria:
  - 

## Canonical state
- canonical_repository_or_document:
- branch_or_version:
- exact_commit_sha_or_revision:
- source_files_and_hashes:
  - path:
    sha256:
- last_verified_at_utc:

## Execution ledger
- completed:
  - action:
    evidence_url_or_ref:
    exact_revision:
- failed:
  - action:
    condition:
    expected:
    observed:
    reproducible: YES | NO | UNKNOWN
- decisions:
  - decision:
    status: KEEP | MODIFY | HOLD | KILL | UNSUPPORTED
    rationale:
    supporting_evidence:
    contradicting_evidence:

## Current state
- verified_facts:
  - 
- inferences:
  - 
- hypotheses:
  - 
- unknowns:
  - 
- blockers:
  - 

## Resume
- next_action: one concrete executable step
- required_user_approval:
- do_not_repeat:
  - failed approach + matching conditions
- retrieval_sources:
  - 

## Verification
- command_or_procedure:
- result:
- ci_run_url:
- tested_commit_sha:
- independent_review:
- recovery_or_rollback_status:

## Change control
- supersedes_record_id:
- superseded_by_record_id:
- change_reason:
- change_event_ref:
