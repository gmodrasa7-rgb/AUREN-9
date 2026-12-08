import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.auren_backup import create_backup, restore_backup, verify_backup
ROOT = Path(__file__).resolve().parents[1]


class BackupRestoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.sqlite"
        con = sqlite3.connect(self.source)
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE parent(id INTEGER PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE child(id INTEGER PRIMARY KEY, parent_id INTEGER NOT NULL REFERENCES parent(id));
            INSERT INTO parent VALUES(1, 'persisted');
            INSERT INTO child VALUES(1, 1);
        """)
        con.commit()
        con.close()

    def tearDown(self):
        self.tmp.cleanup()

    def test_backup_manifest_verify_and_restore(self):
        backup = self.root / "backup.sqlite"
        manifest = create_backup(self.source, backup)
        self.assertEqual(manifest["integrity_check"], "ok")
        self.assertEqual(verify_backup(backup)["status"], "VERIFIED")
        target = self.root / "restored.sqlite"
        receipt = restore_backup(backup, target)
        self.assertEqual(receipt["status"], "RESTORED_AND_VERIFIED")
        con = sqlite3.connect(target)
        self.assertEqual(con.execute("SELECT value FROM parent").fetchone()[0], "persisted")
        self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
        con.close()

    def test_manifest_publication_failure_removes_incomplete_backup(self):
        backup = self.root / "backup.sqlite"
        with patch("tools.auren_backup.atomic_json", side_effect=OSError("simulated disk full")):
            with self.assertRaisesRegex(OSError, "simulated disk full"):
                create_backup(self.source, backup)
        self.assertFalse(backup.exists())
        self.assertFalse(Path(str(backup) + ".manifest.json").exists())

    def test_tampered_backup_is_rejected(self):
        backup = self.root / "backup.sqlite"
        create_backup(self.source, backup)
        with backup.open("ab") as stream:
            stream.write(b"tamper")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            verify_backup(backup)

    def test_auren_backup_records_schema_migration_version(self):
        source = self.root / "auren.sqlite"
        con = sqlite3.connect(source)
        con.executescript((ROOT / "database" / "schema.sql").read_text(encoding="utf-8"))
        con.close()
        backup = self.root / "auren-backup.sqlite"
        manifest = create_backup(source, backup)
        self.assertEqual(manifest["schema_version"], 8)
        self.assertTrue(manifest["schema_migrations_present"])
        self.assertEqual(manifest["sqlite_user_version"], 0)
        verified = verify_backup(backup)
        self.assertEqual(verified["schema_version"], 8)
        target = self.root / "auren-restored.sqlite"
        restored = restore_backup(backup, target)
        self.assertEqual(restored["schema_version"], 8)

    def test_legacy_v1_manifest_remains_verifiable(self):
        backup = self.root / "legacy.sqlite"
        create_backup(self.source, backup)
        manifest_path = Path(str(backup) + ".manifest.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["format_version"] = 1
        manifest["schema_version"] = manifest["sqlite_user_version"]
        manifest.pop("sqlite_user_version", None)
        manifest.pop("schema_migrations_present", None)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        self.assertEqual(verify_backup(backup)["status"], "VERIFIED")

    def test_missing_manifest_is_rejected(self):
        backup = self.root / "backup.sqlite"
        create_backup(self.source, backup)
        Path(str(backup) + ".manifest.json").unlink()
        with self.assertRaises(FileNotFoundError):
            verify_backup(backup)

    def test_existing_backup_and_restore_targets_are_never_overwritten(self):
        backup = self.root / "backup.sqlite"
        create_backup(self.source, backup)
        with self.assertRaises(FileExistsError):
            create_backup(self.source, backup)
        target = self.root / "restored.sqlite"
        target.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            restore_backup(backup, target)
        self.assertEqual(target.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
