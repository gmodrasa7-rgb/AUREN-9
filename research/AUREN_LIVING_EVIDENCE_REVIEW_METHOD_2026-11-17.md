# AUREN Research Accumulation Operating Method
Date: 2026-11-17
Status: proposed research workflow based on literature and tool documentation
Branch: research/memory-test-plan-v0-1
Scope: research discovery, evidence screening, synthesis, and cumulative knowledge maintenance only. No runtime or main-branch changes.

## Executive recommendation

Use a Living Evidence Review (LER): a continuously updated, question-led evidence map that combines systematic search discipline with lightweight, iterative updates.

Do not use an LLM as the sole literature search engine, sole relevance judge, or sole source verifier. Search broadly through independent scholarly indexes and primary sources; use AI to classify, extract, compare, and draft only when each claim remains linked to a verifiable source. Use citation chaining to discover missed work. Maintain an append-only source and decision ledger; publish topic synthesis snapshots periodically.

This is more efficient than either (a) unstructured browsing with repeated summaries or (b) attempting a full formal systematic review for every research question.

## 1. Why this method is supported by evidence

### AI literature-review tools are useful, but their capabilities differ by stage

Bolaños et al. (2024), Artificial Intelligence Review:
- Reviewed 21 leading systematic-review tools and 11 LLM-based tools for literature search/writing.
- Identified screening and extraction as major semi-automation areas, with open challenges around knowledge graphs, usability, and standardized evaluation.
- Source: https://link.springer.com/article/10.1007/s10462-024-10902-3

Sousa et al. (2026), Systematic Reviews:
- Scoping review identified 137 studies and 388 AI tools/platforms for evidence synthesis.
- Warns about automation bias and insufficient semantic understanding.
- Recommends stronger evaluation standards and continued human input.
- Source: https://link.springer.com/article/10.1186/s13643-025-02842-y

AHRQ 2025 Rapid Review Update:
- Included 95 studies evaluating ML/AI tools across evidence-synthesis tasks.
- Abstract screening: median recall 85% for fully automated zero-shot screening; semi-automated screening median recall 97%, with median 51% reduction in screening burden.
- Search tools: median recall 14%, median precision 0.09.
- Data extraction: median 66% of data correctly extracted.
- Implication: use AI more confidently for prioritization/screening assistance than as the sole search or data-extraction authority; independently verify every extracted result.
- Source: https://www.ncbi.nlm.nih.gov/sites/books/NBK620201/

Automation in 2,271 evidence syntheses (2017–2024):
- Only about 5% explicitly reported ML use; most reported use was screening.
- About 12% employed ML-enabled tools, and around 90% of those did not clarify whether ML functionality was actually used.
- Implication: tool availability does not prove operational benefit; document exactly where automation was used and measure its effect.
- Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC12407283/

### Search transparency and reproducibility are non-negotiable

PRISMA 2020:
- Requires transparent reporting of information sources, search dates, selection process, and flow of records.
- Explicitly applies to updated and living systematic reviews.
- Source: https://www.bmj.com/content/372/bmj.n71

PRISMA-S:
- Requires enough search detail to reproduce the search, including databases, platforms, dates, strategies, and deduplication.
- Emphasizes reporting deduplication because false positives can remove unique studies and false negatives leave duplicates.
- Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC7839230/

Campbell information-retrieval guide:
- Recommends reference-management systems, explicit deduplication, title/abstract screening, full-text review, and documented reasons for exclusion.
- Warns that automated deduplication is not perfect.
- Source: https://journals.sagepub.com/doi/10.1002/cl2.1433

### Active learning reduces screening work but must not silently terminate discovery

ASReview:
- Open-source active-learning tool reorders records by predicted relevance; a human reviewer labels relevant/irrelevant records.
- Supports simulation on labelled datasets to estimate performance.
- Source: https://github.com/asreview/asreview

2026 stop-criteria simulation:
- Tested proposed rules for stopping ASReview screening.
- No stop criterion reliably guaranteed that all relevant records had been found; early stopping could miss studies depending on dataset characteristics.
- Source: https://pubmed.ncbi.nlm.nih.gov/42106619/

Implication: use active learning to prioritize, not to declare a topic exhausted. Keep a random/audit sample and citation-chaining backstop.

## 2. Research source stack: independent channels with distinct roles

Use multiple sources because no single index is complete and their coverage/metadata differ.

1. OpenAlex — broad discovery, filters, citation graph, topic/author/source metadata; free API with no key required for basic use.
   - https://help.openalex.org/api/
