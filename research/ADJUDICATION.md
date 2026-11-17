# Claim-Evidence Adjudication

## Design basis
AUREN stores claims separately from evidence. Each evidence record points to one source and one claim, with a direction of SUPPORTS, CONTRADICTS, or QUALIFIES. The adjudication CLI creates an auditable proposal from those explicit links.

Research motivation:
- Kolli et al. (2025), *Hybrid Fact-Checking that Integrates Knowledge Graphs, Large Language Models, and Search-Based Retrieval Agents*, proposes graph retrieval first and web-search fallback when coverage is insufficient. ACL Anthology: https://aclanthology.org/2025.winlp-main.19/
- Hao & Wu (2025), *Fact Verification on Knowledge Graph via Programmatic Graph Reasoning*, emphasizes explicit executable reasoning steps. Findings of EMNLP: https://aclanthology.org/2025.findings-emnlp.293/
- *Fact Checking Knowledge Graphs: A Survey* (2025) reviews automatic fact-checking methods and knowledge sources. DOI: https://doi.org/10.1145/3749838

## Implemented rule-based proposal
`python tools/auren_kb.py adjudicate --claim CLAIM_ID`

The rule counts distinct sources linked to the claim whose source status is ACTIVE (each source counts at most once per direction):
- support only -> SUPPORTS
- contradiction only -> CONTRADICTS
- both -> MIXED
- no active directional evidence -> INSUFFICIENT

QUALIFIES is counted separately and adds a limitation warning. Non-active source evidence is excluded from the directional tally but remains linked in the ledger. Multiple excerpts or locators from one source do not inflate its directional count. Fewer than two distinct active sources and missing locators are surfaced as limitations. This still does not establish independence: different source records may rely on the same underlying study, dataset, or research group.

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
