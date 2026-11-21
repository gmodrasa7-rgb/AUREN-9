"""Shared read-only SQLite schema-history preflight for all AUREN entry points."""
import sqlite3
from pathlib import Path

def preflight_schema_history(db_path):
    """Read-only guard: refuse unknown or conflicting SQLite schema histories."""
    path=Path(db_path)
    if not path.is_file() or path.stat().st_size==0:
        return
    uri=path.resolve().as_uri()+'?mode=ro'
    try:
        con=sqlite3.connect(uri,uri=True)
        try:
            tables={row[0] for row in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
            if not tables:
                return
            if 'schema_migrations' not in tables:
                raise SystemExit(
                    'refusing initialization: existing database has tables but no '
                    'schema_migrations history; inspect and back up it before upgrade'
                )
            rows=con.execute(
                'SELECT version,description FROM schema_migrations ORDER BY version'
            ).fetchall()
        finally:
            con.close()
    except sqlite3.DatabaseError as exc:
        raise SystemExit(f'refusing initialization: cannot safely inspect database: {exc}')
    if not rows:
        raise SystemExit(
            'refusing initialization: schema_migrations exists but has no recorded versions'
        )
    expected={
        1:'Initial AUREN schema: provenance, claims, evidence, memory, task state, evaluation and FTS5',
        2:'Add bounded source discovery candidates and ingestion run audit records',
        3:'Add auditable claim-evidence adjudication proposals; no automatic truth promotion',
        4:'Add explicit human-reviewed candidate-to-source promotion with revision tracking',
    }
    versions=[]
    for version,description in rows:
        versions.append(version)
        if version not in expected:
            raise SystemExit(
                f'refusing initialization: unsupported schema migration version {version}; '
                'manual lineage review is required'
            )
        if description!=expected[version]:
            raise SystemExit(
                f'refusing initialization: schema migration v{version} description conflicts '
                'with this code lineage; database was not modified'
            )
    if versions!=list(range(1,max(versions)+1)):
        raise SystemExit(
            f'refusing initialization: non-contiguous schema migration history {versions}; '
            'database was not modified'
        )