2. Semantic Scholar — paper graph, citation context, influential citations, and recommendations.
   - https://api.semanticscholar.org/api-docs
   - https://api.semanticscholar.org/api-docs/recommendations
3. Crossref — DOI registration metadata, publication metadata, updates, funding/license/ORCID/ROR fields.
   - https://www.crossref.org/documentation/retrieve-metadata/rest-api/
4. Primary publisher / proceedings sources — ACL Anthology, ACM, IEEE, Springer, Nature, PMLR, NeurIPS, ICLR, arXiv, PubMed/PMC, official standards.
5. Official code and implementation repositories — verify whether a method is implemented, maintained, tested, licensed, and reproducible.
6. Independent replications, benchmark repositories, issue trackers, and failure reports — identify gaps between paper claims and deployed behavior.

Role separation:
- Discovery index finds candidates; it does not certify a claim.
- DOI/index metadata verifies identity and publication records; it does not verify experimental validity.
- Primary paper verifies methods/results as reported by authors.
- Code/data repository verifies artifact availability and implementation details; it does not automatically validate results.
- Independent reproduction tests portability and reliability.
- Vendor documentation reveals actual product behavior; it is not neutral comparative evidence.

OpenAlex API reference: https://help.openalex.org/api/
Crossref API: https://www.crossref.org/documentation/retrieve-metadata/rest-api/
Semantic Scholar API: https://api.semanticscholar.org/api-docs

## 3. The proposed eight-stage research pipeline

### Stage 0 — Define a research question, not a vague topic
For each topic, create a one-page search protocol:
- Research question and why it matters to AUREN.
- Inclusion: primary studies, systematic/scoping reviews, benchmark papers, standards, maintained implementations, independent evaluations.
- Exclusion: unsupported claims, SEO summaries, unattributed reposts, duplicate versions without new content.
- Date window and older foundational-work exception.
- Search strings, source indexes, and date.
- What evidence would change the current AUREN design decision?

Use one stable topic ID, e.g. MEM-SEC-01 or RESEARCH-OPS-01.

### Stage 1 — Parallel discovery across independent indexes
Run a fixed query matrix:
- Core terms and synonyms.
- Competing terminology / alternate names.
- Failure and attack terms.
- Benchmark and evaluation terms.
- Implementation / repository terms.
- Standards and governance terms.

Search at least two independent scholarly indexes plus primary venues. Use OpenAlex and Semantic Scholar for broad discovery; Crossref/DOI and publisher sites for metadata/primary verification.

Do not accept an LLM-generated bibliography without opening each cited record.

### Stage 2 — Citation chaining and saturation check
For each high-value seed paper:
- Backward search: inspect its references.
- Forward search: inspect papers citing it.
- Related-work search: use recommendations and topic/author graph.
- Implementation search: inspect official repositories and release notes.
- Counterevidence search: query for limitations, failed replications, negative results, and critiques.

Track each seed and citation-search date. Stop expanding only when two successive discovery rounds produce few genuinely new, eligible, high-relevance sources and no new evidence class or competing approach. This is a practical saturation heuristic, not proof of completeness.

PRISMA 2020 explanation: https://www.bmj.com/content/372/bmj.n160

### Stage 3 — Deduplicate and resolve versions
Canonical identity priority:
1. DOI / registered persistent identifier.
2. arXiv ID and version.
3. OpenAlex ID / Semantic Scholar paper ID.
4. Normalized title + author + year as fallback.

Do not discard a preprint merely because a journal/conference version exists. Link versions and compare whether methods, results, or corrections changed. Keep one canonical work record with multiple manifestations.

Deduplication must be conservative:
- Exact identifier match = strong duplicate signal.
- Title/author/year fuzzy match = candidate only.
- Different paper versions = linked versions, not silently erased.
- Preserve retraction/correction/supersession status.

### Stage 4 — Two-pass screening
Pass A: title/abstract triage:
- Include / Exclude / Uncertain.
- Record one exclusion reason.
- Bias toward Include or Uncertain when metadata is incomplete.

Pass B: full-text/primary-artifact verification:
- Read methods, evaluation, limitations, and relevant tables/figures.
- Check whether code/data are available and whether reported numbers can be traced.
- Record conflicts and negative results.

Active learning may prioritize likely relevant records, but never automatically delete the tail of the queue. Keep a random sample of low-ranked records and inspect citation-chain additions.

### Stage 5 — Structured extraction at claim level
For each source, capture:
- Canonical ID, DOI/URL, title, authors, venue, publication date, version, source type.
- Peer-review status and corrections/retractions.
- Research question, method, dataset, sample size, baselines, metrics, model/configuration.
- Exact result and its location (page/section/table/figure).
- Limitations, assumptions, conflicts of interest, artifacts/license.
- Independent replication status.
- AUREN component and research question affected.
- Confidence/status: confirmed source statement / independent replication / inference / hypothesis / unknown.

