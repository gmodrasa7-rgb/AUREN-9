# Living Research Continuity and Evidence Surveillance v1.0

**Date:** 2026-12-20  
**Status:** RESEARCH NOTE / OPERATING DESIGN / NOT AN AUTOMATED SERVICE  
**Owner:** AUREN-9 research continuity layer  
**Applies to:** AUREN-9, OCP (rgbm-lab-improvements), Project Intersection (rgbm-lab), and privacy-safe public integration (AUREN-All).

## 1. Purpose

Make research cumulative, auditable, resumable, and sustainable across sessions. The objective is not to maximize search volume. It is to reduce repeated work and prevent loss of source provenance, negative results, prior decisions, unresolved questions, and causal links between research artifacts.

This note supplements existing AUREN-9 discovery, adjudication, execution-ledger, and IVS-0R contracts. It does not replace domain-project canonical documents.

## 2. Canonical ownership and publication boundary

- `AUREN-9`: private implementation, source discovery, evidence/claim ledger, execution receipts, continuity operations.
- `rgbm-lab-improvements`: OCP research canonical ownership and OCP-specific conclusions.
- `rgbm-lab`: Project Intersection canonical ownership and ICM/RGBM research.
- `AUREN-All`: public, privacy-safe architecture and integration summaries only.
- Google Drive: independent private backup target for user-controlled AUREN snapshots; GitHub source history is not a substitute for a verified Drive backup.

Never copy raw conversations, personal records, private databases, credentials, or unlicensed full text into public repositories. A summary is not a source original. A public mirror is not proof of private backup completion.

## 3. Evidence basis from external research

1. Cochrane Handbook, Chapter 21, *Living systematic reviews*, Version 6.5.1 (2026): living reviews repeatedly search, screen, and incorporate evidence; search frequency should follow evidence velocity. It describes at least quarterly searches as a general baseline for suitable living reviews, with monthly updates common. It also documents maintenance burden and failures to sustain updates.  
   https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-21
2. Elliott et al., *Living systematic review: 1. Introduction—the why, what, when, and how* (2017): a living review is a continuously updated evidence synthesis, not merely a static review with occasional edits.  
   https://www.sciencedirect.com/science/article/pii/S0895435617306364
3. *A Beginner's Guide to Conducting Reproducible Research* (2020): preserve raw data, maintain separate backups, organize research products, and use version control to reconstruct historical states.  
   https://esajournals.onlinelibrary.wiley.com/doi/full/10.1002/bes2.1801
4. Oxford University, *Data handling and acquisition*: documentation and metadata enable interpretation, verification, and reuse; records should preserve dataset history and edits.  
   https://www.ox.ac.uk/research/support/data-computing/research-data/managing-research-data/data-handling-and
5. *Ten simple rules for open human health research* (2020): reproducibility requires scrutiny of data and methods; FAIR principles improve findability, accessibility, interoperability, and reuse.  
   https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1007846
6. *How to update a living systematic review and keep it alive during a pandemic: a practical guide* (2023): pre-plan update workload, check for existing reviews/registries, deduplicate records, retain structured screening decisions, and account for repeated-analysis risks.  
   https://link.springer.com/article/10.1186/s13643-023-02325-y

### Interpretation and limits

- The quarterly cadence is a methodological reference for suitable living reviews, not a universal requirement for every AUREN topic.
- High-velocity topics (AI releases, software/security, active policy) need more frequent surveillance; slow-moving foundational topics need less frequent searches.
- Search frequency alone does not ensure quality. Screening, source appraisal, versioning, and conclusion-impact assessment are required.
- Evidence synthesis can itself introduce bias: repeated significance testing, source dependence, publication bias, preprint/published duplicates, and selective update behavior must be checked.
- No claim is upgraded merely because multiple search results repeat it.

## 4. Sustainable surveillance schedule

Use an adaptive schedule, recorded per research topic:

| Topic velocity | Default search interval | Trigger for immediate review |
|---|---:|---|
| Rapid / safety-critical / fast-changing technical | Weekly | New standard, incident, release, retraction, or contradictory primary result |
| Active research frontier | Monthly | High-quality new paper, replication, benchmark, or competing method |
| Moderate / foundational | Quarterly | Material new evidence or changed assumptions |
| Dormant / low-change | Every 6–12 months | New evidence, external challenge, or planned decision |

These are AUREN operating defaults, not claims that the literature mandates these exact intervals. Every topic must store its chosen interval, rationale, last successful search, next due date, and maintenance burden. Missed runs are recorded as missed, never silently represented as completed.

## 5. Required research record

Each research cycle must preserve:

- stable `research_id`, cycle ID, date/time, topic, owner, and canonical repository/path;
- exact search strings, search engines/databases, filters, date ranges, languages, and search date;
- sources found, sources opened/read, inaccessible sources, and failed searches separately;
- stable identifiers (DOI, arXiv ID, URL, commit SHA, version, publication date);
- source type and status: primary study, systematic review, preprint, standard, official documentation, implementation, community report;
- claim-to-source links with SUPPORTS / CONTRADICTS / QUALIFIES;
- study/design quality, population/scope, limitations, funding/conflicts where available;
- duplicate/preprint-to-publication relationships and retraction/correction status;
- competing hypotheses and explicit falsification tests;
- conclusions changed, unchanged, narrowed, strengthened, weakened, superseded, or unresolved;
- negative findings, null results, search gaps, and unverified items;
- reviewer decision, reason, and evidence references;
- immutable source snapshot metadata or content hash where lawful and technically available.

