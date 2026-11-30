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

The protocol uses the Case-Based Reasoning cycle (retrieve, reuse, revise, retain), requires original-source and counterexample checks, distinguishes direct from conditional or merely analogical matches, records transfer conditions and limitations, and preserves failed cases. It does not equate search results with verified evidence or declare literature saturation from a fixed result count.

The protocol is currently a human-applied procedure. The baseline CLI remains bounded metadata discovery plus explicit PENDING review; automated case similarity, full-text assessment, citation-network expansion, and automatic solution transfer are not implemented.

## Adaptive research sessions

A separate Draft PR proposes an auditable research-session ledger with query roles/history, result fingerprints, manual study keys, citation links, and review diagnostics. Until merged, these session commands are not part of the main-branch implementation. See the open Draft PR for its exact implementation and validation boundary.
