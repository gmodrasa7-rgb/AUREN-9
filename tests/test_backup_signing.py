import os
import tempfile
import unittest
from pathlib import Path

from cryptography.exceptions import InvalidSignature

from tools.auren_backup import (
    generate_ed25519_keypair,
    sign_manifest,
    verify_manifest_signature,
)


class Ed25519ManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.manifest = self.root / "backup.manifest.json"
        self.manifest.write_text('{"format":"AUREN_SQLITE_BACKUP","format_version":1}\n', encoding="utf-8")
        self.private = self.root / "private.pem"
        self.public = self.root / "public.pem"
        generate_ed25519_keypair(self.private, self.public)

    def tearDown(self):
        self.tmp.cleanup()

    def test_keypair_permissions_and_sign_verify(self):
        if os.name == "posix":
            self.assertEqual(self.private.stat().st_mode & 0o777, 0o600)
        result = sign_manifest(self.manifest, self.private)
        self.assertEqual(result["signature_bytes"], 64)
        verified = verify_manifest_signature(self.manifest, self.public)
        self.assertEqual(verified["status"], "SIGNATURE_VERIFIED")

    def test_tampered_manifest_is_rejected(self):
        sign_manifest(self.manifest, self.private)
        self.manifest.write_text('{"format":"TAMPERED"}\n', encoding="utf-8")
        with self.assertRaises(InvalidSignature):
            verify_manifest_signature(self.manifest, self.public)

    def test_wrong_public_key_is_rejected(self):
        sign_manifest(self.manifest, self.private)
        other_private = self.root / "other-private.pem"
        other_public = self.root / "other-public.pem"
        generate_ed25519_keypair(other_private, other_public)
        with self.assertRaises(InvalidSignature):
            verify_manifest_signature(self.manifest, other_public)

    def test_existing_signature_is_never_overwritten(self):
        sign_manifest(self.manifest, self.private)
        with self.assertRaises(FileExistsError):
            sign_manifest(self.manifest, self.private)

    def test_private_key_inside_repository_is_rejected(self):
        repo_key = Path(__file__).resolve().parents[1] / "tests" / ".temporary-private-key.pem"
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            sign_manifest(self.manifest, repo_key)

    def test_insecure_private_key_permissions_are_rejected(self):
        if os.name != "posix":
            self.skipTest("POSIX permission check")
        self.private.chmod(0o644)
        with self.assertRaises(PermissionError):
            sign_manifest(self.manifest, self.private)


if __name__ == "__main__":
    unittest.main()
