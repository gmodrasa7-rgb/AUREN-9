import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "auren_kb.py"
sys.path.insert(0, str(ROOT / "tools"))
import auren_kb
import auren_discovery


class DatabaseAuditEventTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "audit.sqlite"
        result = subprocess.run(
            [sys.executable, str(CLI), "init", "--db", str(self.db_path)],
            cwd=ROOT, text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def tearDown(self):
        self.temp.cleanup()

    def connect(self):
        con = sqlite3.connect(self.db_path)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA recursive_triggers=ON")
        return con

    def insert_core_records(self):
        con = self.connect()
        try:
            con.execute(
                """INSERT INTO sources(source_id, canonical_url, title, abstract_or_summary)
                   VALUES(?,?,?,?)""",
                ("src_test", "https://example.invalid/paper?token=DO_NOT_LOG_URL",
                 "DO_NOT_LOG_SOURCE_TITLE", "DO_NOT_LOG_SOURCE_SUMMARY"),
            )
            con.execute(
                """INSERT INTO claims(claim_id, claim_text, scope, epistemic_status)
                   VALUES(?,?,?,?)""",
                ("clm_test", "DO_NOT_LOG_CLAIM_TEXT", "DO_NOT_LOG_CLAIM_SCOPE", "HYPOTHESIS"),
            )
            con.execute(
                """INSERT INTO source_candidates
                   (candidate_id, provider, provider_id, title, landing_url, raw_json)
                   VALUES(?,?,?,?,?,?)""",
                ("cand_test", "fixture-provider", "fixture-1", "DO_NOT_LOG_CANDIDATE_TITLE",
                 "https://example.invalid/candidate", json.dumps({"payload": "DO_NOT_LOG_RAW_JSON"})),
            )
            con.execute(
                """INSERT INTO evidence
                   (evidence_id, claim_id, source_id, direction, locator, excerpt_or_summary)
                   VALUES(?,?,?,?,?,?)""",
                ("evd_test", "clm_test", "src_test", "SUPPORTS",
                 "DO_NOT_LOG_LOCATOR", "DO_NOT_LOG_EVIDENCE_TEXT"),
            )
            con.commit()
        finally:
            con.close()

    def event_rows(self):
        con = self.connect()
        try:
            return con.execute(
                """SELECT entity_type, entity_id, action, before_json, after_json,
                          reason, created_at, event_id
                   FROM change_events ORDER BY rowid"""
            ).fetchall()
        finally:
            con.close()

    def test_insert_events_cover_core_records_without_copying_payload(self):
        self.insert_core_records()
        rows = self.event_rows()
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            {(r["entity_type"], r["entity_id"], r["action"]) for r in rows},
            {
                ("source", "src_test", "INSERT"),
                ("claim", "clm_test", "INSERT"),
                ("source_candidate", "cand_test", "INSERT"),
                ("evidence", "evd_test", "INSERT"),
            },
        )
        self.assertEqual(len({r["event_id"] for r in rows}), 4)
        sensitive = (
            "DO_NOT_LOG_URL", "DO_NOT_LOG_SOURCE_TITLE", "DO_NOT_LOG_SOURCE_SUMMARY",
            "DO_NOT_LOG_CLAIM_TEXT", "DO_NOT_LOG_CLAIM_SCOPE",
            "DO_NOT_LOG_CANDIDATE_TITLE", "DO_NOT_LOG_RAW_JSON",
            "DO_NOT_LOG_LOCATOR", "DO_NOT_LOG_EVIDENCE_TEXT",
        )
        for row in rows:
            self.assertIsNone(row["before_json"])
            self.assertIsNone(row["after_json"])
            self.assertTrue(row["created_at"])
            self.assertIn("ACTOR_UNKNOWN", row["reason"])
            self.assertIn("PAYLOAD_OMITTED", row["reason"])
        serialized = repr([tuple(r) for r in rows])
        for marker in sensitive:
            self.assertNotIn(marker, serialized)

    def test_update_and_delete_events_are_row_level(self):
        self.insert_core_records()
        con = self.connect()
        try:
            con.execute("UPDATE sources SET title=? WHERE source_id=?",
                        ("Updated source", "src_test"))
            con.execute("UPDATE claims SET scope=? WHERE claim_id=?",
                        ("Updated scope", "clm_test"))
            con.execute("UPDATE source_candidates SET review_status=? WHERE candidate_id=?",
                        ("REJECTED", "cand_test"))
            con.execute("UPDATE evidence SET direction=? WHERE evidence_id=?",
                        ("CONTRADICTS", "evd_test"))
            con.commit()

            con.execute("DELETE FROM evidence WHERE evidence_id=?", ("evd_test",))
            con.execute("DELETE FROM source_candidates WHERE candidate_id=?", ("cand_test",))
            con.execute("DELETE FROM claims WHERE claim_id=?", ("clm_test",))
            con.execute("DELETE FROM sources WHERE source_id=?", ("src_test",))
            con.commit()

            counts = {
                (r["entity_type"], r["action"]): r["n"]
                for r in con.execute(
                    "SELECT entity_type, action, COUNT(*) AS n FROM change_events GROUP BY entity_type, action"
                )
            }
            self.assertEqual(len(counts), 12)
            for entity_type in ("source", "claim", "source_candidate", "evidence"):
                for action in ("INSERT", "UPDATE", "DELETE"):
                    self.assertEqual(counts[(entity_type, action)], 1)
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
        finally:
            con.close()

    def test_mutation_and_audit_event_roll_back_together(self):
        con = self.connect()
        try:
            con.execute("BEGIN")
            con.execute(
                """INSERT INTO sources(source_id, canonical_url, title)
                   VALUES(?,?,?)""",
                ("src_rollback", "https://example.invalid/rollback", "rollback fixture"),
            )
            self.assertEqual(
                con.execute("SELECT COUNT(*) FROM sources WHERE source_id='src_rollback'").fetchone()[0],
                1,
            )
            self.assertEqual(
                con.execute("SELECT COUNT(*) FROM change_events WHERE entity_id='src_rollback'").fetchone()[0],
                1,
            )
            con.rollback()
            self.assertEqual(
                con.execute("SELECT COUNT(*) FROM sources WHERE source_id='src_rollback'").fetchone()[0],
                0,
            )
            self.assertEqual(
                con.execute("SELECT COUNT(*) FROM change_events WHERE entity_id='src_rollback'").fetchone()[0],
                0,
            )
        finally:
            con.close()

    def test_change_events_remain_append_only_at_sql_layer(self):
        self.insert_core_records()
        con = self.connect()
        try:
            event_id = con.execute("SELECT event_id FROM change_events LIMIT 1").fetchone()[0]
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("UPDATE change_events SET action='TAMPERED' WHERE event_id=?", (event_id,))
            con.rollback()
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("DELETE FROM change_events WHERE event_id=?", (event_id,))
            con.rollback()
        finally:
            con.close()

    def test_replace_conflict_records_the_replaced_row_delete(self):
        con = self.connect()
        try:
            con.execute(
                "INSERT INTO sources(source_id, canonical_url, title) VALUES(?,?,?)",
                ("src_replace", "https://example.invalid/replace", "before"),
            )
            con.execute(
                "INSERT OR REPLACE INTO sources(source_id, canonical_url, title) VALUES(?,?,?)",
                ("src_replace", "https://example.invalid/replace", "after"),
            )
            con.commit()
            rows = con.execute(
                """SELECT action FROM change_events
                   WHERE entity_type='source' AND entity_id='src_replace'
                   ORDER BY rowid"""
            ).fetchall()
            self.assertEqual([row["action"] for row in rows], ["INSERT", "DELETE", "INSERT"])
        finally:
            con.close()

    def test_builtin_database_connectors_enable_recursive_triggers(self):
        for connector in (auren_kb.connect, auren_discovery.connect):
            con = connector(str(self.db_path))
            try:
                self.assertEqual(
                    con.execute("PRAGMA recursive_triggers").fetchone()[0],
                    1,
                )
            finally:
                con.close()

    def test_external_connection_with_recursive_triggers_off_exposes_replace_limit(self):
        con = sqlite3.connect(self.db_path)
        try:
            con.execute("PRAGMA recursive_triggers=OFF")
            self.assertEqual(con.execute("PRAGMA recursive_triggers").fetchone()[0], 0)
            con.execute(
                "INSERT INTO sources(source_id, canonical_url, title) VALUES(?,?,?)",
                ("src_external", "https://example.invalid/external", "before"),
            )
            con.execute(
                "INSERT OR REPLACE INTO sources(source_id, canonical_url, title) VALUES(?,?,?)",
                ("src_external", "https://example.invalid/external", "after"),
            )
            con.commit()
            actions = [
                row[0] for row in con.execute(
                    """SELECT action FROM change_events
                       WHERE entity_type='source' AND entity_id='src_external'
                       ORDER BY rowid"""
                )
            ]
            self.assertEqual(actions, ["INSERT", "INSERT"])
        finally:
            con.close()

    def test_schema_reinitialization_is_idempotent(self):
        result = subprocess.run(
            [sys.executable, str(CLI), "init", "--db", str(self.db_path)],
            cwd=ROOT, text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        con = self.connect()
        try:
            trigger_count = con.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='trigger' AND name LIKE 'audit_%'"
            ).fetchone()[0]
            migration = con.execute(
                "SELECT COUNT(*) FROM schema_migrations WHERE version=4"
            ).fetchone()[0]
            self.assertEqual(trigger_count, 12)
            self.assertEqual(migration, 1)
        finally:
            con.close()


    def run_check(self):
        return subprocess.run(
            [sys.executable, str(CLI), "check", "--db", str(self.db_path)],
            cwd=ROOT, text=True, capture_output=True, check=False,
        )

    def test_check_accepts_exact_checked_out_audit_trigger_contract(self):
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["audit_trigger_contract_ok"])
        self.assertEqual(payload["required_audit_trigger_count"], 14)
        self.assertTrue(payload["schema_migration_v4_installed"])
        self.assertEqual(payload["missing_audit_triggers"], [])
        self.assertEqual(payload["mismatched_audit_triggers"], [])

    def test_check_fails_when_required_audit_trigger_is_missing(self):
        con = self.connect()
        try:
            con.execute("DROP TRIGGER audit_source_insert")
            con.commit()
        finally:
            con.close()
        result = self.run_check()
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["audit_trigger_contract_ok"])
        self.assertIn("audit_source_insert", payload["missing_audit_triggers"])

    def test_check_fails_when_same_name_trigger_is_replaced_with_noop(self):
        con = self.connect()
        try:
            con.execute("DROP TRIGGER audit_source_insert")
            con.execute(
                "CREATE TRIGGER audit_source_insert AFTER INSERT ON sources BEGIN SELECT 1; END"
            )
            con.commit()
        finally:
            con.close()
        result = self.run_check()
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["audit_trigger_contract_ok"])
        self.assertIn("audit_source_insert", payload["mismatched_audit_triggers"])

    def test_check_fails_when_v4_migration_marker_is_missing(self):
        con = self.connect()
        try:
            con.execute("DELETE FROM schema_migrations WHERE version=4")
            con.commit()
        finally:
            con.close()
        result = self.run_check()
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["schema_migration_v4_installed"])
        self.assertFalse(payload["audit_trigger_contract_ok"])


if __name__ == "__main__":
    unittest.main()
