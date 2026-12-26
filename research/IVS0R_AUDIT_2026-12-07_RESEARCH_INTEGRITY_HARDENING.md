# IVS-0R Audit — Main-branch workflow hardening

Date: 2026-12-07
Branch: `fix/ivs0r-research-integrity-20261207`
Base: `51e8eeab788b79ce5ec4f18391ca0b5fb50eda2f` (main)

## Scope

This PR is limited to the main-only AG community discovery workflow. The broader OpenAlex/Crossref research collector code is replaced by PR #53's advanced implementation during eventual integration; its error-redaction, candidate-validation, evaluation, receipt, cache, and lease corrections are maintained on stacked PR #54.

## Verified main-only change

The workflow `.github/workflows/ag-community-discovery.yml` used mutable Action tags. This PR pins:
- `actions/checkout` to the verified v4.2.2 commit SHA `11bd71901bbe5b1630ceea73d27597364c9af683`
- `actions/setup-python` to the verified v5.6.0 commit SHA `a26af69be951a213d495a4c3e4e4022e16d87065`
- `actions/upload-artifact` to the verified v4.6.2 commit SHA `ea165f8d65b6e75b540449e92b4886f43607fa02`

The tests workflow is intentionally left unchanged here because the stacked PR #54 updates its triggers and pins its dependencies on the PR #53 feature path. This avoids competing edits to the same workflow file.

## Verification

- Exact head: `62d3e9ef6a9898ef4fef1a19b290a972cd4218f5`
- GitHub Actions pull_request run `47808975686`: SUCCESS.
- At that head the temporary discovery regression tests also passed (12 tests total) and Python compilation passed.
- This PR has since been narrowed to the community workflow only; a fresh CI run on the narrowed head is required before merge.

## Integration constraints

- Main-only Discourse SSRF safety hold remains intact.
- PR #54 and PR #53 must be integrated without dropping `.github/workflows/ag-community-discovery.yml`, `tools/auren_community_discovery.py`, its tests, and its audit records.
- The main-only and feature-branch changes both touch `.github/workflows/tests.yml`; PR #54 owns the final tests workflow version. This PR does not.
- No application data, user database, or canonical research record was changed.
- No PR has been merged to main.
