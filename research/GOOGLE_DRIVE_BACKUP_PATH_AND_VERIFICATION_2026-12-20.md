# Google Drive Backup Path and Verification Record

**Date:** 2026-12-20  
**Status:** TOOLING PREPARED / DRIVE BACKUP NOT YET EXECUTED  
**Related protocol:** `research/LIVING_RESEARCH_CONTINUITY_AND_EVIDENCE_SURVEILLANCE_v1_0_2026-12-20.md`

## 1. Problem

The research continuity protocol requires an independent backup separate from GitHub. The preferred destination is Google Drive. The connected Google Drive plugin was discovered in ChatGPT's plugin directory as installed but `DISABLED_BY_ADMIN` with `installation_policy=NOT_AVAILABLE`. Therefore no Google Drive connector actions are currently available in this session. This is a confirmed connector-state blocker, not evidence that the user's Drive account is unavailable.

## 2. Verified alternative route

Google Colab officially supports mounting Google Drive in a notebook runtime with:

```python
from google.colab import drive
drive.mount('/content/drive')
```

Colab documentation confirms that notebooks may be stored in Drive or loaded from GitHub and that mounting Drive grants notebook code access to the user's Drive. The user must explicitly authorize the mount.

GitHub REST supports ZIP repository archives. Public repositories can be downloaded without authentication. Private repositories require a fine-grained token with repository `Contents: read`. The archive endpoint returns a temporary redirect for download; the redirect target must not be logged or persisted.

## 3. Prepared artifact

A one-click-oriented Colab notebook was generated and syntax/JSON-structure checked:

- ChatGPT Library path: `/AUREN/AUREN_Google_Drive_Backup.ipynb`
- File size: 9,546 bytes
- Notebook format: nbformat 4.5
- Code cells: Python compilation passed
- Targets: `gmodrasa7-rgb/AUREN-9`, `gmodrasa7-rgb/AUREN-All`, `gmodrasa7-rgb/rgbm-lab-improvements`, `gmodrasa7-rgb/project-intersection-public`
- Destination: `MyDrive/AUREN_Backups/YYYY-MM-DD/`
- Verification: ZIP CRC check, SHA-256, Drive write/read-back hash comparison, append-only run manifest.
- Private repository authentication: user-entered fine-grained GitHub token, selected repositories only, `Contents: read-only`; token is not written to notebook, logs, or backup artifacts.
- Idempotency: same commit + same hash is skipped; conflicting same-name file fails closed; no backup deletion or overwrite.

## 4. Important limitations

- This is a repository snapshot, not a full Git mirror. ZIP archives do not preserve commit history, PRs, Issues, Actions logs, or branch refs.
- A manual Colab run is not a scheduled or always-on backup service. Free Colab runtime scheduling and persistence are not assumed.
- The notebook has been generated, structurally validated, and saved to ChatGPT Library. It has **not** been run against the user's Google Drive. No Drive backup is claimed complete.
- A GitHub fine-grained token is needed for private repositories. It must be limited to the exact repositories and `Contents: read`; never request write permissions.
- The Drive mount grants notebook code access to the user's Drive. The notebook must be reviewed before execution and only trusted code should be run.

## 5. IVS-0R status

| Gate | Status | Evidence |
|---|---|---|
| G0 Recovery | PASS | Existing continuity protocol and blocker state reviewed |
| G1 Search integrity | PARTIAL | Official Colab and GitHub REST documentation searched; no full systematic database search |
| G2 Evidence integrity | PASS | Official Google Colab and GitHub documentation identified |
| G3 Adversarial review | PARTIAL | Token exposure, redirect leakage, overwrite collision, ZIP corruption, private access failure considered |
| G4 Lineage integrity | PASS | This record links to the continuity protocol and source documentation |
| G5 Reproducibility | PARTIAL | Notebook structure and Python syntax checked; no live Colab runtime test |
| G6 External persistence | PASS for ChatGPT Library artifact only; INDETERMINATE for Google Drive | Library listing confirms artifact exists; Drive has not been mounted or read back |

## 6. Sources

1. Google Colab FAQ: https://research.google.com/colaboratory/faq.html
2. Google Colab I/O notebook: https://colab.research.google.com/notebooks/io.ipynb
3. GitHub REST repository archive endpoint: https://docs.github.com/en/rest/repos/contents#download-a-repository-archive-zip
4. GitHub fine-grained token permissions: https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens

## 7. Next actions

1. User opens the saved notebook in Colab and authorizes Google Drive mount.
2. If private repositories are included, user creates a short-lived fine-grained PAT limited to selected repositories and `Contents: read`.
3. Run the notebook and inspect each repository's result status and the manifest.
4. Independently verify that the generated ZIPs and manifest are visible in Drive and that the read-back SHA-256 matches.
5. Only after successful live execution, update this record to `DRIVE_BACKUP_VERIFIED` with date, commit SHAs, file hashes, and the exact verification evidence.
6. Design a separate full-history backup if preservation of Git history, PRs, Issues, and workflow evidence is required. Do not mislabel ZIP snapshots as full backups.


## Scope correction — canonical Project Intersection mirror

The first notebook draft listed `project-intersection-public` but omitted the separately tracked `rgbm-lab` repository named in the user's canonical research map. Notebook v2 adds `gmodrasa7-rgb/rgbm-lab` as an additional target while retaining `project-intersection-public`; both are attempted independently and access failures are reported separately. The corrected notebook is stored at `/AUREN/AUREN_Google_Drive_Backup_v2.ipynb` in ChatGPT Library (9,577 bytes; read-back verified). The earlier notebook remains an obsolete draft and should not be used.
