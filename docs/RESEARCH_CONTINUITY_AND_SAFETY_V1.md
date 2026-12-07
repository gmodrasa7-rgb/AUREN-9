# Research Continuity & Safety v1 — Design Specification

Status: PROPOSAL / NOT IMPLEMENTED
Date: 2026-12-07
Target: AUREN-9 schema v3, with compatibility requirements for future schema v4.
Branch: research/continuity-safety-v1-20261207

## 1. Purpose and non-goals

Protect the researcher's safety, autonomy, privacy, and ability to stop; preserve research artifacts so work can be resumed or independently reproduced.

This specification does not assert that the researcher is being targeted. It does not predict physical harm, identify alleged adversaries, conduct surveillance, or authorize autonomous external action. Research continuity must never require personal sacrifice or override the researcher's consent.

## 2. Evidence and decision boundaries

Keep these states distinct:
- OBSERVED: directly recorded event or artifact.
- CONFIRMED: independently checked within a stated scope.
- INFERRED: conclusion supported by observations, with reasoning recorded.
- HYPOTHESIS: testable proposal.
- UNVERIFIED: not yet checked.
- REFUTED / SUPERSEDED: retain the original record and link the reason.

For personal-safety reports, record only concrete, user-provided events and preserve original evidence where lawful. Separate:
1) general concern,
2) documented harassment/account compromise,
3) direct or imminent physical threat.

Do not infer a threat from controversial research, disagreement, criticism, or a single ambiguous event. For immediate danger, prioritize a safe location and local emergency services.

## 3. Backup and recovery design

Use at least two independently accessible copies:
- canonical research data and documentation in the user's chosen Drive location;
- source code and version history in GitHub;
- optional encrypted offline export when available.

A Git mirror is a source-code/history backup, not a backup of the live SQLite database or Drive content. Include Git LFS objects when used.

Each backup run must produce a manifest containing:
- run_id, UTC timestamp, source identifier and source revision;
- relative path, byte length, SHA-256 for every included file;
- database schema version and SQLite integrity_check result;
- tool/runtime version and backup method;
- completion state and errors.

Never mark a backup as VERIFIED solely because upload succeeded. Verify by downloading/copying it to a separate restore location, checking file counts, byte lengths, SHA-256 hashes, and SQLite integrity_check. Run a documented restore test before declaring recovery readiness.

Do not store credentials, access tokens, private keys, or unredacted family/health/financial records in a public repository. Encrypt sensitive exports and keep keys separately.

## 4. Recovery objectives

Set explicit targets only after measuring the actual workflow:
- RPO (maximum acceptable data loss): user-defined.
- RTO (maximum acceptable time to restore): user-defined.
- Backup frequency: based on observed change rate and available connectivity.
- Retention: versioned and periodically reviewed.

Do not invent numerical RPO/RTO values. Keep one known-good backup protected from routine overwrite.

## 5. Research provenance and reproducibility

Every research artifact should record:
- stable artifact ID and version/commit;
- source URI, access date, publication date where available, content hash where lawful;
- claim-to-evidence relation: SUPPORTS / CONTRADICTS / QUALIFIES;
- method, assumptions, limitations, execution environment and result;
- reviewer, decision, and timestamp.

AUREN's existing adjudication is evidence-count triage only. It is not source-independence analysis, NLI, scientific quality assessment, or a truth probability. Do not promote a claim based on vote counting. Preserve INSUFFICIENT, MIXED, and negative results.

## 6. Access and account security

Recommended controls:
- unique long passwords stored in a password manager;
- phishing-resistant FIDO/WebAuthn/passkeys where supported; authenticator-app MFA otherwise;
- recovery codes stored offline and separately;
- review GitHub collaborators, OAuth grants, deploy keys, personal access tokens, and active sessions;
- enable available secret scanning/push protection and repository security policy;
- never paste credentials into chat, issues, commits, or logs.

These are user-operated settings; this specification does not claim they have been enabled.

## 7. Human approval and autonomy boundaries

Require explicit user approval before:
- public release of personal or sensitive data;
- sending research data to external services;
- changing repository visibility, collaborators, secrets, or access permissions;
- deleting or overwriting canonical records;
- merging into main or changing a canonical research conclusion;
- paid services or actions that incur cost.

Automation may discover, hash, validate, classify, and prepare proposals. It must not autonomously publish, delete, merge, or promote claims.

## 8. Acceptance tests (must be executed)

A release is not complete until all applicable tests pass and evidence is attached:
1. Backup manifest is generated deterministically.
2. SHA-256 is independently recomputed after transfer.
3. A deliberately altered backup is detected.
4. Missing/truncated files cause verification failure.
5. SQLite integrity_check passes on restored database.
6. Restore from a clean location succeeds without access to the original working copy.
7. A backup failure is recorded as FAILED/INCOMPLETE, never VERIFIED.
8. Sensitive-value scan finds no credentials or prohibited personal data in the export.
9. Existing v3 database and historical records remain unchanged by backup tooling.
10. Manual recovery instructions are sufficient for a user without programming expertise.

Record each test as PASS, FAIL, NOT_RUN, or INDETERMINATE with evidence. Do not convert NOT_RUN into PASS.

## 9. Current implementation boundary

As of this specification:
- AUREN README describes SQLite schema v3, local CLI, FTS5, metadata discovery, and GitHub Actions CI.
- The database is local to the machine running the CLI; GitHub does not host or synchronize the live database.
- Discovery is metadata-only and candidates remain PENDING pending review.
- Adjudication is transparent evidence-count triage and does not change claim status automatically.
- Hosted synchronization, scheduled discovery, LLM claim extraction, MCP integration, and automatic ChatGPT memory synchronization are not implemented.

This document is a design proposal. No backup, restore test, security-setting change, or application-code change is implied by its presence.
