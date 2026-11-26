# Capability Boundaries and Execution Matrix

**Audit date:** 2026-11-26  
**Repository:** `gmodrasa7-rgb/AUREN-9`  
**Audited default-branch commit:** `51e8eeab788b79ce5ec4f18391ca0b5fb50eda2f`

This register prevents proposed capabilities, connector features, and future goals from being reported as implemented AUREN functionality. Re-audit when code, workflows, tools, or permissions change.

## 1. Repository-implemented capabilities

| Capability | Status | Evidence / boundary |
|---|---|---|
| SQLite knowledge base schema v3 | CONFIRMED (documented implementation) | `README.md`, `database/README.md`; local database, not hosted sync |
| Sources, claims, evidence, memory classes, task state, evaluations, ingestion runs, candidate queue, adjudication ledger | CONFIRMED (schema scope) | README; inspect migrations and tests before relying on individual semantics |
| Local CLI and FTS5 search | CONFIRMED (documented) | `tools/auren_kb.py`; local Python 3.10+, SQLite FTS5 |
| OpenAlex/Crossref bounded metadata discovery | CONFIRMED (documented) | `tools/auren_discovery.py`; candidates remain PENDING |
| Public GitHub/Hacker News/Stack Exchange community discovery | CONFIRMED (documented) | `tools/auren_community_discovery.py`; bounded metadata-only discovery |
| Rule-based claim/evidence adjudication | CONFIRMED (limited) | Counts directional evidence; not NLI, truth probability, source independence, or scientific-quality scoring |
| GitHub Actions unit tests and Python compilation | CONFIRMED (workflow configured) | `.github/workflows/tests.yml`; actual pass requires a run for the exact commit |
| Manual community-discovery workflow | CONFIRMED (workflow configured) | `.github/workflows/ag-community-discovery.yml`; workflow_dispatch, artifact output, no scheduled run or repository DB sync |
| Human review before candidate promotion | CONFIRMED (documented workflow) | Explicit accept/reject command; acceptance is not a truth verdict |

## 2. Explicitly unavailable / not implemented in audited README

- Hosted or synchronized database.
- Scheduled recurring discovery.
- Automatic GPT/LLM claim extraction.
- Semantic/NLI verification.
- MCP integration.
- Automatic ChatGPT memory synchronization.
- Autonomous promotion of research claims.
- Persistent live database shared between local runs and GitHub Actions.

Do not describe these as working features unless a later implementation, tests, and operational evidence establish them.

## 3. Safety holds

- Discourse provider is disabled pending safe DNS-pinned transport and redirect-target validation.
- Do not enable arbitrary-host requests from user-supplied or discovered URLs.
- Do not copy credentials, contact details, private conversation material, or secrets into the repository.
- Search results are discovery leads, not verified evidence.

## 4. GitHub connector capabilities observed in this audit

The connected GitHub tools successfully read repository files, branches, PR metadata/diffs, commits, workflow runs, and status checks. They also expose branch creation, file creation/update on a branch, PR creation, and some PR/review operations. Availability and permissions must be rechecked for each task.

Not established by this audit:
- Running the repository's Python tests in a local checkout through the GitHub connector.
- Dispatching arbitrary Actions workflows from the current connector.
- Reading or changing repository secrets.
- Changing branch protection or repository settings through the current connector.
- Running a persistent AG process, connecting to the user's Windows PC, or maintaining a live SQLite sync.

## 5. Repository governance observations

At the audited commit, GitHub reported the `main` branch as **not protected** (`protected: false`, protection disabled). The tests workflow is configured for pushes and pull requests targeting `main`, but that does not itself enforce required checks or prevent direct pushes.

This is a verified configuration observation at the audit time, not a permanent guarantee. Do not change repository settings without explicit authorization. Recommend enabling a ruleset/branch protection separately, requiring PR review and successful status checks, after confirming the intended policy with the maintainer.

## 6. Evidence and re-audit protocol

For each status change:
1. Inspect implementation, tests, workflow, and permissions at a pinned commit.
2. Run relevant tests or capture the exact CI run for that commit.
3. Record direct observations separately from inferences and proposals.
4. Update this matrix with date, commit, test command/run URL, limitations, and reviewer.
5. Preserve previous states and failed tests in the audit history.

A configured workflow is not an executed workflow. A successful workflow is not proof of scientific validity. A readable repository is not proof of local-machine or persistent-agent access.
