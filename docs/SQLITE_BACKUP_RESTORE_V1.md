# AUREN SQLite Backup & Restore v1

Status: IMPLEMENTED ON FEATURE BRANCH; NOT MERGED
Date: 2026-12-07

## Scope

`tools/auren_backup.py` creates a consistent SQLite snapshot using Python's SQLite online backup interface, writes a detached JSON manifest, verifies the backup, and restores only into a new destination path.

It does not connect to Google Drive, GitHub storage, a phone's local application storage, or an existing user database automatically. It does not encrypt data. Do not upload a sensitive database or manifest to an external service until the user has selected an approved encrypted storage path and key-management method.

## Commands

From the AUREN-9 repository root, with Python 3.10+:

```bash
python tools/auren_backup.py backup --db data/auren.sqlite --out backups/auren-20261207.sqlite
python tools/auren_backup.py verify --backup backups/auren-20261207.sqlite
python tools/auren_backup.py restore --backup backups/auren-20261207.sqlite --to recovery/auren-restored.sqlite
```

The backup command also creates:

`backups/auren-20261207.sqlite.manifest.json`

The restore command refuses to overwrite an existing target. The backup command refuses to overwrite an existing backup or manifest. Select a new filename for each backup.

## Validation performed by the utility

- SQLite online backup API, not a raw copy of a potentially active database file.
- SHA-256 and byte-length comparison against the detached manifest.
- SQLite `PRAGMA integrity_check`.
- SQLite `PRAGMA foreign_key_check`.
- AUREN schema version is the maximum `schema_migrations.version` when that table exists; generic SQLite databases fall back to `PRAGMA user_version`.
- Manifest v2 records `schema_version`, `sqlite_user_version`, and `schema_migrations_present` separately. Legacy v1 manifests remain verifiable using their original `user_version` interpretation.
- Restore to a temporary file, validation, then no-overwrite placement at the target.

The manifest is not cryptographically signed. A party able to replace both the database and manifest could replace the recorded hash too. Store a copy of the manifest independently from the backup, and use encrypted storage plus separately protected credentials for sensitive data.

The backup database and its detached manifest are two filesystem entries, so no ordinary filesystem operation can publish both as one atomic transaction. If manifest publication fails during normal execution, the utility attempts to remove the newly published backup file. A sudden process termination or power loss in the short interval between publishing the database and publishing the manifest can still leave an orphan database file. The verifier rejects that incomplete pair because the manifest is absent. Quarantine the orphan under a different name before retrying; do not treat it as a verified backup.

## Test coverage

`tests/test_backup.py` covers:
- backup, verification, restoration, and reading restored data;
- tampered backup detection;
- missing manifest detection;
- refusal to overwrite existing backup and restore files;
- maximum AUREN migration-version recording separately from SQLite `user_version`;
- backward verification of legacy v1 manifests.

GitHub Actions run: see PR #59. Passing CI validates the repository tests on the runner, not the user's own database or device.

## Operational safety

1. Keep the source database unchanged.
2. Create a new backup file; never use the source path as output.
3. Keep the manifest separately.
4. Verify the backup before relying on it.
5. Restore to a new path and inspect the restored DB.
6. Only then consider the backup recoverable.
7. Encrypt before transferring sensitive research or personal data to cloud storage; keep decryption keys separate.
8. Retain at least one independent copy outside the primary account. Define retention and recovery-point objectives based on actual needs, not guesses.

## Known limitations / next work

- No automatic scheduled backup is enabled.
- No Google Drive integration or account authorization is implemented.
- No encryption or key-management is implemented.
- No automatic connection to a user's current live database is implemented.
- No backup has been run against the user's actual database.
- GitHub Actions artifacts are temporary execution outputs, not canonical storage. The current community-discovery workflow retains its artifact for 14 days.
- The feature branch now pins checkout, setup-python, and upload-artifact to full commit SHAs verified against their upstream release tags. The main branch remains unchanged until review and merge.
- Main branch is unchanged until review and explicit merge approval.
