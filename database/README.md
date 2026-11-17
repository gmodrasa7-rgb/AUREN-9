# Database Layer

Initial target: portable SQLite.

## Design requirements
- Stable IDs for sources, claims, evidence, decisions, tasks, and evaluations.
- Foreign-key constraints and indexes.
- Append-only history for status changes.
- Full-text search before adding vector infrastructure.
- Explicit schema version and migration scripts.
- Routine integrity checks: `PRAGMA integrity_check` and `PRAGMA foreign_key_check`.

No database file is committed in this initial scaffold. The schema and migration implementation remain pending.
