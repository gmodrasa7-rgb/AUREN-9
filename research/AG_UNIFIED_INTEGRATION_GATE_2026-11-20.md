# AG Unified Integration Gate v0.1

- Date: 2026-11-20
- Status: REVIEW REQUIRED / NO MERGE AUTHORIZED
- Target baseline observed: `main` at `30f062ab74d52fdd7c0807b7f9e4a63083fd79cd`
- Purpose: prevent individually passing draft PRs from being treated as an integrated AG capability.

## 1. Verified repository state

The following open draft PR heads were inspected. Their associated GitHub Actions workflow run was completed with conclusion `success` at the time of inspection:

| PR | Head SHA | Scope | CI run |
|---|---|---|---|
| #29 | `781dd9519f48725711567cf853d9ba5d9484dae7` | repository self-audit | 44681967614 |
| #30 | `1c6a7d0d8b3c982afcbed92fa7ba215d5592b456` | intent-fidelity specification and fixtures | 44682576720 |
| #31 | `d5c9a250fcd4ee29d827842d054cae90a17a9097` | community memory research and proposed cases | 44684812454 |
| #32 | `45fefb90f3f6b461c438256ca40491ef4e2e0a2e` | GitHub Issues discovery connector | 44725287660 |
| #34 | `4195dfd01f928648bfbbcf6338f35f3ecebc4dd8` | Stack Exchange discovery connector | 44725348257 |
| #35 | `983ce451c8b2f29f7054eee98a32c21fb60b9cdf` | human-reviewed candidate promotion and adjudication consistency | 44726505147 |

These are per-head CI results. They do not establish that the PRs pass together after integration, nor do they establish live API ingestion or production behavior.

## 2. Confirmed integration hazard: competing CI workflow definitions

All inspected workflow variants target `.github/workflows/tests.yml`, but they do not preserve the same checks:

- main: unit tests + py_compile of `auren_kb.py` and `auren_discovery.py`.
- PR #29: repository-wide compileall + `auren_repo_audit.py` + unit tests.
- PR #32: unit tests + py_compile including `auren_community_discovery.py`.
- PR #34: unit tests + py_compile including `auren_stackexchange_discovery.py`.
- PR #35: retains the main workflow definition.

The #29 workflow adds structural checks that are absent from the #32 and #34 workflow variants. Integrating these changes without an explicit canonical workflow risks losing checks or producing a conflict.

### Required canonical workflow contract

The integrated workflow must, at minimum:

1. Set up the declared supported Python version.
2. Compile all repository Python under `tools/` and `tests/`.
3. Run the repository self-audit if `tools/auren_repo_audit.py` is included.
4. Run the full unittest discovery suite.
5. Explicitly exercise the KB, both community connectors, candidate promotion, schema migration and adjudication consistency.
6. Keep CI permissions read-only unless a separately reviewed job demonstrably requires more.
7. Never use live community APIs in deterministic unit tests.

Do not replace repository-wide compilation with a list of only the currently known Python files.

## 3. Integration dependency map

This is a functional dependency map, not a claim that Git branch ancestry has been verified.

- #32 and #34 introduce candidate producers.
- #35 introduces the human-reviewed candidate-to-source promotion path and schema migration v4.
- The connectors contain optional behavior that marks previously promoted sources corrected when an upstream revision is detected, when the promotion table exists.
- Therefore, the complete revision-invalidation lifecycle requires the #35 schema and promotion implementation together with the relevant connector implementation.
- #29 is supporting repository-integrity tooling; it does not implement community learning.
- #30 and #31 are currently specifications/research fixtures, not runtime enforcement or a demonstrated learning engine.

## 4. Mandatory combined integration tests

| ID | Scenario | Required assertion |
|---|---|---|
| INT-001 | Fresh database initialization | schema initializes; integrity and foreign-key checks pass |
| INT-002 | Existing database upgrade | migrations apply once, in order, without losing existing records |
| INT-003 | GitHub candidate ingestion | bounded result, canonical URL, deduplication and PENDING state |
| INT-004 | Stack Exchange ingestion | bounded result, per-post license and attribution retained |
| INT-005 | Human promotion | explicit rationale required; accepted candidate creates provenance-linked source |
| INT-006 | Revision after promotion | changed upstream revision invalidates prior review and marks promoted source CORRECTED |
| INT-007 | License bypass attempt | candidate with missing or unsupported Stack Exchange license cannot be promoted |
| INT-008 | Repeated review | idempotent acceptance does not create duplicate source history |
| INT-009 | Adjudication consistency | claim, evidence, source and promotion state are read within the intended transaction boundary |
| INT-010 | Source retraction/unavailability | stale or invalid source cannot silently re-enter active adjudication |
| INT-011 | Workflow preservation | all required audit, compile and unit-test steps exist in the final combined workflow |
| INT-012 | Offline determinism | unit tests pass without credentials, paid services or live API calls |

## 5. Merge and release gates

A PR may be considered for merge only after:

- its exact head SHA is recorded;
- changed files and workflow effects are reviewed;
- schema compatibility is tested against both a fresh and an existing database;
- combined tests run on the actual proposed integration state;
- source licensing and upstream revision invalidation are checked;
- the resulting main commit is re-read and its CI is independently verified.

A successful individual PR workflow is not a substitute for these gates.

## 6. Explicit non-goals and safety boundaries

- No automatic truth promotion from votes, popularity, model confidence or answer acceptance.
- No automatic claim extraction or epistemic-status promotion is implied by source promotion.
- No unrestricted scraping, autonomous polling, paid API or credential expansion.
- No production deployment.
- No PR merge is authorized by this document.
- Do not claim AG has learned from a source until a downstream task demonstrates measurable, reproducible improvement.

## 7. Next execution sequence

1. Review this integration contract.
2. Produce one combined integration branch containing the selected PR changes, preserving the canonical workflow.
3. Run the complete offline suite and schema upgrade tests on that combined branch.
4. Run bounded live connector smoke tests only as a separately authorized operation, recording API limits and source terms.
5. Evaluate correction transfer and downstream task outcomes against a baseline.
6. Request human review before any merge.

## 8. Evidence limitations

The PR descriptions and workflow run conclusions were inspected through GitHub. This report does not claim that every workflow job log, every test assertion, every database migration path, or live API behavior was independently reproduced during this audit. Those remain explicit verification tasks.
