# AG Knowledge Adapter v0.1

Status: implemented on the feature branch; CI-tested against temporary SQLite databases. The user's live database has not been connected or inspected.

## Objective

Create a narrow, read-only bridge from the local AUREN SQLite knowledge base into AG's experience-evaluation pipeline. This component reads source records; it does not edit, migrate, adjudicate, or promote them.

## Data contract

- Required schema migration version: 3.
- Required tables and columns are explicitly allowlisted in `tools/ag_knowledge_adapter.py`.
- Queries are fixed SQL statements with bound limits; no user-provided SQL or table names.
- Reads are bounded per table (default 500; maximum 10,000).
- SQLite is opened with URI `mode=ro`; `PRAGMA query_only=ON` and foreign keys are enabled.
- Missing files, missing tables/columns, and unsupported schema versions fail closed.

## Experience extraction

The extractor creates deterministic candidates from:
- active `PROCEDURAL` memories → `PROCEDURE_CANDIDATE`;
- active `NEGATIVE` memories → `FAILURE_CONSTRAINT_CANDIDATE`;
- completed/failed task records → episode candidates;
- recorded decisions with a rationale → decision-pattern candidates.

It deliberately does not infer reusable strategies from raw evaluation metrics, adjudication tallies, or change-event metadata. Those records remain context for a later evidence-aware stage.

Every candidate carries:
- stable candidate ID derived from source type, source ID, and lesson kind;
- source record reference, scope, confidence value (if present), validity interval, and timestamp;
- `UNVERIFIED` status, review requirement, limitations, and empty precondition/counterexample slots;
- `promotion_authorized=false`.

The extractor outputs JSONL to stdout or a caller-selected local file. It never writes to the knowledge database.

## Threat model and non-goals

- Read-only is enforced by SQLite connection mode and query-only setting, then tested with a write attempt.
- Schema drift is rejected instead of guessed or silently adapted.
- Limits prevent unbounded table scans, but do not guarantee low latency on every database.
- Candidate IDs are identifiers, not signatures or proof of provenance; source IDs must be resolved against the original database during review.
- Deterministic extraction is not semantic understanding, causal inference, or evidence validation.
- A completed task is not proof of success; a failed task is not proof that every associated action was wrong.
- Confidence values are copied as source metadata, not recalibrated probabilities.
- No automatic memory writeback, truth promotion, permission change, external API call, or deployment action exists.

## Commands

```bash
python tools/ag_knowledge_adapter.py --db data/auren.sqlite --limit-per-table 500
python tools/ag_experience_extractor.py --db data/auren.sqlite --output experience_candidates.jsonl
```

## Validation

The test suite creates disposable databases from `database/schema.sql` and verifies:
1. schema validation and bounded read;
2. write attempts fail through the adapter connection;
3. missing database and schema drift fail closed;
4. invalid read limits are rejected;
5. only eligible source record classes produce candidates;
6. candidates remain unverified and cannot authorize promotion.

CI does not contain or access the user's live SQLite database. Live integration remains pending until the database is supplied or made available in an approved local execution environment.
