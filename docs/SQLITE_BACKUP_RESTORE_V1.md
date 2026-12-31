# AUREN SQLite Backup & Restore v1

Status: IMPLEMENTED ON FEATURE BRANCH; NOT MERGED
Date: 2026-12-07

## Scope

`tools/auren_backup.py` creates a consistent SQLite snapshot using Python's SQLite online backup interface, writes a detached JSON manifest, verifies the backup, and restores only into a new destination path.

It does not connect to Google Drive, GitHub storage, a phone's local application storage, or an existing user database automatically. It does not encrypt data. Do not upload a sensitive database or manifest to an external service until the user has selected an approved encrypted storage path and key-management method.

## Commands

From the AUREN-9 repository root, with Python 3.10+:

```bash
python tools/auren_backup.py backup --db data/auren.sqlite --out backups/auren-20261207.sqlite --private-key /secure/auren-backup-ed25519-private.pem
python tools/auren_backup.py verify --backup backups/auren-20261207.sqlite --public-key /secure/auren-backup-ed25519-public.pem
python tools/auren_backup.py restore --backup backups/auren-20261207.sqlite --to recovery/auren-restored.sqlite --public-key /secure/auren-backup-ed25519-public.pem
```

The backup command also creates:

`backups/auren-20261207.sqlite.manifest.json`

The restore command refuses to overwrite an existing target. The backup command refuses to overwrite an existing backup or manifest. Select a new filename for each backup.

## Validation performed by the utility

- SQLite online backup API, not a raw copy of a potentially active database file.
- SHA-256 and byte-length comparison against the detached manifest.
- SQLite `PRAGMA integrity_check`.
- SQLite `PRAGMA foreign_key_check`.
- Schema `user_version` consistency with the manifest.
- Restore to a temporary file, validation, then no-overwrite placement at the target.

The JSON manifest is authenticated with a mandatory detached Ed25519 signature for the supported CLI backup, verify, and restore workflow. A backup without a valid signature cannot be verified or restored. The signature protects the manifest bytes; the manifest in turn binds the backup filename, byte length, and SHA-256. Keep the private key outside the repository and backup destination. The public key may be distributed separately. A party able to replace the database, manifest, signature, and trusted public key can still defeat verification, so pin the trusted public key through an independent channel. This feature does not encrypt the database.

The backup database and its detached manifest are two filesystem entries, so no ordinary filesystem operation can publish both as one atomic transaction. If manifest publication fails during normal execution, the utility attempts to remove the newly published backup file. A sudden process termination or power loss in the short interval between publishing the database and publishing the manifest can still leave an orphan database file. The verifier rejects that incomplete pair because the manifest is absent. Quarantine the orphan under a different name before retrying; do not treat it as a verified backup.

## Test coverage

`tests/test_backup.py` covers:
- backup, verification, restoration, and reading restored data;
- tampered backup detection;
- missing manifest detection;
- refusal to overwrite existing backup and restore files.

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
- The Python API now requires an explicit trusted public key for verify and restore; the CLI requires a private key for backup and a public key for verify/restore.
- GitHub Actions artifacts are temporary execution outputs, not canonical storage. The current community-discovery workflow retains its artifact for 14 days.
- The feature branch now pins checkout, setup-python, and upload-artifact to full commit SHAs verified against their upstream release tags. The main branch remains unchanged until review and merge.
- Main branch is unchanged until review and explicit merge approval.


## Ed25519 detached manifest signatures

Install the declared dependency:

```bash
python -m pip install -r requirements.txt
```

Create keys in a directory outside the repository and outside the backup destination:

```bash
python tools/auren_backup.py keygen --private-key /secure/auren-backup-ed25519-private.pem --public-key /secure/auren-backup-ed25519-public.pem
```

The utility refuses to overwrite existing keys. On POSIX systems it writes the private key with mode 0600. The generated private key is unencrypted PEM; protect it with OS-level disk encryption, access controls, and an independently secured offline copy. Do not commit it, upload it with backups, or place it in GitHub Actions artifacts.

Sign and verify the detached manifest:

```bash
python tools/auren_backup.py verify-signature --manifest backups/auren-20261207.sqlite.manifest.json --public-key /secure/auren-backup-ed25519-public.pem
```

The default detached signature path is `<manifest>.sig`. Signing and key generation refuse to overwrite existing files. Signature verification authenticates the exact manifest bytes; backup verification separately checks the database hash and SQLite integrity. Both checks are required. Keep the trusted public key fingerprint in a separate, independently controlled record.

A key rotation must publish and independently verify the new public-key fingerprint before signing new backups. Retain old public keys for as long as backups signed by them must remain verifiable. No key escrow or automated rotation is implemented.


## Mandatory signature enforcement update (2026-12-22)

- The CLI backup command now requires `--private-key` and signs the manifest immediately after backup creation.
- The CLI verify and restore commands require `--public-key`.
- The Python `verify_backup` and `restore_backup` APIs reject calls without an explicit trusted public key.
- Signature verification occurs before manifest metadata and database hash checks. Unsigned, altered, or wrong-key backups are rejected.
- The detached signature remains a separate file at `<manifest>.sig`; protect and retain it with the backup, but store the trusted public-key fingerprint independently.
- This repository change does not execute against the user's live database and does not establish operational recoverability.


PR #145 validation status is tracked by its GitHub Actions test run; a passing repository test suite is not a substitute for a signed backup and restore trial against the actual production database.
