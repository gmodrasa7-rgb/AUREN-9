# AUREN-9 Google Drive API bridge v2

## Purpose

This bridge adds an independent Google Drive API verification path alongside the mounted-filesystem bridge v1.

- v1: writes through `/content/drive` and verifies by reading the mounted filesystem again.
- v2: uploads with Drive API v3 resumable media upload, downloads the exact uploaded file through `files.get?alt=media`, and compares SHA-256. It then runs the existing SQLite backup verifier against the downloaded bytes.
- GitHub contains source code and public research only. The SQLite database remains in the user's private Drive.
- The API bridge uses the `drive.file` OAuth scope and creates an app-managed folder tree named `AUREN-9-API/snapshots`. It does not search or assume access to the older v1 mounted folder.

## Android / Colab use

1. Open the API bridge notebook: [AUREN_Colab_Drive_API_Bridge.ipynb](../notebooks/AUREN_Colab_Drive_API_Bridge.ipynb).
2. Sign into the Google account that should own the private AUREN database.
3. Run the cells in order. Colab will request user authorization; do not paste OAuth tokens, cookies, or credential JSON into chat or GitHub.
4. If an existing AUREN database is already available in the Colab workspace, restore/import it before using the API bridge. The notebook deliberately does not initialize an empty database automatically.
5. Run the backup cell before ending the Colab session. A successful backup reports `DRIVE_API_BACKUP_REMOTE_READBACK_VERIFIED`.

## Snapshot protocol

Each generation is stored under `AUREN-9-API/snapshots/<snapshot-id>/` and contains:

- `auren.sqlite`
- `auren.sqlite.manifest.json`
- `COMMITTED.json`

The bridge:

1. Creates a consistent SQLite backup using the existing `auren_backup.py` wrapper.
2. Uploads the database and manifest with Drive API resumable uploads.
3. Downloads each uploaded object by its Drive file ID through the Drive API, streaming large database files to disk in chunks rather than buffering the whole database in RAM.
4. Compares local and remote SHA-256 hashes.
5. Runs the SQLite backup verifier on the bytes downloaded from Drive.
6. Uploads `COMMITTED.json` last and independently downloads and compares it.

The commit marker records Drive file IDs and hashes. Restore refuses to overwrite an existing local database, refuses a damaged latest committed generation, and does not silently fall back to an older generation.

## Migration from v1

The v1 and v2 folders are separate. The `drive.file` scope intentionally does not assume broad access to arbitrary pre-existing Drive files. If the only current database exists in a v1 snapshot, restore that snapshot using the v1 workflow first, then run the v2 backup command against the restored local database. Do not initialize a blank database over an existing dataset.

## Limits and verification boundary

- A successful API read-back verifies the bytes returned by Drive API for the uploaded file IDs. It does not prove future availability, independent account ownership, or scientific correctness of database contents.
- Google Colab is an ephemeral execution environment. Drive is persistence; Colab is not an always-on host.
- This is a manual session workflow. It does not synchronize ChatGPT conversations, private IVS-0R state, or Project Intersection local-only data automatically.
- OAuth consent and the first backup still require the user to sign in and approve access in Colab.
- The current API upload loop retries bounded transient HTTP failures but does not persist resumable session URLs across Colab runtime restarts. If the runtime dies mid-upload, the incomplete generation has no commit marker and restore ignores it.
- Keep v1 snapshots until a v2 restore test has succeeded. Do not delete prior generations based only on an upload success message.
