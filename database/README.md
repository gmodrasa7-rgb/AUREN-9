# SQLite Knowledge Database

## Schema v3 baseline (extended by v4/v5)
- Sources with DOI, URL, version, license, content hash, publication/access dates, and correction/retraction status.
- Atomic claims with epistemic status, scope, confidence, and validity interval.
- Evidence linked to claims and sources, with SUPPORTS/CONTRADICTS/QUALIFIES direction and locator.
- Five memory classes: semantic, episodic, procedural, negative, temporal.
- Decisions, task checkpoints, evaluations, and append-only change events.
- Discovery candidates and provider ingestion audit records.
- Adjudication proposals with evidence counts, verdict, limitations, and review state.
- FTS5 full-text search.

## Commands
```bash
python tools/auren_kb.py init
python tools/auren_kb.py add-claim --text "Claim" --status HYPOTHESIS
python tools/auren_kb.py add-source --url https://example.org --title "Source"
python tools/auren_kb.py add-evidence --claim CLAIM_ID --source SOURCE_ID --direction SUPPORTS --summary "Evidence summary"
python tools/auren_kb.py adjudicate --claim CLAIM_ID
python tools/auren_kb.py adjudications --state PROPOSED
python tools/auren_kb.py review-adjudication --id ADJ_ID --decision ACCEPTED --reason "Review notes"
python -m unittest discover -s tests -v
```

Requires Python 3.10+ and SQLite with FTS5; no third-party Python packages.

## Limits
The SQLite file is local to the machine running the CLI. GitHub stores source code and schema, not a live synchronized database. Discovery is metadata-only. Adjudication is transparent evidence-count triage, not truth scoring or scientific quality review. Claim status is never automatically changed by adjudication. Korean FTS5 retrieval requires separate benchmarking.


## Execution ledger schema v4-v5

The additive v4 tables `execution_tasks`, `execution_events`, and `execution_receipts` implement a separate evidence-gated task lifecycle. The legacy `tasks` table is unchanged.

Initialize or upgrade a local database:

```bash
python tools/auren_tasks.py init --db data/auren.sqlite
```

Create a task with a stable idempotency key, implementer identity, and explicit acceptance criteria:

```bash
python tools/auren_tasks.py create \\
  --db data/auren.sqlite \\
  --objective "Example task" \\
  --implementer-id "implementer-agent-1" \\
  --idempotency-key "example-task-v1" \\
  --acceptance-json '["criterion 1"]'
```

Each evidence-gated state transition writes an immutable receipt with a SHA-256 digest in the same SQLite transaction as its event and state update. The database trigger enforces allowed state transitions and requires a matching append-only transition event. Schema v5 adds `execution_task_blocks`, preserving the exact state a task entered from and allowing resumption only to that same state. The CLI additionally validates required evidence, verifier/implementer ID separation, criterion-level PASS records, commit SHA format, and matching expected/observed persistence digests.

Run the independent structural audit:

```bash
python tools/ivs0r_audit.py --db data/auren.sqlite --task TASK_ID
```

The audit returns `FAIL` for inconsistent or tampered ledger data. A structurally valid ledger returns `INDETERMINATE` until an external verifier authenticates the verifier, reruns the required checks, and obtains a fresh remote read-back. It does not self-certify scientific truth.
