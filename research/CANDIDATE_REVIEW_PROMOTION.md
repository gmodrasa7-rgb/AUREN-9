# AG candidate review and source promotion

## Purpose
Connect discovered community candidates to the durable source registry only after an explicit review decision. This is the boundary between discovery and the knowledge base.

## Workflow
1. Discover public community material. The connector stores a \`source_candidates\` row with provenance, bounded excerpt, raw metadata, and a body hash. Its state is \`PENDING\`.
2. Inspect the candidate's original page and validate scope, source identity, author attribution, license, revision, and evidence quality.
3. Record one explicit decision:
   - \`ACCEPTED\`: create or refresh a \`sources\` row and a \`candidate_promotions\` mapping.
   - \`REJECTED\`: retain the candidate and rationale; do not create a source.
   - \`DUPLICATE\`: retain the candidate and rationale; do not create another source.
4. Add claims and evidence separately with \`add-claim\` and \`add-evidence\`. Promotion does not automatically extract claims or declare truth.
5. Use adjudication only as a rule-based proposal. It never changes a claim's epistemic status automatically.

## Commands
\`\`\`bash
python tools/auren_kb.py init
python tools/auren_community_discovery.py list --status PENDING
python tools/auren_kb.py review-candidate --id CANDIDATE_ID --decision ACCEPTED --reason "Inspected original issue, source provenance, and relevance."
python tools/auren_kb.py review-candidate --id CANDIDATE_ID --decision REJECTED --reason "Out of scope or unsupported."
python tools/auren_kb.py review-candidate --id CANDIDATE_ID --decision DUPLICATE --reason "Same source already represented."
python tools/auren_kb.py check
\`\`\`

For Stack Exchange candidates, inspect and preserve the exact per-post CC BY-SA license and attribution fields before acceptance.

## Data and integrity rules
- \`candidate_promotions\` maps a reviewed candidate to a canonical \`sources\` record and records the accepted body revision hash and rationale.
- Acceptance requires a valid SHA-256 hash of the full source body; a hash of a truncated excerpt is not substituted for a missing full-body hash.
- Stack Exchange promotion independently revalidates the per-post license against the connector's recognized CC BY-SA 2.5/3.0/4.0 allowlist; missing or unknown license metadata is rejected even if a candidate row was inserted outside the connector.
- Canonical URL is the source identity key. Two discovery paths to the same URL reuse one source record.
- Repeating acceptance for the same accepted revision is idempotent.
- If an upstream revision changes, the discovery connector returns the candidate to \`PENDING\`; a new acceptance updates the existing source record and appends a before/after event.
- A source marked \`RETRACTED\`, \`UNAVAILABLE\`, or \`SUPERSEDED\` cannot be silently reactivated by candidate acceptance.
- A previously accepted candidate whose source became \`CORRECTED\` may be explicitly re-reviewed with a new `ACCEPTED` decision and rationale; this is not an idempotent no-op. Retracted, unavailable, and superseded sources remain blocked.
- Rejecting or marking duplicate a candidate that previously promoted a source marks that source \`CORRECTED\`, so it no longer contributes to active evidence tally.
- Adjudication excludes candidate-backed sources unless the candidate remains \`ACCEPTED\` at the same revision hash and the source content hash matches that revision.
- If multiple discovery candidates map to one canonical source URL, every mapped candidate must remain \`ACCEPTED\` at the same source revision; one pending, rejected, duplicate, or changed mapping makes the source ineligible for adjudication until resolved.
- \`change_events\` is append-only. Candidate review, source refresh, and source status changes are auditable.
- The \`check\` command includes candidate and promotion counts and validates database integrity.

## Non-goals
- No automatic claim extraction, claim confirmation, or epistemic-status changes.
- No automatic acceptance based on votes, stars, answer acceptance, author reputation, or model confidence.
- No silent replacement or deletion of prior evidence.
- No assumption that a closed issue, merged pull request, or accepted Stack Overflow answer is necessarily correct.
- No automatic source reactivation after retraction or unavailability.

## Known integration boundary
The GitHub Issues and Stack Exchange connectors reset changed candidates to \`PENDING\` and, when schema migration v4 has created \`candidate_promotions\`, immediately mark any previously promoted source \`CORRECTED\` with an audit event. They safely skip this optional table check on older schema versions where no candidate could yet have been promoted. The adjudicator independently excludes candidate-backed sources unless all mapped candidates remain accepted at the exact promoted revision.
