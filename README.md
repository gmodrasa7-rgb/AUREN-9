# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed for long-running work across conversations and tools.

## UOET — integrated research P0

The connected AUREN research program's P0 objective is **Universal Organic Embodiment Transition (UOET) — 보편적 유기육체 체현 전환**. See the [AUREN-All governing purpose canon](https://github.com/gmodrasa7-rgb/AUREN-All/blob/main/research/CORE_PURPOSE_CANON_v1.0_KO.md).

AUREN-9 is research-continuity, evidence, memory, execution-ledger, and verification infrastructure supporting this objective. This repository does not claim that biological embodiment, AI transition, or identity continuity has been technically achieved. Domain projects retain their technical ownership and evidence standards; UOET sets the connected program's purpose, not implementation status.

## AG (AUREN GEAR) — research and knowledge operating framework

AG is the AUREN-level framework connecting discovery, research, evidence verification, knowledge stewardship, authorized execution, and measured evolution. AUREN-9 is its core implementation substrate; IVS-0R provides cross-cutting evidence and outcome verification. Supported research projects retain their own goals, conclusions, and canonical ownership.

- Initial definition: [AG_INITIAL_DEFINITION_v0.1.md](governance/AG_INITIAL_DEFINITION_v0.1.md) — baseline definition and system boundaries.
- Operating model: [AG_OPERATING_MODEL_v0.2_2026-11-21.md](governance/AG_OPERATING_MODEL_v0.2_2026-11-21.md) — proposal; not canonical or implemented.
- Lifespan engineering: [AG_LIFESPAN_ENGINEERING_AND_INTEGRATION_GAP_v0.3_2026-11-21.md](research/AG_LIFESPAN_ENGINEERING_AND_INTEGRATION_GAP_v0.3_2026-11-21.md) — research proposal; not implemented.

AG's target loop is discovery → analysis → evidence and counterevidence → reviewed knowledge → authorized execution → external read-back → evaluation and recovery. These documents do not establish that autonomous discovery, live semantic verification, continuous learning, or production execution is implemented. See the PR integration and evidence gates before treating any proposed capability as operational.

## Implemented
- SQLite schema v5 (v3 knowledge base + v4/v5 execution ledger): provenance, claims, evidence, five memory classes, source discovery, adjudication, and a separate execution ledger.
- Local Python CLIs: knowledge-base operations, bounded source discovery, backup/restore verification, and evidence-gated task lifecycle.
- Execution ledger: idempotent task creation, explicit state transitions, append-only event history, SHA-256 receipts, and evidence gates.
- GitHub Actions CI for unit tests, Python compilation, and a reproducible SQLite/FTS5 performance baseline with retained JSON artifacts.
- Private conversation-memory retrieval evaluator (tools/auren_memory_eval.py) with Hit@k, Precision@k, Recall@k, MRR, nDCG@k, category breakdowns, and reproducible dataset/database SHA-256 digests.
- Event-driven research worker (`tools/auren_event_loop.py`) with durable event deduplication, bounded retries, and six-hour recovery sweep.
- Event-driven research worker (`tools/auren_event_loop.py`) with durable trigger deduplication and bounded retries. Each event maps idempotently into the existing SQLite `execution_tasks` ledger; the JSON event ledger is only a trigger/retry journal. The workflow exports the canonical task queue. A metadata-discovery success does not itself mark a task INVESTIGATED.
- Investigation evidence gate requires completed prior-context retrieval provenance. Unretrieved/access-blocked context and stale, superseded, expired, poisoned, or contradictory records fail closed; completed NOT_FOUND searches remain explicitly distinguishable.
- RSI meta proposals remain bounded and evidence-linked. The legacy unsigned editor-comparison entry point fails closed; signed comparison is handled only by `tools/auren_rsi_attest.py`.
- Attested editor evaluator (`tools/auren_rsi_attest.py`): signed receipts bind evaluation/execution IDs, target-input, patch, benchmark, model, tool policy, environment and budget. A required trusted SQLite replay registry rejects reused evaluation and receipt IDs. The registry and HMAC key must stay outside candidate sandboxes; deleting or rolling back the registry removes replay protection.
- CI failure ingestion enforces compressed and cumulative uncompressed log limits, archive-entry limits, and distinct-run/commit/task-family evidence thresholds. Raw logs are processed in memory and are not persisted.
- Integrated RSI pipeline components: CI failure evidence ingestion, diversity-preserving successor policy proposals, attested paired editor evaluation, and held-out candidate selection gates. Proposals remain unexecuted until a separately isolated runner and independent attester are available.
- Pull-request duplicate-development gate: `.github/pull_request_template.md` requires canonical-owner and prior-PR review; CI compares executable changed paths against other open PRs and requires an explicit integration, supersession, distinct-scope, or partial-overlap disposition.
- Repository-level agent execution contract in AGENTS.md.

