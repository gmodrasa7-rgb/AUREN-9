import json, os, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
from test_auren_sync import SCHEMA
from tools.auren_sync import (
    make_event, enqueue_event, register_event_targets, claim_target_batch,
    dispatch_target_once,
)

ROOT=Path(__file__).resolve().parents[1]

class ProcessCrashRecoveryTests(unittest.TestCase):
    def _event(self):
        return make_event(event_id="evt-process-crash",event_type="CLAIM_CREATED",
          schema_version=1,aggregate_type="claim",aggregate_id="claim-crash",
          aggregate_version=1,payload={"value":"durable"},
          recorded_at="2099-11-17T00:00:00Z")
    def _db(self,path):
        conn=sqlite3.connect(path); conn.executescript(SCHEMA); conn.close()
    def _run_child(self,code,*args):
        env=dict(os.environ)
        env["PYTHONPATH"]=str(ROOT)+os.pathsep+env.get("PYTHONPATH","")
        return subprocess.run([sys.executable,"-c",code,*map(str,args)],
          cwd=ROOT,env=env,check=False,timeout=15)

    def test_process_death_inside_apply_rolls_back_inbox_effect_receipt_and_cursor(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"receiver.sqlite"; self._db(path)
            event=self._event()
            code="""
import json, os, sqlite3, sys
from tools.auren_sync import receive_event
conn=sqlite3.connect(sys.argv[1]); conn.row_factory=sqlite3.Row
event=json.loads(sys.argv[2])
def apply(db, body):
    db.execute("INSERT INTO effects(event_id,value) VALUES(?,?)",(body["event_id"],body["payload"]["value"]))
    os._exit(23)
receive_event(conn,event,consumer_id="replica-A",apply=apply)
os._exit(0)
"""
            child=self._run_child(code,path,json.dumps(event))
            self.assertEqual(child.returncode,23)
            check=sqlite3.connect(path)
            try:
                for table in ("sync_inbox","effects","sync_receipts","sync_aggregate_cursors"):
                    self.assertEqual(check.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0],0,table)
                self.assertEqual(check.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            finally: check.close()

    def test_crash_after_receiver_commit_before_sender_ack_recovers_by_duplicate_receipt(self):
        with tempfile.TemporaryDirectory() as td:
            source_path=Path(td)/"sender.sqlite"; target_path=Path(td)/"receiver.sqlite"
            self._db(source_path); self._db(target_path)
            source=sqlite3.connect(source_path); source.row_factory=sqlite3.Row
            event=self._event()
            enqueue_event(source,event)
            register_event_targets(source,event_id=event["event_id"],target_ids=["replica-A"])
            source.commit()
            first=claim_target_batch(source,target_id="replica-A",lease_seconds=1,
              now="2099-11-17T00:00:00Z")[0]
            target=sqlite3.connect(target_path); target.row_factory=sqlite3.Row; target.close()
            code="""
import json, os, sqlite3, sys
from tools.auren_sync import receive_event
conn=sqlite3.connect(sys.argv[1]); conn.row_factory=sqlite3.Row
event=json.loads(sys.argv[2])
def apply(db, body):
    db.execute("INSERT INTO effects(event_id,value) VALUES(?,?)",(body["event_id"],body["payload"]["value"]))
receive_event(conn,event,consumer_id="replica-A",apply=apply)
os._exit(24)
"""
            child=self._run_child(code,target_path,json.dumps(first))
            self.assertEqual(child.returncode,24)
            target=sqlite3.connect(target_path); target.row_factory=sqlite3.Row
            self.assertEqual(target.execute("SELECT COUNT(*) FROM sync_receipts").fetchone()[0],1)
            self.assertEqual(target.execute("SELECT COUNT(*) FROM effects").fetchone()[0],1)
            status=source.execute("SELECT status FROM sync_outbox_deliveries").fetchone()[0]
            self.assertEqual(status,"IN_FLIGHT")
            def apply(db,body):
                db.execute("INSERT INTO effects(event_id,value) VALUES(?,?)",
                  (body["event_id"],body["payload"]["value"]))
            result=dispatch_target_once(source,target,target_id="replica-A",apply=apply,
              now="2099-11-17T00:00:02Z")
            self.assertEqual(result[0]["receiver_status"],"DUPLICATE")
            self.assertEqual(result[0]["status"],"ACKNOWLEDGED")
            self.assertEqual(target.execute("SELECT COUNT(*) FROM effects").fetchone()[0],1)
            self.assertEqual(source.execute("SELECT status FROM sync_outbox_deliveries").fetchone()[0],"ACKNOWLEDGED")
            source.close(); target.close()

if __name__=="__main__": unittest.main()
