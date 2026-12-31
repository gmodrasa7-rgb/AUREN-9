# AUREN-9 Google Drive persistence bridge (Colab, phone-compatible)

## What this connects

- GitHub `main`: versioned source code and public research artifacts.
- Google Drive `My Drive/AUREN-9/snapshots/`: private, immutable SQLite backup generations.
- Google Colab `/content/auren-work/`: temporary working copy. SQLite is **never operated directly inside the mounted Drive folder**.
- AUREN SQLite: knowledge base + execution ledger. The existing SQLite Online Backup API wrapper is used for consistent snapshots.

This is a manual, user-authorized bridge. It does not create an always-on agent, background scheduler, or automatic ChatGPT memory sync. Colab virtual machines are temporary and may be deleted; Drive snapshots are the persistence layer.

## First run on Android

1. Open the notebook: [AUREN_Colab_Drive_Bridge.ipynb](../notebooks/AUREN_Colab_Drive_Bridge.ipynb) in Google Colab while signed into the Google account that owns the intended Drive.
2. Create an Ed25519 keypair on a trusted device with `tools/auren_backup.py keygen`. Keep the private key outside the repository and snapshot directory, and retain an offline protected copy.
3. Run the mount/clone cell and approve Google's Drive access prompt. Upload both PEM files into the temporary Colab runtime at `/content/auren-keys/`; do not upload them to the mounted Drive.
4. Run the restore/init cell. If no committed snapshot exists, the notebook stops by default. It initializes a new schema-v5 database only if you explicitly set `INITIALIZE_NEW_DATABASE=True` after confirming there is no existing database to import. It does not overwrite an existing DB.
5. Run AUREN commands in the work cell. Examples:
   - `!python /content/AUREN-9/tools/auren_kb.py check --db /content/auren-work/data/auren.sqlite`
   - `!python /content/AUREN-9/tools/auren_tasks.py list --db /content/auren-work/data/auren.sqlite` (if that subcommand exists in the checked-out CLI)
6. Run the backup cell before ending the session. It writes a new snapshot directory and a `COMMITTED.json` marker only after database integrity, manifest, SHA-256, and mounted-filesystem read-back checks pass.

## Snapshot and recovery rules

- Each backup is a new generation; existing snapshots are never overwritten.
- The commit marker is written last. Incomplete folders without it are ignored.
- Restore refuses to overwrite an existing working database.
- Restore verifies the newest committed snapshot and fails closed if it is damaged; it does not silently fall back to an older generation.
- Keep multiple generations. Do not delete old snapshots until a restore test of a newer generation succeeds.
- A mounted-Drive read-back is not an independent Google Drive API read-back. The result deliberately labels this scope. For stronger remote verification, use Drive API `files.get?alt=media` and compare SHA-256 after upload.

## Important limits

- Do not open or mutate the SQLite database directly under `/content/drive/MyDrive`. Work on Colab's local `/content` filesystem, then create a snapshot using `sqlite3.Connection.backup()`.
- Colab runtimes are temporary and time-limited. Run the final backup cell before closing the session.
- This bridge requires the user to sign into Google and grant Drive mount access. It does not use the ChatGPT Google Drive connector, which may be unavailable under administrator policy.
- The notebook does not upload family, health, financial, or other private records to GitHub. The SQLite backup stays in the user's Drive.
- No paid service is required by this bridge. Colab availability and quotas are controlled by Google.

## Recovery

Start a fresh Colab runtime, run the first two cells, and the restore cell will restore the newest committed snapshot into a new local workspace. Run `tools/auren_kb.py check` and `tools/ivs0r_audit.py` for the relevant task before continuing.

## Verification boundary

`BACKUP_READBACK_VERIFIED` means the file copied into the mounted Drive filesystem was re-read and checked for hash and SQLite integrity. It does **not** prove an independent API read from Google's storage service, nor does it prove the database contents are scientifically true. Do not treat a notebook session's existence as persistence; only a committed snapshot with a matching manifest qualifies.


## Mandatory signature requirements

The Colab bridge now requires both key paths for backup and the trusted public-key path for restore. Each snapshot stores the detached manifest signature alongside the SQLite file and manifest. The commit marker records the signature hash, and restore checks all three files before invoking the backup verifier. Older unsigned snapshots are intentionally rejected by the new restore path; retain them separately until a verified signed generation exists.

The private key is uploaded only to the temporary Colab runtime for the active session. The notebook does not create or persist the private key in Drive. Keep an offline protected copy. A lost private key prevents signing new snapshots; the public key is sufficient to verify existing signed snapshots.
