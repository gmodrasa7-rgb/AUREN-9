import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.auren_snapshot import (
    create_snapshot,
    import_snapshot_atomic,
    verify_snapshot,
)


ROOT = Path(__file__).resolve().parents[1]


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.sqlite"
        con = sqlite3.connect(self.source)
        try:
            con.executescript((ROOT / "database" / "schema.sql").read_text(encoding="utf-8"))
            con.executescript((ROOT / "database" / "sync_schema.sql").read_text(encoding="utf-8"))
            con.execute("CREATE TABLE sample_records(id TEXT PRIMARY KEY, value TEXT NOT NULL)")
            con.execute("INSERT INTO sample_records VALUES('r1','evidence')")
            con.execute(
                "INSERT INTO sync_aggregate_versions(aggregate_type,aggregate_id,last_version) "
                "VALUES('claim','c1',7)"
            )
            con.execute(
                "INSERT INTO sync_aggregate_cursors"
                "(consumer_id,aggregate_type,aggregate_id,last_version,last_event_id) "
                "VALUES('replica-A','claim','c1',6,'evt-6')"
            )
            con.commit()
        finally:
            con.close()

    def tearDown(self):
        self.tmp.cleanup()

    def test_snapshot_manifest_and_atomic_import(self):
        snapshot = self.root / "snapshot.sqlite"
        receiver = self.root / "receiver.sqlite"
        manifest = create_snapshot(
            self.source, snapshot, source_db_id="auren-test-source"
        )
        self.assertEqual(manifest["source_db_id"], "auren-test-source")
        self.assertEqual(manifest["schema_versions"], {"core": 3, "sync": 4})
        self.assertEqual(manifest["aggregate_versions"], {"claim:c1": 7})
        self.assertEqual(
            manifest["aggregate_cursors"], {"replica-A:claim:c1": 6}
        )
        verified = verify_snapshot(snapshot, manifest)
        self.assertTrue(verified["verified"])

        result = import_snapshot_atomic(snapshot, receiver, manifest)
        self.assertTrue(result["imported"])
        con = sqlite3.connect(receiver)
        try:
            self.assertEqual(
                con.execute("SELECT value FROM sample_records WHERE id='r1'").fetchone()[0],
                "evidence",
            )
            self.assertEqual(
                con.execute(
                    "SELECT last_version FROM sync_aggregate_versions "
                    "WHERE aggregate_type='claim' AND aggregate_id='c1'"
                ).fetchone()[0],
                7,
            )
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        finally:
            con.close()

    def test_snapshot_hash_mismatch_fails_closed(self):
        snapshot = self.root / "snapshot.sqlite"
        manifest = create_snapshot(
            self.source, snapshot, source_db_id="auren-test-source"
        )
        with snapshot.open("ab") as stream:
            stream.write(b"tamper")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            verify_snapshot(snapshot, manifest)

    def test_import_refuses_to_overwrite_existing_receiver(self):
        snapshot = self.root / "snapshot.sqlite"
        receiver = self.root / "receiver.sqlite"
        manifest = create_snapshot(
            self.source, snapshot, source_db_id="auren-test-source"
        )
        receiver.write_bytes(b"keep-existing")
        with self.assertRaises(FileExistsError):
            import_snapshot_atomic(snapshot, receiver, manifest)
        self.assertEqual(receiver.read_bytes(), b"keep-existing")

    def test_snapshot_refuses_source_as_destination(self):
        with self.assertRaisesRegex(ValueError, "differ from source"):
            create_snapshot(
                self.source, self.source, source_db_id="auren-test-source"
            )


if __name__ == "__main__":
    unittest.main()
