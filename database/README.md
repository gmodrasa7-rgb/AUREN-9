# SQLite Knowledge Database

## Schema v4

- Sources with DOI, URL, version, license, content hash, publication/access dates, and correction/retraction status.
- Atomic claims with epistemic status, scope, confidence, and validity interval.
- Evidence linked to claims and sources, with SUPPORTS/CONTRADICTS/QUALIFIES direction and locator.
- Five memory classes: semantic, episodic, procedural, negative, temporal.
- Decisions, task checkpoints, evaluations, and append-only change events.
- Discovery candidates and provider ingestion audit records.
- Adjudication proposals with evidence counts, verdict, limitations, and review state.
- Explicit `candidate_promotions` records linking a reviewed candidate to a canonical source and accepted revision hash.
- FTS5 full-text search.

Schema v4 adds human-reviewed candidate promotion. It does not automatically create claims, verify truth, or promote epistemic status. Existing v3 source and claim records are preserved by the tested schema-upgrade path.

## Commands

```bash
python tools/auren_kb.py init
python tools/auren_kb.py add-claim --text "Claim" --status HYPOTHESIS
python tools/auren_kb.py add-source --url https://example.org --title "Source"
python tools/auren_kb.py add-evidence --claim CLAIM_ID --source SOURCE_ID --direction SUPPORTS --summary "Evidence summary"
python tools/auren_kb.py review-candidate --id CANDIDATE_ID --decision ACCEPTED --reason "Source and revision reviewed"
python tools/auren_kb.py adjudicate --claim CLAIM_ID
python tools/auren_kb.py adjudications --state PROPOSED
python tools/auren_kb.py review-adjudication --id ADJ_ID --decision ACCEPTED --reason "Review notes"
python -m unittest discover -s tests -v
```

Requires Python 3.10+ and SQLite with FTS5; no third-party Python packages.

## Limits

The SQLite file is local to the machine running the CLI. GitHub stores source code and schema, not a live synchronized database. Discovery is bounded and candidates remain quarantined until explicit review. Adjudication is transparent evidence-count triage, not truth scoring or scientific quality review. Claim status is never automatically changed by adjudication. A unique source record does not establish independent-study corroboration. Korean FTS5 retrieval requires a manually judged relevance benchmark.
