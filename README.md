# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed for long-running work across conversations and tools.

## Implemented
- SQLite schema v5 (v3 knowledge base + v4/v5 execution ledger): provenance, claims, evidence, five memory classes, source discovery, adjudication, and a separate execution ledger.
- Local Python CLIs: knowledge-base operations, bounded source discovery, backup/restore verification, and evidence-gated task lifecycle.
- Execution ledger: idempotent task creation, explicit state transitions, append-only event history, SHA-256 receipts, and evidence gates.
- GitHub Actions CI for unit tests and Python compilation.

## Not implemented
- Hosted or synchronized database.
- Scheduled recurring discovery.
- Automatic GPT/LLM claim extraction or semantic/NLI verification.
- MCP integration or automatic ChatGPT memory synchronization.
- Always-running autonomous agent or automatic repair of external systems.

## Google Drive persistence (phone-compatible)

- v1 mounted-filesystem workflow: [Colab notebook](notebooks/AUREN_Colab_Drive_Bridge.ipynb) and [protocol](docs/GOOGLE_DRIVE_COLAB_CONNECTION_v1.md).
- v2 independent Drive API verification: [Colab notebook](notebooks/AUREN_Colab_Drive_API_Bridge.ipynb) and [protocol](docs/GOOGLE_DRIVE_API_BRIDGE_v2.md).
- v2 uses resumable Drive API uploads, downloads the uploaded file IDs through the API, compares SHA-256, and verifies the downloaded SQLite snapshot before writing the commit marker.
- v1 and v2 use separate Drive folders. Keep v1 generations until a v2 restore has been tested. The database remains private in the user's Drive; GitHub stores source code and public research only.
- Both workflows are manual Colab sessions, not always-on agents or automatic ChatGPT memory synchronization.
- For user-requested ChatGPT data exports, [selective offline import](docs/CHATGPT_EXPORT_IMPORT_v1.md) is available; it requires an explicit conversation-ID allowlist and `--apply`.

## Quick start
```bash
python tools/auren_kb.py init
python tools/auren_tasks.py init
python tools/auren_tasks.py create --objective "Example research task" --implementer-id "implementer-agent-1" --idempotency-key "example-001" --repo "owner/repo" --base-ref main --acceptance-json '["criterion 1"]'
python tools/auren_discovery.py discover --query "agent memory" --provider all --limit 10
python tools/auren_discovery.py list --status PENDING
python tools/auren_kb.py search --query "memory"
python -m unittest discover -s tests -v
```

For task transitions, first record the required evidence for each stage. The CLI rejects skipped states, missing evidence, non-zero test exits, malformed commit SHAs, and failed persistence read-backs. Run the independent ledger audit with `python tools/ivs0r_audit.py --db data/auren.sqlite --task TASK_ID`; it returns FAIL for structural inconsistencies and INDETERMINATE when the ledger is internally consistent but external execution, verifier identity, or remote persistence cannot be independently authenticated. See [docs/EXECUTION_AND_EVIDENCE_CONTRACT_v1.md](docs/EXECUTION_AND_EVIDENCE_CONTRACT_v1.md) and [research/IVS-0R_INDEPENDENT_VERIFICATION_v1.md](research/IVS-0R_INDEPENDENT_VERIFICATION_v1.md).

Requires Python 3.10+ and SQLite with FTS5. No third-party Python packages are required.

## Evidence states
`OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Safety and change policy
Preserve raw sources and historical decisions. Do not publish secrets, sensitive personal data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and cross-repository merges require explicit authorization.

See [database/README.md](database/README.md), [research/DISCOVERY.md](research/DISCOVERY.md), and [research/ADJUDICATION.md](research/ADJUDICATION.md).
