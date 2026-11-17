# Claim-Evidence Adjudication

## Design basis
AUREN stores claims separately from evidence. Each evidence record points to one source and one claim, with a direction of SUPPORTS, CONTRADICTS, or QUALIFIES. The adjudication CLI creates an auditable proposal from those explicit links.

Research motivation:
- Kolli et al. (2025), *Hybrid Fact-Checking that Integrates Knowledge Graphs, Large Language Models, and Search-Based Retrieval Agents*, proposes graph retrieval first and web-search fallback when coverage is insufficient. ACL Anthology: https://aclanthology.org/2025.winlp-main.19/
- Hao & Wu (2025), *Fact Verification on Knowledge Graph via Programmatic Graph Reasoning*, emphasizes explicit executable reasoning steps. Findings of EMNLP: https://aclanthology.org/2025.findings-emnlp.293/
- *Fact Checking Knowledge Graphs: A Survey* (2025) reviews automatic fact-checking methods and knowledge sources. DOI: https://doi.org/10.1145/3749838

## Implemented rule-based proposal
`python tools/auren_kb.py adjudicate --claim CLAIM_ID`

The rule counts evidence linked to the claim whose source status is ACTIVE:
- support only -> SUPPORTS
- contradiction only -> CONTRADICTS
- both -> MIXED
- no active directional evidence -> INSUFFICIENT

QUALIFIES is counted separately and adds a limitation warning. Non-active source evidence is excluded from the directional tally but remains linked in the ledger. Fewer than two active records and missing locators are surfaced as limitations.

## Evidence-set reproducibility (schema v7)
Each adjudication stores an append-only row for every evidence record considered, including evidence ID, direction, source status at adjudication time, and whether it entered the tally. This preserves the exact evidence membership and source-state inputs even if a source is later corrected, retracted, or unavailable. Evidence rows and adjudication-evidence links reject UPDATE and DELETE; corrections require a new evidence record and a new adjudication. These links establish which records the rule consumed, not whether the evidence or conclusion is scientifically valid.

## Review workflow
```bash
python tools/auren_kb.py adjudications --state PROPOSED
python tools/auren_kb.py review-adjudication --id ADJ_ID --decision ACCEPTED --reason "Reviewed evidence and scope"
```

## Critical limits
- This is a transparent count-based triage heuristic, not NLI, scientific quality assessment, source independence analysis, or a truth probability.
- It does not automatically change the original claim's epistemic status.
- It does not read full papers, validate excerpts, judge study design, or detect dependence between sources.
- Acceptance records human review of the proposal only; a separate explicit claim update is required.
- An absent contradiction is not evidence that a claim is true. An absent evidence record yields INSUFFICIENT.
- Research claims should be assessed for scope, population, methods, date, source type, replication, and conflicts—not by vote counting alone.

## Claim-definition reproducibility (schema v8)
Each new adjudication captures the exact claim text, scope, epistemic status, confidence, and validity interval in append-only `adjudication_claim_snapshots`. A deterministic SHA-256 fingerprint covers those six fields. Claim, evidence, and source states are read under one SQLite `BEGIN IMMEDIATE` transaction; the adjudication, claim snapshot, evidence links, and change event are committed together. Snapshot UPDATE and DELETE are rejected.

This is a transaction-time snapshot of the claim definition used by the rule. It does not prove when the claim was true in the external world. The supplied `valid_from` and `valid_until` values are copied as recorded; their semantics depend on the research record's conventions.

**Legacy boundary:** v1–v7 adjudications are not backfilled. The current mutable claim row cannot establish the historical wording or scope that existed when an old adjudication was created. Missing snapshot rows mean historical claim definition is unavailable, not that the current claim text is a valid substitute.

The fingerprint is an integrity aid, not a digital signature or protection against a privileged actor rewriting the database file.

## Sealed reproducibility and integrity checks (schema v9)
Each new adjudication writes a source-metadata snapshot for every evidence link and then seals a canonical JSON manifest in the same `BEGIN IMMEDIATE` transaction. The manifest includes the rule identifier, exact claim snapshot, evidence text/locator/method/limitations, source identity and metadata, tally inclusion, and proposed output. SHA-256 is calculated over the exact canonical manifest bytes. The seal is inserted only when the claim snapshot exists and evidence-link/source-snapshot membership counts match.

After sealing, new evidence links and source snapshots are rejected. Adjudication core fields (claim, verdict, counts, rationale, limitations, creation time) cannot be changed. A single transition from PROPOSED to ACCEPTED or REJECTED remains available for human review; the review action is appended to change_events. The seal and its manifest are append-only.

`python tools/auren_kb.py check` verifies SQLite integrity, foreign keys, each seal's SHA-256, manifest version and algorithm, claim snapshot/fingerprint/identity, exact evidence membership and payloads, source metadata snapshots, and recomputes the rule tally from frozen ACTIVE evidence. A manifest and hash that agree with each other still fail if the stated verdict or counts do not follow from the recorded evidence. Unsealed legacy adjudications are reported separately and are not treated as corrupted records.

**Limits:** source metadata is snapshotted, not the full external source bytes. A manifest hash detects accidental or unauthorized manifest alteration only while the seal/hash trust boundary remains intact; it is not a digital signature or remote tamper-proof store. This is not a distributed synchronization protocol.
