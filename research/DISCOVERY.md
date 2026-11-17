# AUREN Source Discovery

## Current capability
`tools/auren_discovery.py` performs bounded metadata-only discovery from OpenAlex and Crossref. It stores results in `source_candidates` with status `PENDING`; it does not promote candidates into verified `sources`.

## Usage
```bash
python tools/auren_kb.py init
python tools/auren_discovery.py discover --query "agent memory" --provider all --limit 10
python tools/auren_discovery.py list --status PENDING --limit 20
```

Each provider is capped at 25 results per run. Requests use timeouts and sequential calls. No API key is required for a small OpenAlex first-page test or public Crossref access. Optional environment variables: `OPENALEX_API_KEY` (free key for higher limits/paging) and `CROSSREF_MAILTO` (contact email for polite pool). Never commit keys or personal contact details.

## Data governance
- Metadata only; no bulk full-text downloads.
- Every discovery run is recorded in `ingestion_runs`, including failures.
- Candidates are deduplicated by provider + provider identifier.
- All new records remain PENDING for human/evidence review.
- Discovery does not establish truth, quality, peer-review status, or licensing permission to redistribute full text.
- OpenAlex and Crossref rate limits and terms must be respected.

## Not yet implemented
Automated candidate acceptance, DOI cross-provider merge, scheduled runs, web crawling, claim extraction, GPT/MCP integration, and remote synchronization.
