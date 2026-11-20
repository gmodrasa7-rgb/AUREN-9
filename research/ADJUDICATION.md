# Claim-Evidence Adjudication

## Design basis
AUREN stores claims separately from evidence. Each evidence record points to one source and one claim, with a direction of SUPPORTS, CONTRADICTS, or QUALIFIES. The adjudication CLI creates an auditable proposal from those explicit links.

Research motivation:
- Kolli et al. (2025), *Hybrid Fact-Checking that Integrates Knowledge Graphs, Large Language Models, and Search-Based Retrieval Agents*, proposes graph retrieval first and web-search fallback when coverage is insufficient. ACL Anthology: https://aclanthology.org/2025.winlp-main.19/
- Hao & Wu (2025), *Fact Verification on Knowledge Graph via Programmatic Graph Reasoning*, emphasizes explicit executable reasoning steps. Findings of EMNLP: https://aclanthology.org/2025.findings-emnlp.293/
- *Fact Checking Knowledge Graphs: A Survey* (2025) reviews automatic fact-checking methods and knowledge sources. DOI: https://doi.org/10.1145/3749838

## Implemented rule-based proposal
`python tools/auren_kb.py adjudicate --claim CLAIM_ID`

The proposal counts **distinct active source records per direction**, not excerpt/evidence rows:
- support-only source records -> SUPPORTS
- contradiction-only source records -> CONTRADICTS
- both directions represented -> MIXED
- no active directional evidence -> INSUFFICIENT
- QUALIFIES source records are counted separately and add a limitation warning.

The `evidence_count` column remains the number of active evidence records. The displayed directional counts are distinct source-record counts. Multiple excerpts from one source therefore cannot inflate the directional source count.

## Review workflow
```bash
python tools/auren_kb.py adjudications --state PROPOSED
python tools/auren_kb.py review-adjudication --id ADJ_ID --decision ACCEPTED --reason "Reviewed evidence and scope"
```


### Backward compatibility

- Existing adjudication rows are not rewritten. Rows created before this change used evidence-record counts; new rows use distinct source-record counts in the directional count fields. Use each row's `rationale` and creation time to interpret the counting unit.
- The total `evidence_count` remains the active evidence-record count for newly generated proposals.

## Critical limits
- This is a transparent count-based triage heuristic, not NLI, scientific quality assessment, source independence analysis, or a truth probability.
- A source record is not necessarily a unique study. Multiple papers or reports may describe the same underlying study; study-level deduplication is not implemented.
- Distinct source records do not prove independent corroboration. The CLI explicitly reports this limitation.
- It does not automatically change the original claim's epistemic status.
- It does not read full papers, validate excerpts, judge study design, or detect dependence between sources.
- Acceptance records human review of the proposal only; a separate explicit claim update is required.
- An absent contradiction is not evidence that a claim is true. An absent evidence record yields INSUFFICIENT.
- Research claims should be assessed for scope, population, methods, date, source type, replication, and conflicts—not by vote counting alone.