Do not store full copyrighted papers where a lawful citation, metadata, abstract, or licensed copy is sufficient.

## 6. Evidence and conclusion state machine

Use existing AUREN epistemic states: `OBSERVED`, `CONFIRMED`, `INFERRED`, `HYPOTHESIS`, `UNVERIFIED`, `REFUTED`, `SUPERSEDED`.

Add cycle-level outcomes without overwriting claim states:

- `NO_NEW_EVIDENCE`
- `NEW_EVIDENCE_NO_CONCLUSION_CHANGE`
- `CONCLUSION_CHANGED`
- `SEARCH_INCOMPLETE`
- `ACCESS_BLOCKED`
- `REVIEW_BACKLOG`

A new result can alter a claim only after checking source independence, methodological quality, applicability, contradictory evidence, and the claim's original scope. Keep old conclusions and link the superseding decision to the new evidence.

## 7. IVS-0R gates for each material update

**G0 — Recovery:** read canonical index, prior continuity entrypoint, open work, prior failures, and last cycle record.

**G1 — Search integrity:** record exact queries, source systems, time window, search failures, and duplicate handling. A search with missing scope is incomplete.

**G2 — Evidence integrity:** verify source identity, publication/version, primary-source status, DOI/commit/official URL, and retraction/correction state where applicable.

**G3 — Adversarial review:** search independently for counterevidence; test at least one plausible competing explanation; preserve null and negative results.

**G4 — Lineage integrity:** every material claim links to source IDs and every changed conclusion links to the previous version and the evidence that changed it.

**G5 — Reproducibility:** preserve methods, queries, data/code versions, environment, and executable test artifacts when applicable.

**G6 — External persistence:** after a repository or backup write, fetch the exact object and compare identifier, revision, and content digest. A write response alone is not persistence proof.

Use PASS / FAIL / INDETERMINATE exactly as defined by the existing IVS-0R standard. Missing external verification is INDETERMINATE, not PASS.

## 8. Workload control and sustainability

- Prioritize topics by decision impact, uncertainty, evidence arrival rate, and feasible maintenance capacity.
- Search in batches; deduplicate before screening; triage metadata before full-text review.
- Reuse a source record across projects, but preserve each project's independent interpretation and canonical ownership.
- Do not re-read every source each cycle. Re-open sources when metadata changes, claims are challenged, or a conclusion depends on a passage not yet verified.
- Keep a bounded queue with explicit next actions and stop conditions.
- When backlog exceeds capacity, lower low-priority topic frequency transparently; never fabricate a completed review.
- Automate metadata retrieval and reminders only after tests, rate-limit controls, error logging, and human adjudication are in place.
- Scheduled discovery, automatic claim extraction, automatic semantic verification, and always-on operation remain separate capabilities; do not imply they are active unless independently demonstrated.

## 9. Metrics

Report counts and denominators, never unsupported quality scores:

- search coverage: sources screened / records retrieved;
- deduplication rate: duplicate records / records retrieved;
- source verification rate: sources verified / sources selected;
- claim traceability: material claims with source links / material claims;
- counterevidence coverage: material claims with independent counterevidence search / material claims;
- update latency: days from eligible evidence publication to review;
- conclusion-change rate: changed material conclusions / reviewed conclusions;
- backlog age: oldest unreviewed eligible record;
- persistence match rate: matching read-backs / persistence attempts;
- recovery rate: resumed cycles retaining history / eligible interrupted cycles.

Mark metrics UNKNOWN when numerator, denominator, or observation window is unavailable. These metrics do not by themselves measure truth or research impact.

## 10. First operational sequence

1. Use the existing OCP and Project Intersection continuity entrypoints; do not recreate their contents.
2. Recover the outstanding 2025 and January–July 2026 originals and preserve the current NOT_RECOVERED status until obtained.
3. Link OCP, PI, and AUREN research records through stable source/claim/research IDs without merging their canonical conclusions.
4. Run a baseline cycle for one active topic and record exact queries, results, failures, counterevidence, and next review date.
5. Validate the record against IVS-0R G0–G6 and perform external read-back.
6. Only after successful baseline operation, consider implementing a scheduled discovery workflow. Scheduling is not a substitute for review or verification.

## 11. Search log for this note

**Search date:** 2026-12-20  
**Queries used:**
- `research provenance evidence ledger reproducible research version control systematic review living review best practices`
- `living systematic reviews update methodology evidence surveillance reproducibility data provenance`

**Sources opened at search-result level:** Cochrane Handbook Chapter 21; reproducible research guide; Oxford research-data guidance; PLOS open research guidance; practical living-review update guide; Elliott et al. 2017 introduction.

**Limitations:** This was a targeted methods search, not a comprehensive systematic review. It did not exhaustively search Scopus, Web of Science, PubMed, IEEE Xplore, ACM Digital Library, or all relevant GitHub repositories. No quantitative meta-analysis was performed. Search-result summaries were used for initial synthesis; source-level full-text verification remains required before treating detailed methodological claims as fully audited.

## 12. Relationship to existing AUREN contracts

This note supplements, and must be read with:

- `docs/EXECUTION_AND_EVIDENCE_CONTRACT_v1.md`
- `research/IVS-0R_INDEPENDENT_VERIFICATION_v1.md`
- `research/DISCOVERY.md`
- `research/ADJUDICATION.md`
- `AGENTS.md`

No existing canonical schema, database, branch, or project conclusion is modified by this research note.
