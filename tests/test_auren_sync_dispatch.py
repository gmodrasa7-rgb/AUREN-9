import sqlite3, unittest
from tools.auren_sync import (
    make_event, enqueue_event, register_event_targets, dispatch_target_once
)
from test_auren_sync import SCHEMA

class LocalDispatchTests(unittest.TestCase):
    def setUp(self):
        self.source=sqlite3.connect(":memory:"); self.source.row_factory=sqlite3.Row
        self.source.executescript(SCHEMA)
        self.target_a=sqlite3.connect(":memory:"); self.target_a.row_factory=sqlite3.Row
        self.target_a.executescript(SCHEMA)
        self.target_b=sqlite3.connect(":memory:"); self.target_b.row_factory=sqlite3.Row
        self.target_b.executescript(SCHEMA)
        self.event=make_event(event_id="evt-dispatch-1",event_type="CLAIM_CREATED",
          schema_version=1,aggregate_type="claim",aggregate_id="claim-dispatch",
          aggregate_version=1,payload={"value":"ok"},recorded_at="2099-11-17T00:00:00Z")
        enqueue_event(self.source,self.event)
        register_event_targets(self.source,event_id=self.event["event_id"],
          target_ids=["replica-A","replica-B"])
        self.source.commit()
    def tearDown(self):
        self.source.close(); self.target_a.close(); self.target_b.close()
    def apply(self,conn,event):
        conn.execute("INSERT INTO effects(event_id,value) VALUES(?,?)",
          (event["event_id"],event["payload"]["value"]))
    def test_dispatch_applies_receipts_and_acks_only_selected_target(self):
        result=dispatch_target_once(self.source,self.target_a,target_id="replica-A",
          apply=self.apply,now="2099-11-17T00:00:00Z")
        self.assertEqual(result[0]["status"],"ACKNOWLEDGED")
        rows=self.source.execute("SELECT target_id,status FROM sync_outbox_deliveries ORDER BY target_id").fetchall()
        self.assertEqual([(r["target_id"],r["status"]) for r in rows],
          [("replica-A","ACKNOWLEDGED"),("replica-B","PENDING")])
        self.assertEqual(self.target_a.execute("SELECT COUNT(*) FROM effects").fetchone()[0],1)
    def test_dispatch_apply_failure_is_retried_without_receipt(self):
        def fail(conn,event): raise RuntimeError("simulated receiver failure")
        result=dispatch_target_once(self.source,self.target_a,target_id="replica-A",
          apply=fail,now="2099-11-17T00:00:00Z",retry_random_value=0.5)
        self.assertEqual(result[0]["status"],"RETRY_WAIT")
        self.assertEqual(self.target_a.execute("SELECT COUNT(*) FROM sync_receipts").fetchone()[0],0)
        row=self.source.execute("SELECT status FROM sync_outbox_deliveries WHERE target_id='replica-A'").fetchone()
        self.assertEqual(row["status"],"RETRY_WAIT")
    def test_partial_fanout_can_progress_independently(self):
        a=dispatch_target_once(self.source,self.target_a,target_id="replica-A",apply=self.apply,now="2099-11-17T00:00:00Z")
        b=dispatch_target_once(self.source,self.target_b,target_id="replica-B",apply=self.apply,now="2099-11-17T00:00:00Z")
        self.assertEqual(a[0]["status"],"ACKNOWLEDGED")
        self.assertEqual(b[0]["status"],"ACKNOWLEDGED")
        rows=self.source.execute("SELECT status FROM sync_outbox_deliveries ORDER BY target_id").fetchall()
        self.assertEqual([r["status"] for r in rows],["ACKNOWLEDGED","ACKNOWLEDGED"])
if __name__=="__main__": unittest.main()
