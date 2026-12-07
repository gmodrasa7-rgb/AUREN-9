# IVS-0R Audit — Research Integrity Hardening

Date: 2026-12-07
Branch: `fix/ivs0r-research-integrity-20261207`
Base: `51e8eeab788b79ce5ec4f18391ca0b5fb50eda2f` (main)

## Scope correction

The earlier conversational audit attributed seven implementation defects to the AUREN main branch. Read-only inspection of the exact main commit shows that several cited modules and features (`tools/auren_eval.py`, `tools/auren_receipt.py`, persistent provider cache, and cross-process provider pacing) are present only on PR #53's feature branch, not on main. They are therefore PR #53 integration-gate findings, not defects in the main snapshot.

This distinction is material: this branch is based on main and does not silently import the unmerged PR feature tree. The PR-only findings remain open and must be re-audited against the eventual integration candidate.

## Verified main-branch findings and changes

### 1. Malformed provider records were silently skipped while the run was marked SUCCEEDED

Before: discovery skipped records without a URL or provider ID, but still reported the provider run as `SUCCEEDED`.

Change: validate provider result shape and required fields; reject unsafe/non-HTTP URLs, URL userinfo, missing identifiers, and provider mismatches. If any records are skipped, record `PARTIAL` with the skipped count and reason.

### 2. Provider errors could persist API credentials

Before: exception text was copied into `ingestion_runs.error`. HTTP client exceptions can include request URLs; OpenAlex API keys are passed in the query string.

Change: redact known credential values and sensitive URL query parameters before persisting provider error messages. Strip URL userinfo and redact API-key, token, password, client-secret, and mailto parameters in URL diagnostics.

### 3. Provider response shape was not checked

Before: a malformed provider adapter return value could fail later in record processing, obscuring the boundary failure.

Change: require a list response; otherwise record a bounded `FAILED` run with a clear type error.

### 4. GitHub Actions dependencies used mutable tags

Before: the two main-branch workflows referenced checkout/setup-python/upload-artifact by version tags.

Change: pin all current external Actions in both workflows to full commit SHAs:
- checkout v4.2.2: `11bd71901bbe5b1630ceea73d27597364c9af683`
- setup-python v5.6.0: `a26af69be951a213d495a4c3e4e4022e16d87065`
- upload-artifact v4.6.2: `ea165f8d65b6e75b540449e92b4886f43607fa02`

The exact tag refs were resolved to commit objects through the upstream GitHub repositories before pinning.

## Regression tests added

`tests/test_discovery_runtime_integrity.py` covers:
- malformed provider rows produce PARTIAL rather than SUCCEEDED;
- malformed provider response shape produces FAILED;
- API-key query values are redacted from persisted error records;
- URL diagnostics preserve ordinary query fields while removing secrets and fragments.

## PR #53-only findings — still open

The following issues were observed in the unmerged PR #53 feature tree and are not implemented in this main-based patch:
- retrieval source-independence ratio omits unlabelled retrieved sources;
- claim-label accuracy omits expected labels that were not predicted;
- receipt validation does not enforce parseable timezone-aware timestamps and contiguous page numbering;
- OpenAlex cursor requests are not excluded from the persistent response cache (only Crossref cursor requests are excluded);
- provider request leases have no ownership token, so a delayed request may release a newer request's lease;
- HTTP 429 Retry-After is not propagated to the shared provider pacing state.

These are blockers for PR #53 integration. They require a separate patch against the exact PR feature tree and a merge-base reconciliation with main; this branch does not claim to fix them.

## Verification status

- Source and workflow edits committed to this isolated branch.
- Regression tests added but not yet executed in this environment.
- GitHub Actions CI must run against the resulting PR head SHA.
- No live provider requests, database migration, PR merge, or main-branch change was performed.
- No performance, precision, recall, or recovery improvement is claimed before test execution.

## External technical basis

- OpenAlex cursor pagination: https://help.openalex.org/api/paging/
- SQLite transaction semantics: https://www.sqlite.org/lang_transaction.html
- Python urllib redirect behavior: https://docs.python.org/3/library/urllib.request.html
- GitHub Actions dependency pinning: https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions
