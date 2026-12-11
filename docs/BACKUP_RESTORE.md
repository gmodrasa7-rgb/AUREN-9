# AUREN SQLite Backup and Restore

The backup utility creates a consistent SQLite snapshot with SQLite's Online Backup API. Do not copy a live database file directly: a database in WAL mode may have committed data in its WAL sidecar.

## Create a backup

```bash
python tools/auren_backup.py backup --db PATH_TO_AUREN_DB --out PATH_TO_BACKUP.sqlite
```

The backup database is flushed before atomic publication; the containing directory is flushed where the platform supports it. The manifest is published atomically and the verifier rejects incomplete backup/manifest pairs.

The command creates two files:

- `PATH_TO_BACKUP.sqlite`: consistent database snapshot
- `PATH_TO_BACKUP.sqlite.manifest.json`: format version, creation time, file size, SHA-256, SQLite integrity results, foreign-key results, and schema-history status

Both files are required for verification and restore. Keep them together.

## Verify a backup

```bash
python tools/auren_backup.py verify --backup PATH_TO_BACKUP.sqlite
```

Verification checks the manifest format, file size, SHA-256, SQLite `integrity_check`, `foreign_key_check`, and recorded schema history.

A legacy SQLite database without an AUREN migration ledger can still be backed up. Its manifest records `schema_history.status = UNVERSIONED`. If a migration ledger exists but conflicts with the supported AUREN history, backup verification fails closed.

## Restore to a new path

```bash
python tools/auren_backup.py restore --backup PATH_TO_BACKUP.sqlite --to PATH_TO_RESTORED.sqlite
```

Restore verifies the backup first, restores through SQLite's backup API, checks the restored database, and compares its SHA-256 with the verified backup. It refuses to overwrite an existing destination. Restore to a new path, stop applications using the database, then perform any application-specific cutover separately.

## Operational and security rules

- Keep backups and manifests in the same protected location.
- Do not commit database backups, manifests containing operational metadata, personal data, credentials, or tokens to a public repository.
- The backup utility does not encrypt backup files. Use encrypted storage or an encrypted backup destination and protect access to both files.
- Test restore periodically on a separate path; a successful backup alone does not prove the recovery process works.
- Keep multiple generations and at least one copy independent of the primary device.
- These commands do not configure cloud synchronization, remote transport, automatic scheduling, or production database cutover.