## Not implemented
- Hosted or synchronized database.
- Scheduled recurring discovery.
- Automatic GPT/LLM claim extraction or semantic/NLI verification.
- MCP integration or automatic ChatGPT memory synchronization.
- Always-running autonomous agent or automatic repair of external systems.
- AUREN evaluation against the user's complete private conversation export: this requires a local import and a separately curated private relevance-label dataset; neither raw conversations nor labels are stored in GitHub.

## Google Drive persistence (phone-compatible)

- v1 mounted-filesystem workflow: Colab notebook and protocol (notebooks/AUREN_Colab_Drive_Bridge.ipynb; docs/GOOGLE_DRIVE_COLAB_CONNECTION_v1.md).
- v2 independent Drive API verification: Colab notebook and protocol (notebooks/AUREN_Colab_Drive_API_Bridge.ipynb; docs/GOOGLE_DRIVE_API_BRIDGE_v2.md).
- v2 uses resumable Drive API uploads, downloads the uploaded file IDs through the API, compares SHA-256, and verifies the downloaded SQLite snapshot before writing the commit marker.
- v1 and v2 use separate Drive folders. Keep v1 generations until a v2 restore has been tested. The database remains private in the user's Drive; GitHub stores source code and public research only.
- Both workflows are manual Colab sessions, not always-on agents or automatic ChatGPT memory synchronization.
- Selective offline import is documented in docs/CHATGPT_EXPORT_IMPORT_v1.md and requires an explicit conversation-ID allowlist and --apply.
- Branch-complete private audit inventory: docs/CHATGPT_EXPORT_AUDIT_v1.md; run tools/audit_chatgpt_export.py locally before any selective import.

## Quick start
```bash
python tools/auren_kb.py init
python tools/auren_tasks.py init
python tools/auren_tasks.py create --objective "Example research task" --implementer-id "implementer-agent-1" --idempotency-key "example-001" --repo "owner/repo" --base-ref main --acceptance-json '["criterion 1"]'
python tools/auren_discovery.py discover --query "agent memory" --provider all --limit 10
python tools/auren_discovery.py list --status PENDING
python tools/auren_kb.py search --query "memory"
python tools/auren_memory_eval.py --db /private/path/auren.sqlite --dataset /private/path/auren-memory-qrels.jsonl --k 10 --output /private/path/results.json
python -m unittest discover -s tests -v
```

For task transitions, first record the required evidence for each stage. The CLI rejects skipped states, missing evidence, non-zero test exits, malformed commit SHAs, and failed persistence read-backs. Run the independent ledger audit with python tools/ivs0r_audit.py --db data/auren.sqlite --task TASK_ID; it returns FAIL for structural inconsistencies and INDETERMINATE when the ledger is internally consistent but external execution, verifier identity, or remote persistence cannot be independently authenticated. See docs/EXECUTION_AND_EVIDENCE_CONTRACT_v1.md and research/IVS-0R_INDEPENDENT_VERIFICATION_v1.md.

Requires Python 3.10+ and SQLite with FTS5. No third-party Python packages are required.

## Evidence states
OBSERVED, CONFIRMED, INFERRED, HYPOTHESIS, UNVERIFIED, REFUTED, SUPERSEDED.

## Safety and change policy
Preserve raw sources and historical decisions. Do not publish secrets, sensitive personal data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and cross-repository merges require explicit authorization.

See database/README.md, research/DISCOVERY.md, and research/ADJUDICATION.md.

See research/REAL_CONVERSATION_MEMORY_EVALUATION_v1.md for private dataset construction and evaluation methodology. See AGENTS.md for the repository execution contract.
