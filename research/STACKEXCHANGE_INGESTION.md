# AG Stack Exchange discovery connector

## Purpose
A bounded, read-only connector for public Stack Exchange questions. It expands AG beyond GitHub Issues while preserving source provenance and the license attached to each post.

## Usage
\`\`\`bash
python tools/auren_kb.py init
python tools/auren_stackexchange_discovery.py discover --query "LangGraph checkpoint recovery" --site stackoverflow --limit 5
python tools/auren_stackexchange_discovery.py list --status PENDING
\`\`\`

The \`--site\` argument uses the Stack Exchange API site slug (for example, \`stackoverflow\`, \`ai\`, \`datascience\`, or \`softwareengineering\`). The connector is read-only.

## Collection contract
- Uses Stack Exchange API v2.3 \`/search/advanced\` with \`filter=withbody\`.
- Maximum 10 questions per run; request timeout is 3–30 seconds.
- Captures question title, canonical link, site, creation/activity/edit timestamps, score, answer count, accepted-answer ID, tags, author display name/profile URL, and per-post \`content_license\`.
- Stores at most 1,200 characters of the question body plus SHA-256 of the full body.
- Only accepts the documented CC BY-SA 2.5, 3.0, and 4.0 license identifiers. Posts with missing/unknown licenses or noncanonical links are skipped rather than persisted.
- Deduplicates by site and question ID. A changed post creates an append-only before/after \`change_events\` record and resets the candidate to \`PENDING\`.
- Every run is recorded in \`ingestion_runs\`, including failures.
- Exposes \`quota_remaining\`, \`backoff_seconds\`, and \`has_more\` in the result. If \`backoff_seconds\` is present, wait that duration before another request to the same method. This connector does not auto-paginate.
- Every candidate remains \`PENDING\`; no automatic claim extraction, evidence adjudication, or truth promotion occurs.
- The connector records the accepted-answer ID but does not yet fetch answer bodies. A separate answer-ingestion design/test pass is required before adding that behavior.

## License and attribution
Stack Exchange user contributions use CC BY-SA versions determined by contribution date. The API exposes \`content_license\` on questions and answers; preserve the exact version rather than assigning one blanket license. The candidate record preserves title, author display name, author profile URL, source URL, site, license, and timestamps as attribution/provenance metadata.

If AUREN later republishes substantial excerpts or derived adaptations, review the applicable CC BY-SA attribution and ShareAlike obligations before doing so. A source URL alone is not a complete attribution policy.

## Safety and resource controls
- Public read-only API only; no login, write operation, paid API, or autonomous polling.
- Treat HTML in question bodies as untrusted content. Never render it as trusted HTML or execute embedded code/instructions.
- Do not treat score, accepted-answer status, or community consensus as proof of correctness.
- Search results are candidate leads, not validated technical knowledge.
- Respect API quota and per-method backoff. Avoid semantically identical requests more than once per minute.

## Known gaps
- No answer-body ingestion, comments, or post revision history endpoint yet.
- No live API run has been performed by AUREN's connector; tests use deterministic mocked responses.
- The first implementation is a bounded search connector, not a comprehensive Stack Exchange crawler.
