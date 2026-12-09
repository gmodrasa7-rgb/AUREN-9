# Selective ChatGPT export import into AUREN

## Why this exists

The ChatGPT consumer account does not expose a direct automatic conversation-to-AUREN sync through the connected Google Drive app in the current workspace. The Google Drive app is currently disabled by administrator policy. OpenAI's supported consumer path is a user-requested data export.

This importer is an offline, local step after the user downloads the export. It does not connect to ChatGPT, read account credentials, or send data to a network service.

## User-controlled flow

1. In ChatGPT, open Settings → Data Controls → Export Data and request an export.
2. Download the ZIP from the notification when ready. Keep the ZIP private; it contains sensitive account and conversation data.
3. Extract `conversations.json` into the private Colab workspace or a private Drive-backed staging area. Never commit the ZIP or JSON to GitHub.
4. Run the importer without an allowlist first to preview conversation IDs and titles:
   ```bash
   python tools/import_chatgpt_export.py --conversations /private/path/conversations.json
   ```
5. Create a local JSON file containing only the exact conversation IDs approved for import, for example:
   ```json
   ["conversation-id-1", "conversation-id-2"]
   ```
6. Preview the allowlist selection:
   ```bash
   python tools/import_chatgpt_export.py --conversations /private/path/conversations.json --allowlist /private/path/allowlist.json
   ```
7. Import only after reviewing the selected IDs, titles, character counts, and parse errors:
   ```bash
   python tools/import_chatgpt_export.py --conversations /private/path/conversations.json --allowlist /private/path/allowlist.json --db /content/auren-work/data/auren.sqlite --apply
   ```
8. Run AUREN integrity check and then the Drive API backup cell.

## Safety and fidelity

- Import requires both an exact ID allowlist and the explicit `--apply` flag. `--apply` without an allowlist is rejected.
- Preview does not write to the database.
- The importer follows the export's `current_node` parent chain where available, so abandoned alternate assistant branches are not treated as the active transcript. If `current_node` is absent, it labels the import `FULL_MAPPING_FALLBACK`.
- Only user and assistant text parts are imported. Tool messages, binary attachments, images, audio, and other non-text payloads are not imported.
- Each conversation version is content-hash-addressed. Repeating the same import is idempotent; a changed export creates a distinct source record instead of silently overwriting the prior one.
- Imported records are tagged `chatgpt_export_private` and `PRIVATE_USER_EXPORT`; keep the AUREN database and its Drive snapshots private.
- This is not automatic synchronization, not a complete export-format compatibility guarantee, and not proof that the imported conversation is correct or complete. Inspect parse errors and missing allowlisted IDs.

## Official export limits

OpenAI's export notification may take up to seven days; the download link expires 24 hours after it is issued. The ZIP includes conversations in JSON format and other account data. The user should verify the expected conversations are present before deleting or changing any source chats.
