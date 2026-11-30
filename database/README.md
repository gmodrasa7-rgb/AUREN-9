# SQLite Knowledge Database

## Schema v3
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


## Core evidence-record audit events (schema migration v4)

Database triggers append one `change_events` row for each SQLite `INSERT`, `UPDATE`, or `DELETE` on `source_candidates`, `sources`, `claims`, and `evidence`. This also covers writes that bypass the current CLI methods.

The event records the entity type and ID, SQL operation, and database timestamp. `before_json` and `after_json` are intentionally left empty; claim text, excerpts, locators, URLs, provider payloads, and other record contents are not copied into the event ledger. Actor identity is unknown. An `UPDATE` statement is logged as an operation; the trigger does not determine whether assigned values were semantically different.

The event is written in the same SQLite transaction as the row operation, so a rollback removes both. Failed attempts are not recorded. Both built-in AUREN database adapters enable `PRAGMA recursive_triggers=ON` so DELETE triggers also observe rows removed by SQLite's `REPLACE` conflict strategy. This setting is connection-local: every external SQLite client must enable it too, or a REPLACE conflict can delete a row without firing its DELETE trigger. The ledger is in the same database file and a privileged database owner can alter or drop its triggers; it is not tamper-proof, independently held, or an external audit witness. Other tables are not covered by this migration. Do not treat these events as proof of actor identity, external side effects, synchronization, or independent verification.


### Audit-trigger verification

`python tools/auren_kb.py check` compares the 12 core mutation-trigger definitions and the two append-only guards in the live database against the current checkout's `database/schema.sql`, and requires the schema-v4 migration marker. It exits nonzero when a required trigger is missing or its SQL definition differs. This supplements SQLite's structural integrity and foreign-key checks; it does not replace them.

This is a same-trust-domain consistency check, not an independent witness or tamper-proof audit. A privileged operator who can change the CLI, checked-out schema, and database together can defeat it. It does not prove actor identity, event completeness, successful external effects, independent custody, or scientific validity.
