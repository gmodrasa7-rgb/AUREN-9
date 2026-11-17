# Automation status

The repository now contains a working local SQLite schema and a dependency-free CLI for manual source/claim/evidence ingestion and FTS5 retrieval.

Still not implemented:
- web crawling or scheduled discovery;
- automatic claim/evidence extraction;
- GPT / ChatGPT synchronization;
- MCP server or remote database hosting;
- automated audit-event emission;
- GitHub Actions schedule.

Next safe step: add fixture-based ingestion tests, then a bounded read-only source discovery adapter. Do not enable write automation until provenance, deduplication, and rollback tests pass.
