"""Read-only, fail-closed SQLite schema-history preflight for AUREN entry points."""
from pathlib import Path
import sqlite3

EXPECTED_MIGRATIONS = {
    1: "Initial AUREN schema: provenance, claims, evidence, memory, task state, evaluation and FTS5",
    2: "Add bounded source discovery candidates and ingestion run audit records",
    3: "Add auditable claim-evidence adjudication proposals; no automatic truth promotion",
    4: "Add idempotent execution tasks, append-only state events and SHA-256 evidence receipts; preserve legacy tasks table",
    5: "Persist exact resume stage for blocked tasks and enforce it in the database transition trigger",
}


def preflight_schema_history(db_path):
    """Reject unknown, conflicting, gapped, or unreadable existing DBs before schema writes."""
    path = Path(db_path)
    if not path.is_file() or path.stat().st_size == 0:
        return {"status": "NEW_OR_EMPTY", "versions": []}

    try:
        uri = path.resolve().as_uri() + "?mode=ro"
        with sqlite3.connect(uri, uri=True) as con:
            tables = {
                row[0]
                for row in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            if not tables:
                return {"status": "EMPTY_SCHEMA", "versions": []}
            if "schema_migrations" not in tables:
                raise SystemExit(
                    "SCHEMA_HISTORY_UNKNOWN: existing database has tables but no "
                    "schema_migrations history; inspect and back it up before initialization"
                )
            columns = {
                row[1] for row in con.execute("PRAGMA table_info(schema_migrations)")
            }
            if not {"version", "description"}.issubset(columns):
                raise SystemExit(
                    "SCHEMA_HISTORY_INVALID: schema_migrations lacks version/description"
                )
            rows = con.execute(
                "SELECT version, description FROM schema_migrations ORDER BY version"
            ).fetchall()
    except SystemExit:
        raise
    except sqlite3.DatabaseError as exc:
        raise SystemExit(f"SCHEMA_HISTORY_UNREADABLE: {exc}") from exc

    if not rows:
        raise SystemExit(
            "SCHEMA_HISTORY_EMPTY: schema_migrations exists without recorded versions"
        )

    seen = set()
    versions = []
    for version, description in rows:
        if not isinstance(version, int) or version < 1:
            raise SystemExit(f"SCHEMA_HISTORY_INVALID_VERSION: {version!r}")
        if version in seen:
            raise SystemExit(f"SCHEMA_HISTORY_DUPLICATE_VERSION: {version}")
        seen.add(version)
        versions.append(version)
        expected = EXPECTED_MIGRATIONS.get(version)
        if expected is None:
            raise SystemExit(
                f"SCHEMA_HISTORY_UNSUPPORTED_VERSION: {version}; manual lineage review required"
            )
        if description != expected:
            raise SystemExit(
                f"SCHEMA_HISTORY_CONFLICT: migration v{version} description differs; "
                "database was not modified"
            )

    expected_versions = list(range(1, max(versions) + 1))
    if versions != expected_versions:
        raise SystemExit(
            f"SCHEMA_HISTORY_GAP: recorded versions {versions}; expected {expected_versions}"
        )
    return {"status": "KNOWN", "versions": versions}
