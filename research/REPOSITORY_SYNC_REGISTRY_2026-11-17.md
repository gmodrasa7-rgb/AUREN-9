# Cross-Repository Synchronization Registry
Date: 2026-11-18 (Asia/Seoul)
Status: INVENTORY SNAPSHOT / NOT A LIVE SYNC SERVICE
Parent proposal: `research/GLOBAL_RESEARCH_SYNC_STANDARD.md`
Review branch: `research/global-sync-governance-2026-11-17`

## Privacy correction
The repository owner changed AUREN-9 visibility to private. The connected GitHub account currently reports both `AUREN-9` and `AUREN` as private. This is a current metadata observation, not proof that previously public copies, forks, caches, or downloaded clones have been erased.

This registry intentionally omits the names and subject-level descriptions of private domain repositories. It records only aggregate inventory state and safe routing rules. No private source content, personal records, or attachments belong here.

## Operating rule
This registry is a routing and reconciliation index, not a replication store. Each domain repository remains authoritative for its own records. Cross-repository references do not grant permission to copy, export, or publish content.

## Repository inventory snapshot
The connected account inventory contained 18 repository entries in the prior inspection. The prior README pass reported 15 successful README retrievals, one README fetch returning NOT_FOUND, and two repositories with no README/content response. These are retrieval outcomes, not proof that an inaccessible repository is empty.

| Repository class | Recorded rule |
|---|---|
| AUREN engineering and governance | Keep implementation and operational metadata in private AUREN repositories |
| Core research repositories | Preserve domain-specific source authority, evidence lineage, and review state |
| Public research presentation | Publish only material explicitly reviewed and approved for public release |
| Restricted domain repositories | Keep repository names, content, and domain-specific labels out of this global registry |
| Placeholder or uninitialized repositories | Mark as unverified/empty only for the exact inspection date; recheck before relying on that state |

## Canonical routing
- Research hypotheses, evidence, experiments, decisions, and negative results remain in their owning domain repositories.
- Public-facing material is routed only to the designated public research presentation repository after explicit review.
- Cross-domain indexes store minimal opaque references and status metadata; they do not copy raw evidence or private conversations.
- Restricted personal or other sensitive records remain in their designated private repositories. Their names and subject labels are intentionally excluded from this registry.
- AUREN governance and synchronization implementation remain in the private AUREN-9 repository. The separate AUREN repository is not assumed to be a working database unless its contents are independently verified.

## Reconciliation state and limitations
- Prior inventory count: 18 repository entries.
- Prior README retrieval outcomes: 15 retrieved, 1 NOT_FOUND, 2 empty/no README response.
- The cause of the NOT_FOUND response was not determined.
- Full tree, branch, issue, PR, CI, commit-history, and secret scans were NOT performed across all repositories.
- Cross-repository writes or propagation were NOT performed.
- External-app synchronization was NOT verified.
- Real-time/background synchronization is NOT implemented by this registry.

## Required per-session reconciliation
1. Re-list repositories and verify visibility/default branch.
2. Fetch relevant canonical indexes and compare recorded commit identifiers.
3. Read relevant domain records before changing claims; never infer absence from a failed fetch.
4. Record new evidence in its domain source repository first.
5. Add only a minimal, privacy-reviewed cross-reference event to the global index.
6. Read back every written destination and record commit/blob identifiers.
7. Recheck dependent claims and open tasks when source conclusions change.
8. Leave inaccessible, ambiguous, sensitive, or failed destinations explicitly unresolved.

## Privacy and non-interference
- Do not replicate restricted personal records, credentials, raw attachments, or private dialogue into AUREN-9 public surfaces, public repositories, or external apps.
- Do not make repositories public, merge branches, delete or overwrite source evidence, or trigger paid services as part of routine synchronization.
- Do not treat an account-visible repository list as authorization to read or export every file.
- If a domain owner, canonical source, or data classification is unclear, HOLD and request review.

## Snapshot provenance
The aggregate counts originate from the partial connected-account inventory and README retrieval pass on 2026-11-17. Current AUREN/AUREN-9 visibility was rechecked on 2026-11-18. This is not a complete repository audit or historical exposure scan; refresh the snapshot before future writes.
