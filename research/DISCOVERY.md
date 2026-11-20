# AUREN Source Discovery

## Capability
`tools/auren_discovery.py` performs bounded metadata-only discovery from OpenAlex and Crossref. Results enter `source_candidates` with `PENDING` status; discovery never treats them as verified sources.

## Usage
```bash
python tools/auren_kb.py init
python tools/auren_discovery.py discover --query "agent memory" --provider all --limit 10
python tools/auren_discovery.py list --status PENDING --limit 20
python tools/auren_discovery.py accept --candidate-id cand_ID
python tools/auren_discovery.py reject --candidate-id cand_ID
```

Each provider is capped at 25 results per run. Requests have bounded timeouts and are sequential. OpenAlex supports small basic requests without a key; a free API key increases quota and supports deeper paging. Crossref public REST access requires no registration; `CROSSREF_MAILTO` is optional but recommended for its polite pool. Optional environment variables: `OPENALEX_API_KEY`, `CROSSREF_MAILTO`. Never commit keys or personal contact details.

## Review controls
- `list` shows only a selected review state.
- `accept` promotes one PENDING candidate into the formal `sources` table.
- `reject` rejects one PENDING candidate.
- If the DOI already exists in formal sources, acceptance marks the candidate DUPLICATE and preserves the existing source.
- Provider + provider identifier deduplication prevents repeated insertion from the same index.

## Data governance
- Metadata only; no bulk full-text downloads.
- Every provider attempt is recorded in `ingestion_runs`, including failures.
- Candidates remain PENDING until an explicit review command is used.
- Metadata discovery does not establish truth, peer-review status, research quality, or licensing permission to redistribute full text.
- Respect provider rate limits, terms, and correction/retraction notices.

## Not yet implemented
Cross-provider DOI reconciliation in the pending queue, automated source quality scoring, scheduled runs, claim extraction, GPT/MCP integration, and remote synchronization.

## Problem- and direction-triggered prior-art review

When a new problem, failure, research direction, or improvement candidate appears, first retrieve structurally similar prior cases before designing a new solution. Use the documented [Prior-Art Case Review Protocol](PRIOR_ART_CASE_REVIEW_PROTOCOL_KO.md).

The protocol applies a Case-Based Reasoning cycle (retrieve, reuse, revise, retain), requires original-source and counterexample checks, distinguishes direct from conditional or merely analogical matches, records transfer conditions and limitations, and preserves failed cases. It does not equate search results with verified evidence or declare literature saturation from a fixed result count.

The protocol is currently a human-applied procedure. It does not automate case similarity, full-text assessment, citation-network expansion, or solution transfer. These capabilities must not be inferred from the presence of the document.

## Adaptive research sessions (schema v4; resolution ledger schema v5; source-lineage links schema v6)

`tools/auren_research.py` adds an auditable session ledger. It records the research question, decomposed query roles, provider, execution status, result counts, canonical DOI/URL fingerprints, manually assigned study keys, evidence roles, and explicit citation/study-report links.

Example:
```bash
python tools/auren_research.py create --question "Does method X improve outcome Y?" --scope "Population and date range"
python tools/auren_research.py add-query --session SESSION_ID --query "method X outcome Y" --provider openalex --role DISCOVERY
python tools/auren_research.py record-result --session SESSION_ID --query-id QUERY_ID --provider openalex --doi "10.xxxx/example" --title "Paper title" --relevance RELEVANT --evidence-role SUPPORTS
python tools/auren_research.py finish-query --query-id QUERY_ID --status EXECUTED --results 12 --new-results 8
python tools/auren_research.py report --session SESSION_ID
```

Query roles include discovery, synonym expansion, backward/forward citation tracking, counter-evidence, alternative hypotheses, and validation. Duplicate DOI/URL records within a session are not inserted twice. Study keys and `SAME_STUDY_REPORT` links are explicit human annotations; the tool does not infer that different papers are independent studies.

Result rows must be recorded while their query is still `PLANNED`; finalize the query only after its result ingestion is complete. `result_count` and `new_result_count` are caller/provider-reported search totals and are not incremented by each manually recorded row. The result table is the separate count of unique session records.

