# Automation

## Intended pipeline
Schedule/trigger → query existing records → discover candidate sources → fetch permitted metadata/content → normalize identifiers → deduplicate → extract claims/evidence → validate provenance → generate proposed changes → run tests → save reviewable artifacts.

## Current status
DESIGN ONLY. No scheduled workflow, crawler, hosted service, MCP server, or background process has been installed or activated by this repository scaffold.

## Safe rollout
1. Manual, read-only research runs.
2. Reproducible scripts with fixture-based tests.
3. Scheduled read-only ingestion with bounded quotas.
4. Human-reviewed write proposals.
5. Narrowly scoped automated writes only after reliability and security tests.

Do not automatically merge, publish, delete, or spend money.
