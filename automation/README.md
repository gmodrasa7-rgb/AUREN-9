# Automation status

## Implemented
- Local SQLite schema v2.
- Manual knowledge-base CLI.
- Bounded metadata-only OpenAlex and Crossref discovery.
- Provider/query run audit records and PENDING candidate queue.
- Provider identifier deduplication and request timeouts.
- Explicit per-candidate accept/reject controls; DOI duplicates are not re-imported.
- GitHub Actions CI workflow configured for pushes, pull requests, and manual dispatch.

## Not implemented
- Scheduled research discovery.
- GPT-based evidence review or claim extraction.
- Automatic candidate acceptance.
- MCP server or ChatGPT synchronization.
- Hosted database or persistent background service.

## Safe rollout
1. Run discovery manually with a narrow query and low result limit.
2. Review candidate metadata and source quality.
3. Promote only individually reviewed candidates into formal sources.
4. Expand mocked API, malformed-response, and retry tests.
5. Enable scheduled read-only discovery only after CI is observed passing and quota behavior is reviewed.
6. Keep automated writes, publishing, and merges approval-gated.

Do not put API keys or personal email addresses in the repository. Optional credentials belong in environment variables or GitHub Actions secrets.
