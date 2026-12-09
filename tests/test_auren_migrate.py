import sqlite3, tempfile, unittest
from pathlib import Path
from tools.auren_migrate import migrate_database, CORE_SCHEMA

class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.db=self.root/"legacy.sqlite"
        con=sqlite3.connect(self.db)
        con.executescript(CORE_SCHEMA.read_text(encoding="utf-8"))
        con.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('claim-keep','preserve me','UNVERIFIED')")
        con.commit(); con.close()
    def tearDown(self): self.tmp.cleanup()
    def test_backup_first_migration_preserves_rows_and_adds_sync_schema(self):
        backup=self.root/"before.sqlite"
        result=migrate_database(self.db,backup,authorization_check=lambda: None)
        self.assertEqual(result["status"],"MIGRATED")
        self.assertEqual(result["after_versions"],{"core":3,"sync":4})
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
        def fail(_conn): raise RuntimeError("injected post-migration failure")
        with self.assertRaisesRegex(RuntimeError,"injected"):
            migrate_database(self.db,backup,before_validate=fail,authorization_check=lambda: None)
        con=sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT claim_text FROM claims WHERE claim_id='claim-keep'").fetchone()[0],"preserve me")
        self.assertIsNone(con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sync_outbox'").fetchone())
        self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0],"ok")
        con.close()
        self.assertTrue(backup.is_file())
    def test_existing_backup_is_never_overwritten(self):
        backup=self.root/"keep.sqlite"; backup.write_bytes(b"do-not-overwrite")
        with self.assertRaises(FileExistsError): migrate_database(self.db,backup)
        self.assertEqual(backup.read_bytes(),b"do-not-overwrite")

    def test_missing_authorization_fails_before_backup_or_schema_change(self):
        backup=self.root/"unauthorized.sqlite"
        with self.assertRaisesRegex(PermissionError,"trusted approval"):
            migrate_database(self.db,backup)
        self.assertFalse(backup.exists())
        con=sqlite3.connect(self.db)
        self.assertIsNone(con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sync_outbox'").fetchone())
        con.close()
\nif __name__=="__main__": unittest.main()
