# AUREN Windows Local Assistant MVP

## Start

1. Download or clone this repository on the Windows PC.
2. Double-click `START_AUREN_PC_ASSISTANT.cmd` in the extracted repository folder.
3. A browser tab opens at `http://127.0.0.1:8765/`. Type Korean requests such as "내 PC와 Ollama 상태 점검해".
4. Close the console window or press Ctrl+C to stop the assistant.

The launcher prefers the already-known Python executable at `C:\sd.webui\system\python\python.exe` and falls back to `python` on PATH. It does not install packages or modify the existing Python environment.

## Current scope

- Loopback-only HTTP server (`127.0.0.1:8765`).
- Local Ollama API only (`127.0.0.1:11434`), default model `gpt-oss:20b`.
- Standard-library-only Python implementation.
- Read-only tools: Windows platform/CPU/RAM/home-drive summary and Ollama model/runtime status.
- Per-process random bearer token, Host and Origin checks, bounded request size.
- No remote LLM, cloud provider, paid API, arbitrary shell, PowerShell execution, file write/delete, installation, administrator action, or inbound LAN listener.

## Important status

This is a first local UI and read-only tool-dispatch prototype, not the full AUREN agent. It does not yet connect to the AUREN SQLite execution ledger, create task receipts, operate arbitrary Windows applications, or perform approved write operations. Those are separate gates and must not be represented as implemented.

## Test

From the repository root:

```powershell
python -m unittest tests.test_windows_local_assistant -v
```

The test checks the tool allowlist and basic privacy properties. It does not establish end-to-end Windows/Ollama compatibility; that requires a real local run.