Failed, partial, and skipped attempts remain in history. Resolve them explicitly after a successful retry or a documented scope decision:
```bash
python tools/auren_research.py resolve-query --query-id FAILED_QUERY_ID --resolution RETRIED --replacement-query-id SUCCESSFUL_QUERY_ID --reason "Retry completed successfully"
python tools/auren_research.py resolve-query --query-id SKIPPED_QUERY_ID --resolution NOT_APPLICABLE --reason "Outside declared research scope"
```
A `RETRIED` resolution requires a same-session replacement query with `EXECUTED` status. A `NOT_APPLICABLE` resolution is valid only for a `SKIPPED` attempt. Resolution records are append-only; the original failed/skipped attempt is never deleted or rewritten. The stopping report counts only unresolved failed/partial/skipped attempts as blockers. The two marginal-yield records are selected by actual `executed_at`, not query creation order.

The report emits `CONTINUE_SEARCH` or `REVIEW_FOR_STOPPING`. `REVIEW_FOR_STOPPING` is only a workflow prompt. It is not evidence of search saturation, completeness, scientific validity, or independent corroboration. Query/result records are audit data and do not automatically promote sources or claims.

## Web-first research strategy and efficiency controls

Use [WEB_FIRST_RESEARCH_STRATEGY_KO.md](WEB_FIRST_RESEARCH_STRATEGY_KO.md) for the evidence-backed workflow. Search roles include discovery, synonym expansion, backward/forward citation tracking, counter-evidence, alternative hypotheses, and validation.

The research-session CLI now:
- Suppresses only exact normalized duplicates for the same session, role, and provider; semantic variants are retained.
- Preserves URL path case, query ordering, duplicate parameters, and port when fingerprinting URLs to reduce false deduplication.
- Emits a conservative `REVIEW_FOR_STOPPING` prompt only after required role coverage, successful query completion, reviewed relevant results, no unresolved records, and two latest successful zero-new-record query records.
- Treats the prompt as a human review request, never as proof of saturation. Query counts are caller/ingestion-reported, not independently verified.

## Limits and safeguards

- The current OpenAlex/Crossref discovery tool remains bounded metadata discovery; the adaptive session ledger does not yet automate browser crawling, citation API expansion, semantic query generation, or full-text extraction.
- Result relevance, evidence direction, and study identity require review; never treat metadata similarity as proof.
- Search stopping remains a human-reviewed decision.
- No scheduled jobs, external publication, automatic merges, or paid services are enabled.

### Direct provider-to-session integration

Create a query whose provider is `openalex`, `crossref`, or `all`, then run discovery with both `--session` and `--query-id`. Results are written to the existing PENDING source-candidate queue and the research session ledger in the same discovery pass. DOI fingerprints deduplicate records across OpenAlex and Crossref within that session. The query is finalized as `EXECUTED`, `PARTIAL`, or `FAILED`; provider-specific errors remain in the query record.

```bash
python tools/auren_research.py add-query --session SESSION_ID --query "topic and counter evidence" --provider all --role DISCOVERY
python tools/auren_discovery.py discover --query "topic and counter evidence" --provider all --limit 10 --session SESSION_ID --query-id QUERY_ID
python tools/auren_research.py report --session SESSION_ID
```

The discovery integration records metadata only. It does not fetch full text, assess study quality, classify evidence direction, or establish independent replication. Those steps remain explicit review tasks.

## Integration and release boundary

This coordinated branch combines the adaptive research-session implementation from Draft PR #2 with the standalone prior-art protocol proposed in Draft PR #5. The protocol file is additive; the README and this guide are reconciled so the workflow is described once and the stale statement that the session ledger is a separate, unrelated proposal is removed.

The combined branch is still a review candidate. The main branch remains unchanged until a separately authorized merge. Neither the documentation nor the session ledger proves literature saturation, truth, independent replication, or improved model capability.


## End-to-end source lineage (schema v6)

The discovery path now preserves explicit, append-only links across the three records:

1. A provider result is inserted into `source_candidates` for human review.
2. When the same discovery run is attached to a research session, its deduplicated `research_results` row is linked to the provider candidate in `research_result_candidate_links`. If OpenAlex and Crossref return the same DOI, one session result may link to both provider candidates.
3. When a candidate is explicitly accepted, `source_candidate_source_links` connects it to the canonical `sources` record. If the DOI already exists, the candidate is marked `DUPLICATE` and linked to the existing source instead of creating another source.

This enables the trace: research session/query → result → candidate/provider metadata → accepted canonical source. Link rows are append-only and protected against UPDATE/DELETE. A discovery result is still not a verified source; only explicit candidate review creates or resolves the canonical source link. Claim/evidence adjudication remains a separate explicit step and is not inferred from discovery.

Schema v6 adds link tables without rewriting or deleting v1–v5 records. Existing databases are upgraded when the normal schema initialization runs. The migration is covered by a synthetic v4-to-v6 regression test; production database migration has not been run as part of this branch work.
