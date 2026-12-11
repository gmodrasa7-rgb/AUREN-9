# AUREN-9

AUREN is a persistent, evidence-grounded research and knowledge system designed for long-running work across conversations and tools.

## Implemented
- SQLite schema v5 (v3 knowledge base + v4/v5 execution ledger): provenance, claims, evidence, five memory classes, source discovery, adjudication, and a separate execution ledger.
- Local Python CLIs: knowledge-base operations, bounded source discovery, backup/restore verification, and evidence-gated task lifecycle.
- Execution ledger: idempotent task creation, explicit state transitions, append-only event history, SHA-256 receipts, and evidence gates.
- GitHub Actions CI for unit tests, Python compilation, and a reproducible SQLite/FTS5 performance baseline with retained JSON artifacts.
- Private conversation-memory retrieval evaluator (`tools/auren_memory_eval.py`) with Hit@k, Precision@k, Recall@k, MRR, nDCG@k, category breakdowns, and reproducible dataset/database SHA-256 digests.
- End-to-end answer evaluator (`tools/auren_memory_answer_eval.py`) with coverage-adjusted answer scores, abstention, evidence provenance, source-group bootstrap intervals, and encoding/retrieval/generation failure attribution; it runs offline and keeps private datasets outside Git.
- Repository-level agent execution contract in `AGENTS.md`.

## Not implemented
- Hosted or synchronized database.
- Scheduled recurring discovery.
- Automatic GPT/LLM claim extraction or semantic/NLI verification.
- MCP integration or automatic ChatGPT memory synchronization.
- Always-running autonomous agent or automatic repair of external systems.
- AUREN evaluation against the user's complete private conversation export: this requires a local import and a separately curated private relevance-label dataset; neither raw conversations nor labels are stored in GitHub.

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
python tools/auren_memory_eval.py --db /private/path/auren.sqlite --dataset /private/path/auren-memory-qrels.jsonl --k 10 --output /private/path/results.json
python tools/auren_memory_answer_eval.py --dataset /private/path/answer-qrels.jsonl --output /private/path/answer-results.json
python tools/auren_memory_eval.py --db /private/path/auren.sqlite --dataset /private/path/auren-memory-qrels.jsonl --k 10 --compare-memory-isolated --output /private/path/results-isolated.json
python tools/auren_ir_stats.py --baseline /private/path/baseline.json --candidate /private/path/candidate.json --metric hit --iterations 10000 --permutations 10000 --seed 0
# Compare a shared-index run with its memory-only index on identical cases:
python tools/auren_ir_stats.py --baseline /private/path/run.json --candidate /private/path/run.json --metric hit --baseline-index shared --candidate-index memory-isolated
# For mixed qrels, analyze one judgment mode at a time:
python tools/auren_ir_stats.py --baseline /private/path/baseline.json --candidate /private/path/candidate.json --metric bpref --judgment-mode INCOMPLETE_POOLED_JUDGMENTS
python -m unittest discover -s tests -v
```

For task transitions, first record the required evidence for each stage. The CLI rejects skipped states, missing evidence, non-zero test exits, malformed commit SHAs, and failed persistence read-backs. Run the independent ledger audit with `python tools/ivs0r_audit.py --db data/auren.sqlite --task TASK_ID`; it returns FAIL for structural inconsistencies and INDETERMINATE when the ledger is internally consistent but external execution, verifier identity, or remote persistence cannot be independently authenticated. See [docs/EXECUTION_AND_EVIDENCE_CONTRACT_v1.md](docs/EXECUTION_AND_EVIDENCE_CONTRACT_v1.md) and [research/IVS-0R_INDEPENDENT_VERIFICATION_v1.md](research/IVS-0R_INDEPENDENT_VERIFICATION_v1.md).

Requires Python 3.10+ and SQLite with FTS5. No third-party Python packages are required.

## Evidence states
`OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

## Safety and change policy
Preserve raw sources and historical decisions. Do not publish secrets, sensitive personal data, or copyrighted full text without a lawful basis. External publication, destructive changes, paid services, and cross-repository merges require explicit authorization.

See [database/README.md](database/README.md), [research/DISCOVERY.md](research/DISCOVERY.md), and [research/ADJUDICATION.md](research/ADJUDICATION.md).


See [research/REAL_CONVERSATION_MEMORY_EVALUATION_v1.md](research/REAL_CONVERSATION_MEMORY_EVALUATION_v1.md) for private dataset construction and retrieval methodology. See [research/AUREN_MEMORY_ANSWER_EVALUATION_PROTOCOL_v1.md](research/AUREN_MEMORY_ANSWER_EVALUATION_PROTOCOL_v1.md) for answer evaluation, source evidence provenance, and operation-level diagnostics. See [research/AUREN_KOREAN_MEMORY_RETRIEVAL_BENCHMARK_PROTOCOL_v1.md](research/AUREN_KOREAN_MEMORY_RETRIEVAL_BENCHMARK_PROTOCOL_v1.md) for the preregistered Korean tokenizer/dense/hybrid comparison protocol. See [AGENTS.md](AGENTS.md) for the repository execution contract.
