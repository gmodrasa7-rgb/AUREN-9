import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools import auren_continuity

SCHEMA = Path(__file__).resolve().parents[1] / "database" / "schema.sql"

class ContinuityAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "test.sqlite")
        con = sqlite3.connect(self.db)
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        con.execute("INSERT INTO memory_items(memory_id,memory_type,title,body,status,scope) VALUES(?,?,?,?,?,?)",
                    ("mem_active", "SEMANTIC", "AUREN continuity", "checkpoint retrieval active", "ACTIVE", "PROJECT:AUREN"))
        con.execute("INSERT INTO memory_items(memory_id,memory_type,title,body,status,scope) VALUES(?,?,?,?,?,?)",
                    ("mem_old", "SEMANTIC", "Old checkpoint", "checkpoint retrieval obsolete", "SUPERSEDED", "PROJECT:AUREN"))
        con.commit()
        con.close()

    def tearDown(self):
        self.tmp.cleanup()

    def record(self):
        return {"task_id":"task-1","title":"AUREN memory continuity","status":"RUNNING",
                "objective":"Resume from exact state","next_action":"Run the continuity tests",
                "source_revision":"abc123","scope":"PROJECT:AUREN","acceptance_criteria":["checkpoint is recoverable"],
                "completed":["read schema v3"],"failed":[],"decisions":[],"unresolved":[],"blockers":[]}

    def test_save_and_resume_checkpoint(self):
        args = type("Args", (), {"db":self.db,"record_json":json.dumps(self.record())})()
        auren_continuity.save_checkpoint(args)
        con = sqlite3.connect(self.db)
        task = con.execute("SELECT status,checkpoint,next_action FROM tasks WHERE task_id='task-1'").fetchone()
        events = con.execute("SELECT COUNT(*) FROM change_events WHERE entity_type='task' AND entity_id='task-1'").fetchone()[0]
        con.close()
        self.assertEqual(task[0], "RUNNING")
        self.assertEqual(json.loads(task[1])["source_revision"], "abc123")
        self.assertEqual(task[2], "Run the continuity tests")
        self.assertEqual(events, 1)

    def test_resume_excludes_superseded_memory(self):
        args = type("Args", (), {"db":self.db,"record_json":json.dumps(self.record())})()
        auren_continuity.save_checkpoint(args)
        captured = []
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            auren_continuity.resume(type("Args", (), {"db":self.db,"task_id":"task-1","query":"checkpoint","limit":10})())
        result = json.loads(out.getvalue())
        ids = [m["memory_id"] for m in result["retrieved_active_memories"]]
        self.assertIn("mem_active", ids)
        self.assertNotIn("mem_old", ids)

    def test_revision_supersedes_old_memory_atomically(self):
        args = type("Args", (), {"db":self.db,"old_id":"mem_active",
            "memory_type":"SEMANTIC","title":"Updated continuity","body":"replacement memory content",
            "scope":"PROJECT:AUREN","reason":"corrected by newer evidence"})()
        auren_continuity.revise_memory(args)
        con = sqlite3.connect(self.db)
        old_status = con.execute("SELECT status FROM memory_items WHERE memory_id='mem_active'").fetchone()[0]
        event = con.execute("SELECT after_json FROM change_events WHERE action='MEMORY_REVISED'").fetchone()[0]
        con.close()
        self.assertEqual(old_status, "SUPERSEDED")
        relation = json.loads(event)
        self.assertEqual(relation["supersedes_memory_id"], "mem_active")
        self.assertTrue(relation["new_memory_id"].startswith("mem_"))

    def test_revision_requires_explicit_scope(self):
        args = type("Args", (), {"db":self.db,"old_id":"mem_active",
            "memory_type":"SEMANTIC","title":"Updated continuity","body":"replacement memory content",
            "scope":"","reason":"corrected by newer evidence"})()
        with self.assertRaises(SystemExit):
            auren_continuity.revise_memory(args)
        con = sqlite3.connect(self.db)
        status = con.execute("SELECT status FROM memory_items WHERE memory_id='mem_active'").fetchone()[0]
        con.close()
        self.assertEqual(status, "ACTIVE")

    def test_revision_event_failure_rolls_back_both_memory_rows(self):
        con = sqlite3.connect(self.db)
        con.execute("""CREATE TRIGGER fail_memory_revision BEFORE INSERT ON change_events
                       WHEN NEW.action='MEMORY_REVISED' BEGIN SELECT RAISE(ABORT,'injected revision failure'); END""")
        con.commit()
        con.close()
        args = type("Args", (), {"db":self.db,"old_id":"mem_active",
            "memory_type":"SEMANTIC","title":"Updated continuity","body":"replacement memory content",
            "scope":"PROJECT:AUREN","reason":"corrected by newer evidence"})()
        with self.assertRaises(sqlite3.IntegrityError):
            auren_continuity.revise_memory(args)
        con = sqlite3.connect(self.db)
        rows = con.execute("SELECT memory_id,status FROM memory_items ORDER BY memory_id").fetchall()
        con.close()
        self.assertEqual(rows, [("mem_active","ACTIVE"),("mem_old","SUPERSEDED")])

    def test_forget_redacts_content_and_fts(self):
        args = type("Args", (), {"db":self.db,"memory_id":"mem_active","reason":"user requested forgetting"})()
        auren_continuity.forget_memory(args)
        con = sqlite3.connect(self.db)
        row = con.execute("SELECT title,body,status,scope FROM memory_items WHERE memory_id='mem_active'").fetchone()
        event = con.execute("SELECT before_json,after_json,reason FROM change_events WHERE action='MEMORY_FORGOTTEN'").fetchone()
        fts = con.execute("SELECT COUNT(*) FROM research_fts WHERE research_fts MATCH 'continuity'").fetchone()[0]
        con.execute("INSERT INTO research_fts(research_fts) VALUES('integrity-check')")
        self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        con.close()
        self.assertEqual(row, ("[FORGOTTEN]","[FORGOTTEN]","REJECTED",""))
        self.assertNotIn("AUREN continuity", json.dumps(event))
        self.assertEqual(fts, 0)

    def test_resume_does_not_cross_memory_scopes(self):
        con = sqlite3.connect(self.db)
        con.execute("INSERT INTO memory_items(memory_id,memory_type,title,body,status,scope) VALUES(?,?,?,?,?,?)",
                    ("mem_other","SEMANTIC","Other scope","checkpoint unrelated","ACTIVE","PERSONAL:FINANCE"))
        con.commit()
        con.close()
        auren_continuity.save_checkpoint(type("Args", (), {"db":self.db,"record_json":json.dumps(self.record())})())
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            auren_continuity.resume(type("Args", (), {"db":self.db,"task_id":"task-1","query":"checkpoint","limit":10})())
        result = json.loads(out.getvalue())
        ids = [m["memory_id"] for m in result["retrieved_active_memories"]]
        self.assertNotIn("mem_other", ids)

    def test_event_failure_rolls_back_task_write(self):
        con = sqlite3.connect(self.db)
        con.execute("""CREATE TRIGGER fail_continuity_event BEFORE INSERT ON change_events
                       WHEN NEW.entity_type='task' BEGIN SELECT RAISE(ABORT,'injected event failure'); END""")
        con.commit()
        con.close()
        args = type("Args", (), {"db":self.db,"record_json":json.dumps(self.record())})()
        with self.assertRaises(sqlite3.IntegrityError):
            auren_continuity.save_checkpoint(args)
        con = sqlite3.connect(self.db)
        count = con.execute("SELECT COUNT(*) FROM tasks WHERE task_id='task-1'").fetchone()[0]
        con.close()
        self.assertEqual(count, 0)

    def test_forget_event_failure_rolls_back_redaction(self):
        con = sqlite3.connect(self.db)
        con.execute("""CREATE TRIGGER fail_forget_event BEFORE INSERT ON change_events
                       WHEN NEW.action='MEMORY_FORGOTTEN' BEGIN SELECT RAISE(ABORT,'injected forget failure'); END""")
        con.commit()
        con.close()
        args = type("Args", (), {"db":self.db,"memory_id":"mem_active","reason":"user requested forgetting"})()
        with self.assertRaises(sqlite3.IntegrityError):
            auren_continuity.forget_memory(args)
        con = sqlite3.connect(self.db)
        row = con.execute("SELECT title,body,status FROM memory_items WHERE memory_id='mem_active'").fetchone()
        con.close()
        self.assertEqual(row, ("AUREN continuity","checkpoint retrieval active","ACTIVE"))

    def test_missing_database_is_never_created(self):
        missing = str(Path(self.tmp.name) / "must-not-create.sqlite")
        with self.assertRaises(FileNotFoundError):
            auren_continuity.connect(missing)
        self.assertFalse(Path(missing).exists())

    def test_missing_scope_is_rejected_before_write(self):
        record = self.record()
        record["scope"] = ""
        args = type("Args", (), {"db":self.db,"record_json":json.dumps(record)})()
        with self.assertRaises(SystemExit):
            auren_continuity.save_checkpoint(args)
        con = sqlite3.connect(self.db)
        count = con.execute("SELECT COUNT(*) FROM tasks WHERE task_id='task-1'").fetchone()[0]
        con.close()
        self.assertEqual(count, 0)

    def test_unknown_schema_history_fails_closed(self):
        con = sqlite3.connect(self.db)
        con.execute("INSERT INTO schema_migrations(version,description) VALUES(4,'unexpected')")
        con.commit()
        with self.assertRaises(RuntimeError):
            auren_continuity.require_v3(con)
        con.close()

if __name__ == "__main__":
    unittest.main()
