# Automation status

## Implemented
- SQLite schema v3 and local knowledge-base CLI.
- Bounded OpenAlex/Crossref metadata discovery into PENDING candidates.
- Explicit candidate accept/reject.
- Rule-based claim-evidence adjudication proposals.
- Explicit human accept/reject of proposals; no automatic claim-status changes.
- GitHub Actions CI for unit tests and Python compilation.

## Not implemented
- Scheduled discovery.
- LLM/NLI evidence interpretation.
- Automatic extraction of claims and evidence from full texts.
- MCP or ChatGPT synchronization.
- Hosted database/background service.

## Safe rollout
1. Run discovery manually at low volume.
2. Review source metadata and status.
3. Link evidence to claims with precise locators.
4. Generate adjudication proposals and inspect all limitations.
5. Only then explicitly update claim status with a reason and evidence references.
6. Add source-independence, study-quality, and benchmark evaluation before any automated decisions.
7. Keep scheduled execution read-only until rate limits, failure recovery, and database backups are tested.

Never commit API keys, private emails, or sensitive user data.
