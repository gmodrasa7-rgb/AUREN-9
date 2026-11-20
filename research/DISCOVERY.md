# AUREN Source Discovery

## Capability
`tools/auren_discovery.py` performs bounded metadata-only discovery from OpenAlex and Crossref. Results enter `source_candidates` with `PENDING` status; discovery never treats them as verified sources.

## Curated AI engineering source directory
Use [AI Programmer & Engineering Research Sources](AI_PROGRAMMER_ENGINEERING_SOURCES_2026-11-20.md) for official developer forums, AI engineering communities, open-source implementation repositories, software-engineering Q&A, research archives, and security/standards references.

Important distinction: the directory is a manually curated set of research entry points, not an active crawler or a verified evidence corpus. Forum and social posts are leads/anecdotes; validate material claims against primary documentation, code/tests, peer-reviewed research, or independent reproduction. Archived and stale projects must be labelled accordingly. The Korean-language Arca.live Alpaca channel and Arca channel directory are included as community leads; AI chat and one-person developer channels must be resolved by their current directory entries rather than guessed slugs. User posts remain anecdotal until independently corroborated.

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
- Community discussions are not automatically ingested or treated as confirmed evidence.

## Not yet implemented
Cross-provider DOI reconciliation in the pending queue, automated source quality scoring, scheduled runs, claim extraction, GPT/MCP integration, remote synchronization, and automated ingestion of developer forums or community platforms.
