import sqlite3, tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tools.auren_migrate import migrate_database, CORE_SCHEMA

V3_SCHEMA = Path(__file__).parent / "fixtures" / "auren_schema_v3.sql"

def latest_core_version():
    probe = sqlite3.connect(":memory:")
    try:
        probe.executescript(CORE_SCHEMA.read_text(encoding="utf-8"))
        return probe.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
    finally:
        probe.close()
from tools.auren_authorization import init_authorization_schema, issue_approval
from tools.auren_identity import local_principal_id

class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.db=self.root/"legacy.sqlite"
        self.auth_db=self.root/"approvals.sqlite"
        con=sqlite3.connect(self.db)
        con.executescript(V3_SCHEMA.read_text(encoding="utf-8"))
        self.assertEqual(con.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0], 3)
        con.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('claim-keep','preserve me','UNVERIFIED')")
        con.commit(); con.close()

    def tearDown(self):
        self.tmp.cleanup()

    def issue_migration_token(self, backup):
        db=str(self.db.resolve())
        backup=str(backup.resolve())
        now=datetime.now(timezone.utc)
        con=sqlite3.connect(self.auth_db)
        init_authorization_schema(con)
        token=issue_approval(
            con, approved_by="test-only", actor_id=local_principal_id(),
            action="db.migrate", resource=db,
            parameters={"db":db,"backup":backup},
            issued_at=now.isoformat().replace("+00:00","Z"),
            expires_at=(now+timedelta(minutes=5)).isoformat().replace("+00:00","Z"),
        )
        con.close()
        return token

    def migrate(self, backup):
        token=self.issue_migration_token(backup)
        return migrate_database(self.db,backup,approval_db=self.auth_db,approval_token=token)

    def test_v3_backup_first_migration_preserves_rows_and_adds_current_sync_schema(self):
        backup=self.root/"before.sqlite"
        result=self.migrate(backup)
        self.assertEqual(result["status"],"MIGRATED")
        self.assertEqual(result["after_versions"],{"core":latest_core_version(),"sync":4})
        self.assertTrue(backup.is_file())
        con=sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT claim_text FROM claims WHERE claim_id='claim-keep'").fetchone()[0],"preserve me")
        self.assertEqual(con.execute("SELECT COUNT(*) FROM sync_outbox").fetchone()[0],0)
        self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0],"ok")
        con.close()
        old=sqlite3.connect(backup)
        self.assertIsNone(old.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sync_outbox'").fetchone())
        old.close()

    def test_failed_validation_restores_exact_pre_migration_schema_and_data(self):
        backup=self.root/"rollback.sqlite"
        token=self.issue_migration_token(backup)
        def fail(_conn):
            raise RuntimeError("injected post-migration failure")
        with self.assertRaisesRegex(RuntimeError,"injected"):
            migrate_database(self.db,backup,approval_db=self.auth_db,approval_token=token,before_validate=fail)
        con=sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT claim_text FROM claims WHERE claim_id='claim-keep'").fetchone()[0],"preserve me")
        self.assertIsNone(con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sync_outbox'").fetchone())
        self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0],"ok")
        con.close()
        self.assertTrue(backup.is_file())

    def test_existing_backup_is_never_overwritten(self):
        backup=self.root/"keep.sqlite"
        backup.write_bytes(b"do-not-overwrite")
        with self.assertRaises(FileExistsError):
            migrate_database(self.db,backup,approval_db=self.auth_db,approval_token="not-used")
        self.assertEqual(backup.read_bytes(),b"do-not-overwrite")

    def test_missing_authorization_fails_before_backup_or_schema_change(self):
        backup=self.root/"unauthorized.sqlite"
        with self.assertRaisesRegex(PermissionError,"--auth-db"):
            migrate_database(self.db,backup)
        self.assertFalse(backup.exists())
        con=sqlite3.connect(self.db)
        self.assertIsNone(con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sync_outbox'").fetchone())
        con.close()

    def test_invalid_token_fails_before_backup_or_schema_change(self):
        backup=self.root/"invalid-token.sqlite"
        auth=sqlite3.connect(self.auth_db)
        init_authorization_schema(auth)
        auth.close()
        with self.assertRaisesRegex(Exception,"approval token is unknown"):
            migrate_database(self.db,backup,approval_db=self.auth_db,approval_token="not-a-valid-token")
        self.assertFalse(backup.exists())
        con=sqlite3.connect(self.db)
        self.assertIsNone(con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sync_outbox'").fetchone())
        con.close()

    def test_approval_ledger_cannot_be_migration_target(self):
        backup=self.root/"target.sqlite"
        with self.assertRaisesRegex(ValueError,"approval ledger must be separate"):
            migrate_database(self.db,backup,approval_db=self.db,approval_token="unused")
        self.assertFalse(backup.exists())

    def test_missing_approval_ledger_is_not_created_implicitly(self):
        backup=self.root/"missing-ledger-backup.sqlite"
        auth=self.root/"missing-ledger.sqlite"
        with self.assertRaisesRegex(FileNotFoundError,"does not exist"):
            migrate_database(self.db,backup,approval_db=auth,approval_token="unused")
        self.assertFalse(auth.exists())
        self.assertFalse(backup.exists())

if __name__=="__main__":
    unittest.main()
