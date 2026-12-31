import json
import sqlite3
import tempfile
import unittest
from cryptography.exceptions import InvalidSignature
from pathlib import Path
from unittest.mock import patch

from tools.auren_backup import (create_backup, generate_ed25519_keypair, restore_backup, sign_manifest, verify_backup)


class BackupRestoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.sqlite"
        self.private = self.root / "private.pem"
        self.public = self.root / "public.pem"
        generate_ed25519_keypair(self.private, self.public)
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
        sign_manifest(Path(str(backup) + ".manifest.json"), self.private)
        self.assertEqual(verify_backup(backup, public_key_path=self.public)["status"], "VERIFIED")
        target = self.root / "restored.sqlite"
        receipt = restore_backup(backup, target, public_key_path=self.public)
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
        sign_manifest(Path(str(backup) + ".manifest.json"), self.private)
        with backup.open("ab") as stream:
            stream.write(b"tamper")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            verify_backup(backup, public_key_path=self.public)

    def test_unsigned_backup_is_rejected(self):
        backup = self.root / "unsigned.sqlite"
        create_backup(self.source, backup)
        with self.assertRaises(FileNotFoundError):
            verify_backup(backup, public_key_path=self.public)

    def test_missing_manifest_is_rejected(self):
        backup = self.root / "backup.sqlite"
        create_backup(self.source, backup)
        sign_manifest(Path(str(backup) + ".manifest.json"), self.private)
        Path(str(backup) + ".manifest.json").unlink()
        with self.assertRaises(FileNotFoundError):
            verify_backup(backup, public_key_path=self.public)

    def test_existing_backup_and_restore_targets_are_never_overwritten(self):
        backup = self.root / "backup.sqlite"
        create_backup(self.source, backup)
        sign_manifest(Path(str(backup) + ".manifest.json"), self.private)
        with self.assertRaises(FileExistsError):
            create_backup(self.source, backup)
        target = self.root / "restored.sqlite"
        target.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            restore_backup(backup, target, public_key_path=self.public)
        self.assertEqual(target.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
