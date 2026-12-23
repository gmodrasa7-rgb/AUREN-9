import sqlite3, tempfile, unittest
from pathlib import Path
from tools.auren_tasks import initialize, create_task
from tools.auren_research_bridge import link_task, audit
from tools.auren_sync import claim_batch, receive_event, get_receipt, acknowledge, verify_sync_state
import argparse

class ResearchBridgeTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.db=str(Path(self.tmp.name)/"sender.sqlite")
  initialize(self.db)
  self.task=create_task(argparse.Namespace(db=self.db,objective="research test",implementer_id="test",
    idempotency_key="research-test-key",repo="",base_ref="main",base_sha="",acceptance_json='["bridge test"]'))["task_id"]
 def tearDown(self): self.tmp.cleanup()
 def test_audit_detects_unlinked_canonical_task(self):
  result=audit(self.db)
  self.assertEqual(result["unlinked_tasks"],1)
  self.assertEqual(result["status"],"INCOMPLETE")
 def test_task_links_one_session_one_query_and_one_outbox_event(self):
  first=link_task(self.db,self.task,"compare durable research agents")
  second=link_task(self.db,self.task,"compare durable research agents")
  self.assertEqual(first,second)
  with sqlite3.connect(self.db) as con:
   self.assertEqual(con.execute("SELECT version FROM schema_migrations WHERE version=6").fetchone()[0],6)
  self.assertEqual(audit(self.db),{"execution_tasks":1,"research_sessions":1,"unlinked_tasks":0,
    "research_queries":1,"outbox_events":1,"pending_outbox_events":1,"status":"PASS"})
 def test_sender_receiver_receipt_ack_roundtrip_separate_databases(self):
  linked=link_task(self.db,self.task,"independent evidence retrieval")
  receiver=str(Path(self.tmp.name)/"receiver.sqlite")
  with sqlite3.connect(self.db) as sender, sqlite3.connect(receiver) as recv:
   sender.row_factory=sqlite3.Row; recv.row_factory=sqlite3.Row
   # Receiver tables are initialized by the same explicit schema function.
   from tools.auren_research_bridge import ensure_receiver_schema
   ensure_receiver_schema(recv)
   self.assertEqual(recv.execute("PRAGMA foreign_key_check").fetchall(), [])
   events=claim_batch(sender,target_id="test-receiver",limit=1)
   self.assertEqual(len(events),1)
   receipt=receive_event(recv,events[0],consumer_id="test-receiver")
   durable=get_receipt(recv,consumer_id="test-receiver",event_id=linked["outbox_event_id"])
   self.assertEqual(receipt["status"],"ACCEPTED")
   replay=receive_event(recv,events[0],consumer_id="test-receiver")
   self.assertEqual(replay["status"],"DUPLICATE")
   acknowledge(sender,receipt=durable)
   self.assertEqual(verify_sync_state(sender),[])
   self.assertEqual(sender.execute("SELECT status FROM sync_outbox").fetchone()[0],"ACKNOWLEDGED")
   with self.assertRaises(sqlite3.IntegrityError):
    sender.execute("DELETE FROM sync_outbox WHERE event_id=?", (linked["outbox_event_id"],))
   with self.assertRaises(sqlite3.IntegrityError):
    sender.execute("UPDATE sync_outbox SET event_json='{}' WHERE event_id=?", (linked["outbox_event_id"],))
   with self.assertRaises(sqlite3.IntegrityError):
    recv.execute("DELETE FROM sync_receipts WHERE event_id=?", (linked["outbox_event_id"],))
 def test_reused_task_cannot_be_rebound_to_different_question(self):
  link_task(self.db,self.task,"first question")
  with self.assertRaises(ValueError): link_task(self.db,self.task,"different question")

if __name__=="__main__": unittest.main()
