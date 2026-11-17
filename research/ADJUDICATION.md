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

## Source-independence audit (heuristic)

The adjudication output now reports pairwise metadata-overlap signals among ACTIVE sources: normalized author-name overlap, exact publisher match, and exact URL-host match. These are review prompts only. Shared authors or publishers do not prove that reports describe the same study; no detected overlap does not prove independence. A future study registry should explicitly link multiple reports to one study using trial IDs, funding identifiers, setting, sample size, intervention, and dates, following Cochrane guidance. Until that exists, the audit never upgrades evidence independence or adjusts the tally.

## Review workflow
```bash
python tools/auren_kb.py adjudications --state PROPOSED
python tools/auren_kb.py review-adjudication --id ADJ_ID --decision ACCEPTED --reason "Reviewed evidence and scope"
```

## Critical limits
- This is a transparent count-based triage heuristic, not NLI, scientific quality assessment, a determination of source independence, or a truth probability.
- It does not automatically change the original claim's epistemic status.
- It does not read full papers, validate excerpts, judge study design, or detect dependence between sources.
- Acceptance records human review of the proposal only; a separate explicit claim update is required.
- An absent contradiction is not evidence that a claim is true. An absent evidence record yields INSUFFICIENT.
- Research claims should be assessed for scope, population, methods, date, source type, replication, and conflicts—not by vote counting alone.
