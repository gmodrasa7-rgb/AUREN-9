# Cross-Repository Synchronization Registry
Date: 2026-11-17 (Asia/Seoul)
Status: INVENTORY SNAPSHOT / NOT A LIVE SYNC SERVICE
Parent proposal: `research/GLOBAL_RESEARCH_SYNC_STANDARD.md`
Review branch: `research/global-sync-governance-2026-11-17`

## Operating rule
This registry contains repository metadata and routing boundaries only. It does not replicate source files, personal records, medical data, financial records, child records, private dialogue, credentials, or raw attachments. Each repository remains the authority for its own domain. Cross-repository links are references, not permission to copy.

## Repository inventory observed through the connected GitHub account
The inventory below is a point-in-time observation of repositories visible to the connected account. Visibility and existence must be rechecked before any future write. A README fetch is not a full repository audit.

| Repository | Visibility observed | Role / boundary | README status in this pass |
|---|---|---|---|
| `rgbm-lab` | private | Core Project Intersection / RGBM research; research claims and core evidence | Retrieved |
| `rgbm-lab-improvements` | private | Project OCP / organic-body research | Retrieved |
| `project-intersection-public` | public | Public research presentation and evidence boundary; publish only explicitly approved public material | Retrieved |
| `P-CHRONICLE` | private | Dialogue/source archive and provenance; do not export private dialogue into public or general indexes | Retrieved |
| `PI-DLMS` | private | Derivative research lineage, lifecycle and prioritization | Retrieved |
| `funding` | private | Grants/funding operations; never treat funding outcomes as validation of research claims | Retrieved |
| `Hyundai-` | private | Listed-equity, market and portfolio research; preserve forecast freeze and evidence boundaries | Retrieved |
| `Foods` | private | Household nutrition/food evidence; health-related data stays isolated | Retrieved |
| `father-s-health-diet` | private | Father's health/diet records; sensitive health data, no cross-repository replication | Retrieved |
| `father-medicine` | private | Medication reference and caregiver records; sensitive health data, no cross-repository replication | Retrieved |
| `Si-woo-adhd` | private | Child-related records; highly sensitive, no cross-repository replication | Repository listed; README fetch returned NOT_FOUND |
| `Life` | private | Personal survival, family, health and financial continuity; highly sensitive, no cross-repository replication | Retrieved |
| `Profile` | private | Private researcher profile and sensitive personal context; no cross-repository replication | Retrieved |
| `Coer` | private | Personal chief-of-staff operational summaries; not the research evidence authority | Retrieved |
| `Yo` | private | Employment/training/caregiving records; personal and potentially sensitive | Retrieved |
| `AUREN` | private | Intended AUREN project repository; empty at time of fetch (no README/content returned) | Empty repository response |
| `AUREN-9` | private | AUREN-9 research knowledge system and governance implementation | Retrieved |
| `-` | private | Placeholder repository; empty / no content | Empty repository metadata (size 0) |

## Canonical routing
- Research hypotheses, evidence, experiments and negative results: domain research repository; Project Intersection core claims route to `rgbm-lab`, OCP claims to `rgbm-lab-improvements`, derivative lifecycle to `PI-DLMS`.
- Public-facing approved research only: `project-intersection-public`; never auto-publish private evidence or personal records.
- Dialogue provenance: `P-CHRONICLE`; cite selected source events into research without copying full private dialogue.
- Funding and market decisions: `funding` and `Hyundai-` respectively; do not mix their outcomes into research claim validation.
- Personal, family, health, nutrition, child, employment and operational records: retain in their designated private repositories; global registry stores only repository-level routing metadata.
- AUREN governance and synchronization implementation: `AUREN-9`; intended `AUREN` repository remains empty and is not treated as a working database.

## Reconciliation state
- Inventory observed: 18 repository entries from the connected account (including the empty placeholder).
- README content retrieved: 15 repositories.
- README fetch NOT_FOUND: 1 (`Si-woo-adhd`); cause not determined.
- Empty/no README content: 2 (`AUREN`, `-`).
- Full tree, branch, issue, PR, CI, commit-history and secret scans: NOT PERFORMED for all repositories.
- Cross-repository writes or propagation: NOT PERFORMED.
- External-app synchronization: NOT VERIFIED.
- Real-time/background sync: NOT IMPLEMENTED.

## Required per-session reconciliation
1. Re-list repositories and verify visibility/default branch.
2. Fetch each relevant canonical index/README and compare recorded commit SHAs.
3. Read relevant domain records before changing claims; never infer absence from a failed fetch.
4. Record new evidence in its domain source repository first.
5. Add a minimal cross-reference event to the AUREN ledger/registry only when safe and useful.
6. Read back every written destination and record commit/blob SHA.
7. Recheck dependent claims and open tasks when source conclusions change.
8. Leave inaccessible, ambiguous, sensitive, or failed destinations explicitly unresolved.

## Privacy and non-interference
- Do not replicate private personal/medical/child/financial/dialogue records into AUREN-9, public repositories, or external apps.
- Do not make repositories public, merge branches, delete/overwrite historical evidence, or trigger paid services as part of routine synchronization.
- Do not treat an account-visible repository list as authorization to read or export every file.
- If a domain owner, canonical source, or data classification is unclear, HOLD and request review.

## Snapshot provenance
Observed via connected GitHub repository listing and README fetches on 2026-11-17. This is a partial inventory, not a complete tree audit. The current GitHub commit is the durable record of this snapshot; the registry must be refreshed rather than assumed current.
