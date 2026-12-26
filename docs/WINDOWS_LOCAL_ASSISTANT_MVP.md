# AUREN Windows Local Assistant MVP

## Start

1. Download the ZIP for the `feat/windows-local-assistant-mvp` branch and extract the entire archive.
2. Double-click `START_AUREN_PC_ASSISTANT.cmd` in the extracted repository root folder.
3. The console must print the Python and script paths, then `AUREN PC 비서 시작`. A browser tab opens at `http://127.0.0.1:8765/`. Type Korean requests such as "내 PC와 Ollama 상태 점검해".
4. Keep the console window open while using the assistant. Press Ctrl+C in that window to stop it.

The launcher prefers the existing Python executable at `C:\sd.webui\system\python\python.exe` and falls back to `python` on PATH. It always passes the assistant `.py` file as an explicit argument, checks that the file exists first, and does not install packages or modify the existing Python environment.

### Launch failure diagnosis

A Python interactive prompt (`>>>`) is not a successful launch. The launcher should print both `[AUREN] Python:` and `[AUREN] Script:` before starting the program. If either path is absent, the launcher stops with an explicit error rather than opening an empty Python interpreter. Use the launcher and script from the same fully extracted repository folder.

## Current scope

- Loopback-only HTTP server (`127.0.0.1:8765`).
- Local Ollama API only (`127.0.0.1:11434`), default model `gpt-oss:20b`.
- Standard-library-only Python implementation.
- Read-only tools: Windows platform/CPU/RAM/home-drive summary, Ollama model/runtime status, and bounded AI-image environment inventory (A1111/Forge, ComfyUI, NAIA, Python/Torch/CUDA, model folders, custom nodes).
- AI-image inventory reuses the canonical `tools/windows/auren_readonly_inventory.ps1`; it checks a fixed list of likely install locations rather than recursively scanning entire drives. The local assistant invokes its JSON-to-stdout mode and does not create the Desktop report file.
- Per-process random bearer token, Host and Origin checks, bounded request size.
- No remote LLM, cloud provider, paid API, arbitrary shell, PowerShell execution, file write/delete, installation, administrator action, or inbound LAN listener.

## Important status

This is a first local UI and read-only tool-dispatch prototype, not the full AUREN agent. It does not yet connect to the AUREN SQLite execution ledger, create task receipts, operate arbitrary Windows applications, or perform approved write operations. Those are separate gates and must not be represented as implemented.

## Test

From the repository root:

```powershell
python -m unittest tests.test_windows_local_assistant -v
```

The tests check the tool allowlist, privacy properties, launcher script-argument guards, metadata-only Python/Torch inspection, and JSON stdout mode. Windows PowerShell 5.1 execution, real installed-environment detection, and end-to-end Windows/Ollama compatibility still require a real local run. CUDA runtime availability is not probed in this read-only stage.
