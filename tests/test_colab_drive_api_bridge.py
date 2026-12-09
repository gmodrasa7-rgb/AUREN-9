import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import colab_drive_api_bridge as bridge


class DriveApiBridgeTests(unittest.TestCase):
    def test_uses_least_privilege_drive_file_scope(self):
        self.assertEqual(
            bridge.SCOPES,
            ["https://www.googleapis.com/auth/drive.file"]
        )

    def test_remote_readback_hash_match_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot.bin"
            path.write_bytes(b"snapshot-data")
            with patch.object(
                bridge, "upload_file",
                return_value={"id": "remote-file-id", "name": "snapshot.bin"}
            ), patch.object(
                bridge, "download_to_path",
                return_value={"sha256": bridge.sha256_bytes(b"snapshot-data"), "size_bytes": len(b"snapshot-data")}
            ):
                result = bridge.upload_and_verify(
                    object(), path, "snapshot.bin", "parent-id", Path(tmp)
                )
            self.assertEqual(
                result["verification"],
                "DRIVE_API_REMOTE_READBACK_SHA256_MATCH"
            )
            self.assertEqual(result["size_bytes"], len(b"snapshot-data"))

    def test_remote_readback_hash_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot.bin"
            path.write_bytes(b"original")
            with patch.object(
                bridge, "upload_file",
                return_value={"id": "remote-file-id", "name": "snapshot.bin"}
            ), patch.object(
                bridge, "download_to_path",
                return_value={"sha256": bridge.sha256_bytes(b"tampered"), "size_bytes": len(b"tampered")}
            ):
                with self.assertRaisesRegex(RuntimeError, "hash mismatch"):
                    bridge.upload_and_verify(
                        object(), path, "snapshot.bin", "parent-id", Path(tmp)
                    )

    def test_colab_notebook_chatgpt_import_is_allowlist_gated(self):
        import json
        notebook = json.loads(
            (Path(__file__).resolve().parents[1] /
             "notebooks" / "AUREN_Colab_Drive_API_Bridge.ipynb").read_text(encoding="utf-8")
        )
        source = "\n".join(
            "".join(cell.get("source", [])) for cell in notebook["cells"]
        )
        self.assertIn("APPROVED_CONVERSATION_IDS = []", source)
        self.assertIn("'--allowlist'", source)
        self.assertIn("'--apply'", source)
        self.assertIn("archive.read(matches[0])", source)
        self.assertNotIn("archive.extractall", source)

    def test_resumable_upload_uses_next_chunk_not_execute(self):
        source = (Path(__file__).resolve().parents[1] /
                  "tools" / "colab_drive_api_bridge.py").read_text(encoding="utf-8")
        self.assertIn("resumable=True", source)
        self.assertIn("request.next_chunk()", source)
        self.assertIn("files().get_media(fileId=file_id).execute()", source)
        self.assertIn("MediaIoBaseDownload", source)
        self.assertIn("downloader.next_chunk(num_retries=5)", source)
        self.assertNotIn("request.execute()", source)


if __name__ == "__main__":
    unittest.main()
