# Cross-repository archive manifest

## Purpose

This private archive index records a dated, machine-readable inventory of the three AUREN research repositories. It is an index and provenance aid, not a substitute for source files, experiment artifacts, evidence ledgers, or Git history.

## Files

- `archive_manifest.schema.json`: JSON Schema Draft 2020-12 validation contract.
- `snapshots/2026-12-20.open-pull-requests.json`: point-in-time GitHub REST API inventory.

## Evidence and provenance model

The manifest follows the core W3C PROV distinction:

- Entity: repository, commit, pull request, research record, experiment artifact.
- Activity: discovery, transformation, review, experiment, publication, backup, restore.
- Agent: person, organization, automation or model responsible for an activity.

Use RO-Crate 1.1 / JSON-LD when packaging complete research objects. Use FAIR principles for discoverability, access conditions, interoperability and reuse. Keep the manifest compact and link to canonical artifacts rather than copying them.

## Disposition contract

- `UNADJUDICATED`: inventory metadata only; no merge recommendation.
- `KEEP`: canonical or unique history to preserve.
- `STACKED`: depends on another PR/branch and must be reconciled in dependency order.
- `SUPERSEDED`: only after unique commits, diffs, evidence and failure history are preserved.
- `BLOCKED`: missing evidence, failing checks, policy gap or unresolved conflict.
- `READY`: only after exact-head CI, ancestry/diff review, independent approval, read-back and rollback path.

Never infer `READY` from a green aggregate check. GitHub explicitly treats skipped jobs as successful for required-check purposes. Validate that each mandatory job actually ran on the exact head SHA.

## Privacy boundary

This archive lives in private AUREN-9. Do not copy this manifest, private repository metadata, raw conversations, family/health/financial/employment information, credentials, tokens, or private Drive identifiers to AUREN-All. Public exports must be separately generated from an explicit allowlist and independently checked for secrets and personal data.

## Refresh and verification

Regenerate the snapshot from GitHub's live API before any release decision. Validate it against the JSON Schema, compare exact head/base SHAs, inspect changed-file overlap and commit ancestry, retrieve check runs for each exact head, and record reviewer identity and read-back evidence. Preserve each snapshot as immutable dated history; create a new snapshot rather than overwriting a previous one.

## Known scope limitation

The 2026-12-20 snapshot contains open PR metadata only. It does not yet include all issues, closed/superseded PR lineage, source/evidence/experiment graph, full check-run payloads, or automated diff/dependency adjudication. All PR dispositions therefore remain `UNADJUDICATED`.

## Automated validation (2026-12-20 follow-up)

The archive CI now installs the pinned `jsonschema==4.24.0` validator, validates the manifest against Draft 2020-12 with date/time/URI format checking, and enforces cross-record invariants that JSON Schema cannot express directly: repository identity uniqueness, exact per-repository counts, total count, draft/ready counts, known repositories, and unique (repository, PR number) identities. Unit tests include negative cases for duplicate identities, incorrect counts, unknown repositories, and unexpected properties.

The snapshot summary uses canonical `owner/repository` names consistently. A green workflow is necessary but not sufficient for release: exact-head checks, diff/dependency review, independent review, and restore testing remain separate gates.

## PR relationship audit (2026-12-20)

See `audits/2026-12-20-pr-relationship-audit.json`. Branch-stack edges were derived across the 146-record snapshot by exact `base_ref == another open PR head_ref`. Changed-file overlap was inspected for nine priority PRs only; this is explicitly not a complete 146-PR diff audit.

Confirmed branch-stack metadata:
- AUREN-All #4 → #5 → #6.
- Project Intersection #404 → #403.

The nine-PR path audit identifies shared paths requiring coordinated review. A shared path is a conflict candidate, not proof of semantic conflict. No PR disposition or merge decision is inferred.

The validator is executed by `.github/workflows/tests.yml` on pull requests to `main` and on pushes to the archive validation branch. The run must be inspected at the exact PR head SHA; a successful historical run is not evidence for a later commit.