For each important claim, preserve:
- Claim text.
- Exact source passage or page/table.
- Evidence direction: supports / contradicts / qualifies.
- Scope and conditions.
- Counterevidence.
- Confidence and last verified date.

Never let a generated summary replace the source record.

### Stage 6 — Synthesis by decision, not by paper count
For each AUREN research question:
- Group sources by method family and evidence type.
- Compare results only when model, data, protocol, metric, and evaluator are sufficiently comparable.
- Separate peer-reviewed results, preprints, vendor benchmarks, and independent replications.
- Record what is established, contested, unknown, and falsified.
- Map each finding to KEEP / MODIFY / HOLD / KILL / UNSUPPORTED for candidate design choices.
- Record the reason and evidence, not only the label.

### Stage 7 — Cumulative knowledge and version control
Use a three-layer research library:

A. Immutable source ledger
- One record per work/version.
- Never overwrite original bibliographic/source metadata; corrections become new events/versions.

B. Topic evidence maps
- One map per research question.
- Links claims to source records and contradictory evidence.
- Maintains a current synthesis projection while preserving previous snapshots.

C. Decision and change log
- What AUREN decision changed, why, when, and on which evidence.
- Explicitly record rejected approaches and negative results.
- Link each decision to the exact topic map version and source IDs.

Update existing topic maps append-only or create dated snapshots; never silently rewrite historical conclusions.

### Stage 8 — Scheduled refresh and quality control
Per research session:
- Search for newly published papers, updated versions, corrections/retractions, code releases, benchmark updates, and independent replications.
- Reopen high-impact sources when their status changes.
- Recalculate topic saturation only after new discovery rounds.

Periodic:
- Weekly: focused updates to active high-priority topics.
- Monthly: cross-topic gap review, source health audit, and benchmark/version refresh.
- Quarterly: broad horizon scan for new paradigms and neglected disciplines.

These cadences are proposed operating defaults, not evidence-derived universal optima. Adjust to topic velocity and available search budget.

## 4. Efficiency design: prioritize research value per unit effort

Use a transparent triage score as a queue heuristic, not a scientific truth score:

Priority = (AUREN relevance × evidence quality × novelty × decision impact) / estimated review effort

Rate each factor 1–5 and document the reason. Do not use citation count as a proxy for truth or quality. Give high priority to:
- Primary research that challenges a current AUREN assumption.
- New benchmarks with accessible tasks/scoring.
- Independent replications and negative results.
- Maintained implementations with tests and transparent licenses.
- Standards/security advisories affecting tool authorization, memory, or provenance.

Lower priority:
- Repetitive surveys that add no new taxonomy or evidence.
- Vendor claims without protocol details.
- Papers with no traceable methods/results and no artifacts, unless they introduce a relevant hypothesis.

Use a two-depth reading model:
- Quick triage: metadata, abstract, conclusion, methods headings, artifact status.
- Deep review: full paper, supplementary material, code/data, independent reproduction, and counterevidence.

Deep-review only the highest-value sources; retain uncertain candidates in the queue rather than spending equal effort on every result.

## 5. Proposed AUREN research record schema

Work record:
- work_id
- canonical_identifier
- manifestation_ids[]
- title / authors / venue / date / version
- source_type / peer_review_status
- source_url / full_text_url / code_url / data_url
- correction_or_retraction_status
- last_verified_at

Search record:
- topic_id / query_id / exact_query
- index_or_source / platform
- searched_at / date_range / filters
- raw_result_count / deduplicated_count
- inclusion / exclusion / uncertain counts
- searcher / method_version

Claim record:
- claim_id / work_id
- exact_claim / source_location
- evidence_type / supports_contradicts_qualifies
- conditions / limitations / counterevidence
- confidence / verification_status

Decision record:
- decision_id / topic_id / AUREN_component
- KEEP_MODIFY_HOLD_KILL_UNSUPPORTED
- rationale / linked_claim_ids[]
- decision_date / prior_decision_id

## 6. Metrics to measure whether research accumulation is actually efficient

Coverage:
- Relevant-source recall on a manually curated gold set.
- Unique high-value sources per search hour.
- New evidence classes discovered per topic.
- Citation-chain yield and marginal yield by search round.

Quality:
- Bibliographic identity accuracy.
- Claim-to-source traceability.
- Exact extraction accuracy on manually checked claims.
- Contradiction and negative-result capture rate.
- Percentage of claims independently verified.
- Retraction/correction detection latency.

