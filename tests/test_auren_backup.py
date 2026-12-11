import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.auren_backup import create_backup, restore_backup, verify_backup
from tools.auren_db import EXPECTED_MIGRATIONS


class AurenBackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.sqlite"
        self.backup = self.root / "backups" / "snapshot.sqlite"
        self.restored = self.root / "restored.sqlite"
        with sqlite3.connect(self.source) as conn:
            conn.execute("CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY, description TEXT NOT NULL)")
            conn.executemany(
                "INSERT INTO schema_migrations(version,description) VALUES(?,?)",
                sorted(EXPECTED_MIGRATIONS.items()),
            )
            conn.execute("CREATE TABLE parent(id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
            conn.execute("CREATE TABLE child(id INTEGER PRIMARY KEY, parent_id INTEGER NOT NULL REFERENCES parent(id))")
            conn.execute("INSERT INTO parent VALUES(1,'persist me')")
            conn.execute("INSERT INTO child VALUES(1,1)")
            conn.execute("PRAGMA journal_mode=WAL")
        with sqlite3.connect(self.source) as conn:
            conn.execute("INSERT INTO parent VALUES(2,'committed WAL row')")

    def tearDown(self):
        self.tmp.cleanup()

    def test_online_backup_manifest_verify_and_restore_digest(self):
        created = create_backup(self.source, self.backup)
        self.assertEqual(created["integrity_check"], "ok")
        self.assertEqual(created["foreign_key_violations"], [])
        self.assertEqual(created["schema_history"]["versions"], [1, 2, 3, 4, 5])
        verified = verify_backup(self.backup)
        self.assertEqual(verified["sha256"], created["backup_sha256"])
        restored = restore_backup(self.backup, self.restored)
        self.assertEqual(restored["status"], "RESTORED_AND_VERIFIED")
        self.assertTrue(restored["digest_match"])
        self.assertEqual(restored["target_sha256"], verified["sha256"])
        with sqlite3.connect(self.restored) as conn:
            rows = conn.execute("SELECT value FROM parent ORDER BY id").fetchall()
        self.assertEqual(rows, [("persist me",), ("committed WAL row",)])

    def test_restore_refuses_existing_destination_without_mutation(self):
        create_backup(self.source, self.backup)
        self.restored.write_text("preserve existing file")
        with self.assertRaisesRegex(FileExistsError, "refusing to overwrite"):
            restore_backup(self.backup, self.restored)
        self.assertEqual(self.restored.read_text(), "preserve existing file")

    def test_corrupt_backup_is_rejected_by_digest_before_sqlite_open(self):
        create_backup(self.source, self.backup)
        with self.backup.open("ab") as stream:
            stream.write(b"corruption")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            verify_backup(self.backup)

    def test_manifest_tampering_is_detected(self):
        create_backup(self.source, self.backup)
        manifest = Path(str(self.backup) + ".manifest.json")
        content = manifest.read_text(encoding="utf-8").replace('"backup_size_bytes":', '"backup_size_bytes": 1, "ignored_size":')
        manifest.write_text(content, encoding="utf-8")
        with self.assertRaises((ValueError, KeyError)):
            verify_backup(self.backup)

    def test_legacy_unversioned_sqlite_is_backed_up_with_explicit_status(self):
        unknown = self.root / "unknown.sqlite"
        with sqlite3.connect(unknown) as conn:
            conn.execute("CREATE TABLE unrelated(value TEXT)")
            conn.execute("INSERT INTO unrelated VALUES('legacy data')")
        created = create_backup(unknown, self.backup)
        self.assertEqual(created["schema_history"]["status"], "UNVERSIONED")
        self.assertEqual(verify_backup(self.backup)["status"], "VERIFIED")

    def test_backup_refuses_existing_backup_or_manifest(self):
        self.backup.parent.mkdir(parents=True)
        self.backup.write_text("do not overwrite")
        with self.assertRaises(FileExistsError):
            create_backup(self.source, self.backup)
        self.assertEqual(self.backup.read_text(), "do not overwrite")


if __name__ == "__main__":
    unittest.main()
