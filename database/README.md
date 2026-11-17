# SQLite Knowledge Database

## Schema v7
- Sources with DOI, URL, version, license, content hash, publication/access dates, and correction/retraction status.
- Atomic claims with epistemic status, scope, confidence, and validity interval.
- Evidence linked to claims and sources, with SUPPORTS/CONTRADICTS/QUALIFIES direction and locator.
- Five memory classes: semantic, episodic, procedural, negative, temporal.
- Decisions, task checkpoints, evaluations, and append-only change events.
- Discovery candidates and provider ingestion audit records.
- Adjudication proposals with evidence counts, verdict, limitations, and review state.
- Each adjudication snapshots every considered evidence ID, its direction, source status at review time, and whether it entered the tally (v7). Evidence records and adjudication-evidence links are append-only; corrections require a new evidence record and a new adjudication.
- Adaptive research sessions, query/result history, citation links, and append-only query-resolution records (v4–v5).
- Append-only lineage links from deduplicated research results to provider candidates and from reviewed candidates to canonical sources (v6).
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

## Schema history
- v1: core sources, claims, evidence, memory, task state, evaluations, and FTS5.
- v2: discovery candidates and ingestion audit records.
- v3: claim-evidence adjudication proposals.
- v4: adaptive research sessions, query/result history, and citation links.
- v5: append-only failed/partial/skipped query resolutions.
- v6: append-only research-result → candidate → canonical-source lineage.
- v7: append-only adjudication → evidence membership with direction/source-status snapshots; evidence UPDATE/DELETE blocked.

## Limits
The SQLite file is local to the machine running the CLI. GitHub stores source code and schema, not a live synchronized database. Discovery is metadata-only. Adjudication is transparent evidence-count triage, not truth scoring or scientific quality review. Claim status is never automatically changed by adjudication. Korean FTS5 retrieval requires separate benchmarking.