Efficiency:
- Screening burden saved versus manual baseline.
- Deep-review time per accepted source.
- Duplicate rate and false-duplicate rate.
- Search cost and reading effort per decision-relevant finding.

Decision utility:
- Number of AUREN decisions changed or confirmed by new evidence.
- Number of assumptions falsified or downgraded.
- Number of implementation proposals blocked due to insufficient evidence.
- Reproducibility of the same search and synthesis by another reviewer.

Do not optimize only for paper count, citation count, or summary length.

## 7. Pilot plan before scaling

Pilot topics:
1. Memory provenance and poisoning.
2. Long-term memory benchmarks.
3. Research-agent evaluation and reproducibility.

For each topic:
- Run the same fixed query matrix across OpenAlex, Semantic Scholar, and primary venues.
- Save raw search result counts and exact queries.
- Deduplicate and link versions.
- Perform title/abstract triage; manually verify all deep-review selections.
- Add backward/forward citation searches from the five strongest seed papers.
- Randomly audit low-ranked exclusions.
- Compare AI-assisted screening against manual screening on a labelled subset.
- Record time, recall, precision, missed-source classes, and claim-extraction errors.

Do not adopt automated stopping until the pilot shows acceptable recall on topic-specific labelled data. A fixed stopping threshold cannot guarantee that all relevant literature was found.

## 8. Adoption decision

KEEP:
- PRISMA/PRISMA-S style search transparency.
- Multi-index search and primary-source verification.
- Citation chaining.
- Conservative version-aware deduplication.
- Human-audited AI screening and extraction.
- Claim-level evidence and counterevidence ledger.
- Append-only history and dated topic snapshots.

MODIFY:
- Replace unstructured repeated web searches with a stable topic/query registry and scheduled refresh.
- Replace paper-count accumulation with claim/evidence/decision accumulation.
- Use active learning for ranking and triage, not autonomous exclusion or stopping.
- Separate discovery, verification, synthesis, and implementation authorization.

HOLD:
- Fully autonomous literature search completeness claims.
- Fully automated full-text extraction without audit.
- Vendor benchmark ranking without identical controlled protocols.
- Automatic promotion of research claims into AUREN design.

## 9. Primary sources and references

1. Adam et al. (AHRQ, 2025), Machine Learning Tools To (Semi-)Automate Evidence Synthesis: A Rapid Review and Evidence Map, 2025 Update.
   https://www.ncbi.nlm.nih.gov/sites/books/NBK620201/
2. Bolaños et al. (2024), Artificial intelligence for literature reviews: opportunities and challenges, Artificial Intelligence Review.
   https://link.springer.com/article/10.1007/s10462-024-10902-3
3. Sousa et al. (2026), The landscape of artificial intelligence tools and platforms for evidence synthesis: a scoping review, Systematic Reviews.
   https://link.springer.com/article/10.1186/s13643-025-02842-y
4. Page et al. (2021), The PRISMA 2020 statement, BMJ.
   https://www.bmj.com/content/372/bmj.n71
5. Rethlefsen et al. (2021), PRISMA-S: an extension to the PRISMA Statement for Reporting Literature Searches in Systematic Reviews.
   https://pmc.ncbi.nlm.nih.gov/articles/PMC7839230/
6. Campbell Collaboration (2024), Searching for studies: A guide to information retrieval for Campbell systematic reviews.
   https://journals.sagepub.com/doi/10.1002/cl2.1433
7. ASReview project and software.
   https://github.com/asreview/asreview
8. When to stop reviewing: validation of stop criteria in ASReview (2026).
   https://pubmed.ncbi.nlm.nih.gov/42106619/
9. OpenAlex API reference.
   https://help.openalex.org/api/
10. Crossref REST API.
    https://www.crossref.org/documentation/retrieve-metadata/rest-api/
11. Semantic Scholar Academic Graph and Recommendations APIs.
    https://api.semanticscholar.org/api-docs
    https://api.semanticscholar.org/api-docs/recommendations

## 10. Limitations

- This document is a proposed research operating method, not a completed systematic review of every literature-review tool.
- Search indexes have different coverage, metadata quality, and update latency.
- Search-result ranking and citation counts are discovery aids, not evidence-quality ratings.
- AI screening and extraction performance varies by domain, corpus, language, and model configuration.
- The AHRQ performance figures are medians across included studies, not guaranteed AUREN performance.
- The proposed weekly/monthly/quarterly cadence and priority formula are operational hypotheses to pilot, not established universal standards.
- No runtime, code, schema, or main-branch change is included.
