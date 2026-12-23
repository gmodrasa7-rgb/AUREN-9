import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"
MIGRATION = ROOT / "migrations" / "004_life_os_v1.sql"


class LifeOSV4MigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "v3.sqlite"
        self.con = sqlite3.connect(self.db_path)
        self.con.execute("PRAGMA foreign_keys=ON")
        self.con.executescript(SCHEMA.read_text(encoding="utf-8"))
        # Seed pre-existing v3 records before migration; they must survive unchanged.
        self.con.execute(
            "INSERT INTO sources(source_id,canonical_url,title) VALUES(?,?,?)",
            ("src_keep", "https://example.org/source", "기존 출처"),
        )
        self.con.execute(
            "INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES(?,?,?)",
            ("clm_keep", "기존 주장", "HYPOTHESIS"),
        )
        self.con.execute(
            "INSERT INTO change_events(event_id,entity_type,entity_id,action,reason) VALUES(?,?,?,?,?)",
            ("evt_keep", "test", "keep", "CREATE", "migration regression fixture"),
        )
        self.con.commit()
        self.con.executescript(MIGRATION.read_text(encoding="utf-8"))

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def event(self, event_id, domain="LIFE", category="취업지원",
              tier="TIER_1_INTERNAL", status="VERIFIED", dedupe=None):
        self.con.execute(
            """INSERT INTO life_events
               (event_id,domain,category,status,title,payload_json,canonical_hash,
                sensitivity_tier,source_dedupe_key)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (event_id, domain, category, status, "국민취업지원제도 상담",
             "{}", hashlib.sha256(event_id.encode()).hexdigest(), tier, dedupe),
        )
        self.con.commit()

    def test_v3_objects_and_data_preserved(self):
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 1)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 1)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM change_events").fetchone()[0], 1)
        self.assertEqual(self.con.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall(),
                         [(1,), (2,), (3,), (4,)])
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute("UPDATE change_events SET reason='tamper' WHERE event_id='evt_keep'")
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute("DELETE FROM change_events WHERE event_id='evt_keep'")


    def test_conflicting_schema_v4_marker_is_rejected_before_ddl(self):
        conflict_path = Path(self.tmp.name) / "conflict.sqlite"
        con = sqlite3.connect(conflict_path)
        con.execute("PRAGMA foreign_keys=ON")
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        con.execute(
            "INSERT INTO schema_migrations(version,description) VALUES(4,?)",
            ("different feature already owns version 4",),
        )
        con.commit()
        with self.assertRaisesRegex(sqlite3.IntegrityError, "CHECK constraint failed"):
            con.executescript(MIGRATION.read_text(encoding="utf-8"))
        if con.in_transaction:
            con.rollback()
        objects = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='life_events'"
        ).fetchall()
        self.assertEqual(objects, [])
        description = con.execute(
            "SELECT description FROM schema_migrations WHERE version=4"
        ).fetchone()[0]
        self.assertEqual(description, "different feature already owns version 4")
        con.close()

    def test_unversioned_and_unknown_histories_are_rejected_before_ddl(self):
        for mode in ("empty_history", "unknown_version"):
            with self.subTest(mode=mode):
                path = Path(self.tmp.name) / (mode + ".sqlite")
                con = sqlite3.connect(path)
                con.execute("PRAGMA foreign_keys=ON")
                con.executescript(SCHEMA.read_text(encoding="utf-8"))
                if mode == "empty_history":
                    con.execute("DELETE FROM schema_migrations")
                else:
                    con.execute("INSERT INTO schema_migrations(version,description) VALUES(5,?)", ("unregistered migration",))
                con.commit()
                with self.assertRaisesRegex(sqlite3.IntegrityError, "CHECK constraint failed"):
                    con.executescript(MIGRATION.read_text(encoding="utf-8"))
                if con.in_transaction:
                    con.rollback()
                self.assertEqual(con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='life_events'").fetchall(), [])
                con.close()

    def test_migration_is_idempotent(self):
        self.con.executescript(MIGRATION.read_text(encoding="utf-8"))
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM schema_migrations WHERE version=4").fetchone()[0], 1)

    def test_t01_schedule_ingestion(self):
        self.event("evt_schedule")
        self.con.execute(
            """INSERT INTO life_schedule_obligations
               (obligation_id,event_id,obligation_type,title,due_at)
               VALUES(?,?,?,?,?)""",
            ("obl_1", "evt_schedule", "EMPLOYMENT_ACTIVITY",
             "국민취업지원제도 상담", "2026-12-05T14:00:00+09:00"),
        )
        self.con.commit()
        row = self.con.execute(
            "SELECT obligation_type,due_at,status FROM life_schedule_obligations WHERE obligation_id='obl_1'"
        ).fetchone()
        self.assertEqual(row, ("EMPLOYMENT_ACTIVITY", "2026-12-05T14:00:00+09:00", "OPEN"))
        # Event + obligation are both represented in the existing append-only v3 ledger.
        self.assertGreaterEqual(self.con.execute("SELECT COUNT(*) FROM change_events").fetchone()[0], 3)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "archived, not deleted"):
            self.con.execute("DELETE FROM life_events WHERE event_id='evt_schedule'")
        self.con.rollback()

    def test_t02_tier3_outbound_is_blocked(self):
        self.event("evt_private", domain="FAMILY", category="CARE", tier="TIER_3_LOCAL_ONLY")
        self.con.execute(
            """INSERT INTO life_external_field_allowlist
               (allowlist_id,domain,category,field_path,destination,enabled)
               VALUES(?,?,?,?,?,1)""",
            ("allow_1", "FAMILY", "CARE", "redacted_summary", "test-destination"),
        )
        self.con.commit()
        with self.assertRaisesRegex(sqlite3.IntegrityError, "outbound blocked"):
            self.con.execute(
                """INSERT INTO life_outbound_queue
                   (outbound_id,event_id,destination,field_path,sanitized_payload_json)
                   VALUES(?,?,?,?,?)""",
                ("out_1", "evt_private", "test-destination", "redacted_summary", '{"redacted_summary":"x"}'),
            )
        self.con.rollback()
        self.con.execute(
            """INSERT INTO life_ingest_quarantine
               (quarantine_id,reason_code,raw_content_hash,error_detail)
               VALUES(?,?,?,?)""",
            ("q_1", "BLOCKED_SENSITIVE", hashlib.sha256(b"redacted").hexdigest(),
             "TIER_3_LOCAL_ONLY blocked before external processing"),
        )
        self.con.commit()
        self.assertEqual(self.con.execute(
            "SELECT reason_code FROM life_ingest_quarantine WHERE quarantine_id='q_1'"
        ).fetchone()[0], "BLOCKED_SENSITIVE")

    def test_t03_human_approval_required(self):
        self.event("evt_reward", domain="FAMILY", category="CHILD_REWARD",
                   tier="TIER_2_RESTRICTED", status="PENDING_APPROVAL")
        self.con.execute(
            """INSERT INTO life_approval_requests
               (approval_id,event_id,action_type,request_summary)
               VALUES(?,?,?,?)""",
            ("apr_1", "evt_reward", "CHILD_REWARD_RULE_CHANGE", "변경 요청"),
        )
        self.con.commit()
        with self.assertRaisesRegex(sqlite3.IntegrityError, "requires matching human decision"):
            self.con.execute(
                "UPDATE life_approval_requests SET status='APPROVED' WHERE approval_id='apr_1'"
            )
        self.con.rollback()
        self.assertEqual(self.con.execute(
            "SELECT status FROM life_approval_requests WHERE approval_id='apr_1'"
        ).fetchone()[0], "PENDING")

    def test_t04_duplicate_is_rejected_and_quarantined(self):
        self.event("evt_once", dedupe="device:notification:123")
        with self.assertRaises(sqlite3.IntegrityError):
            self.event("evt_duplicate", dedupe="device:notification:123")
        self.con.rollback()
        self.con.execute(
            """INSERT INTO life_ingest_quarantine
               (quarantine_id,event_id,reason_code,raw_content_hash,error_detail)
               VALUES(?,?,?,?,?)""",
            ("q_dup", "evt_once", "DUPLICATE", hashlib.sha256(b"duplicate").hexdigest(),
             "source_dedupe_key already exists"),
        )
        self.con.commit()
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM life_events").fetchone()[0], 1)
        self.assertEqual(self.con.execute(
            "SELECT reason_code FROM life_ingest_quarantine WHERE quarantine_id='q_dup'"
        ).fetchone()[0], "DUPLICATE")

    def test_t05_fts5_search_and_backup_restore(self):
        self.event("evt_search", category="취업지원")
        rows = self.con.execute(
            "SELECT entity_id FROM research_fts WHERE research_fts MATCH '취업지원'"
        ).fetchall()
        self.assertIn(("evt_search",), rows)

        backup_path = Path(self.tmp.name) / "backup.sqlite"
        dest = sqlite3.connect(backup_path)
        self.con.backup(dest)
        dest.close()
        restored = sqlite3.connect(backup_path)
        self.assertEqual(restored.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(restored.execute(
            "SELECT COUNT(*) FROM life_events WHERE event_id='evt_search'"
        ).fetchone()[0], 1)
        restored.close()


if __name__ == "__main__":
    unittest.main()
