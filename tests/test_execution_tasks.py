import json, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'tools'/'auren_tasks.py'
class ExecutionTaskTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.db=str(Path(self.tmp.name)/'tasks.sqlite')
  subprocess.run([sys.executable,str(CLI),'init','--db',self.db],check=True,capture_output=True,text=True)
 def tearDown(self): self.tmp.cleanup()
 def run_cli(self,*args,ok=True):
  p=subprocess.run([sys.executable,str(CLI),*args,'--db',self.db],capture_output=True,text=True)
  if ok and p.returncode: self.fail(p.stderr)
  if not ok: self.assertNotEqual(p.returncode,0); return p
  return json.loads(p.stdout)
 def create(self):
  return self.run_cli('create','--objective','test task','--implementer-id','builder-1','--idempotency-key','key-1','--acceptance-json','["must persist"]')['task_id']
 def advance(self,task,state,evidence=None):
  args=['transition','--task',task,'--to-state',state]
  if evidence is not None: args += ['--evidence-json',json.dumps(evidence)]
  return self.run_cli(*args)
 def test_idempotent_create_returns_same_task_and_conflict_rejects_changed_payload(self):
  one=self.create(); again=self.run_cli('create','--objective','test task','--implementer-id','builder-1','--idempotency-key','key-1','--acceptance-json','["must persist"]')
  self.assertEqual(one,again['task_id']); self.assertTrue(again['idempotent_replay'])
  self.run_cli('create','--objective','different','--implementer-id','builder-1','--idempotency-key','key-1',ok=False)
 def test_evidence_gates_and_valid_lifecycle(self):
  t=self.create()
  self.advance(t,'INVESTIGATED',{'sources':['official docs'],'search_scope':'docs + repo','prior_work_reviewed':True})
  self.advance(t,'DESIGNED',{'acceptance_criteria':['must persist'],'falsification_test':'force exit 1','competing_hypothesis':'docs alone may suffice'})
  self.advance(t,'IMPLEMENTED',{'changed_paths':['tools/x.py'],'change_summary':'add code'})
  self.advance(t,'TESTED',{'command':'python -m unittest','exit_code':0,'environment':'Python 3','output_sha256':'a'*64,'output_reference':'CI run log'})
  self.advance(t,'VERIFIED',{'verifier_id':'auditor-2','verifier_role':'independent reviewer','verification_method':'fresh checkout and rerun','evidence_refs':['CI run log','fresh read-back'],'acceptance_results':[{'criterion':'must persist','result':'PASS','evidence_ref':'read-back hash'}]})
  self.advance(t,'COMMITTED',{'commit_sha':'a'*40,'commit_url':'https://github.com/example/repo/commit/'+'a'*40})
  self.advance(t,'PERSISTED',{'expected_sha256':'b'*64,'observed_sha256':'b'*64,'readback_reference':'GitHub read-back'})
  result=self.run_cli('show','--task',t)
  self.assertEqual(result['state'],'PERSISTED'); self.assertEqual(len(result['events']),8); self.assertEqual(len(result['receipts']),7)
  c=sqlite3.connect(self.db)
  outbox=c.execute("SELECT aggregate_type,aggregate_id,aggregate_version,event_type FROM sync_outbox WHERE aggregate_type='execution_task' ORDER BY aggregate_version").fetchall()
  self.assertEqual([r[2] for r in outbox],list(range(1,len(outbox)+1)))
  self.assertEqual(outbox[0][3],'TASK_UPSERT')
  self.assertEqual(sum(r[3]=='TASK_STATE_CHANGED' for r in outbox),7)
  self.assertEqual(sum(r[3]=='TASK_RECEIPT_RECORDED' for r in outbox),0)
  self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
  self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
  c.close()
 def test_cannot_skip_states_or_claim_test_without_receipt(self):
  t=self.create(); self.advance(t,'INVESTIGATED',{'sources':['s'],'search_scope':'q','prior_work_reviewed':True})
  self.run_cli('transition','--task',t,'--to-state','TESTED','--evidence-json','{"command":"x","exit_code":0,"environment":"x"}',ok=False)
  self.run_cli('transition','--task',t,'--to-state','DESIGNED',ok=False)
 def test_verifier_must_be_distinct_and_persistence_digest_must_match(self):
  t=self.create()
  self.advance(t,'INVESTIGATED',{'sources':['s'],'search_scope':'q','prior_work_reviewed':True})
  self.advance(t,'DESIGNED',{'acceptance_criteria':['must persist'],'falsification_test':'fail a write','competing_hypothesis':'write success implies durability'})
  self.advance(t,'IMPLEMENTED',{'changed_paths':['x.py'],'change_summary':'implementation'})
  self.advance(t,'TESTED',{'command':'unit tests','exit_code':0,'environment':'Python','output_sha256':'a'*64,'output_reference':'CI'})
  self.run_cli('transition','--task',t,'--to-state','VERIFIED','--evidence-json',json.dumps({'verifier_id':'builder-1','verifier_role':'reviewer','verification_method':'fresh rerun','evidence_refs':['log'],'acceptance_results':[{'criterion':'must persist','result':'PASS','evidence_ref':'sha'}]}),ok=False)
  self.advance(t,'VERIFIED',{'verifier_id':'auditor-2','verifier_role':'reviewer','verification_method':'fresh rerun','evidence_refs':['log'],'acceptance_results':[{'criterion':'must persist','result':'PASS','evidence_ref':'sha'}]})
  self.advance(t,'COMMITTED',{'commit_sha':'c'*40,'commit_url':'https://github.com/x/y/commit/'+'c'*40})
  self.run_cli('transition','--task',t,'--to-state','PERSISTED','--evidence-json',json.dumps({'expected_sha256':'d'*64,'observed_sha256':'e'*64,'readback_reference':'remote read-back'}),ok=False)
 def test_blocked_task_can_resume_only_to_exact_prior_state(self):
  t=self.create()
  self.advance(t,'BLOCKED',{'blocker':'missing dependency','next_action':'restore dependency'})
  self.run_cli('transition','--task',t,'--to-state','DESIGNED',ok=False)
  self.advance(t,'PROPOSED',{'resume_note':'dependency restored'})
  c=sqlite3.connect(self.db)
  self.assertIsNone(c.execute('SELECT resume_state FROM execution_task_blocks WHERE task_id=?',(t,)).fetchone())
  c.close()
  self.advance(t,'INVESTIGATED',{'sources':['s'],'search_scope':'q','prior_work_reviewed':True})
 def test_blocked_task_can_be_cancelled_with_reason(self):
  t=self.create()
  self.advance(t,'BLOCKED',{'blocker':'unavailable dependency'})
  self.advance(t,'CANCELLED',{'reason':'task no longer required'})
  c=sqlite3.connect(self.db)
  self.assertIsNone(c.execute('SELECT resume_state FROM execution_task_blocks WHERE task_id=?',(t,)).fetchone())
  c.close()
 def test_manual_receipt_emits_hash_only_sync_event(self):
  task=self.create()
  result=self.run_cli('receipt','--task',task,'--stage','FAILURE','--payload-json','{"reason":"transient"}')
  c=sqlite3.connect(self.db)
  row=c.execute("SELECT event_type,event_json FROM sync_outbox WHERE aggregate_type='execution_task' ORDER BY aggregate_version DESC LIMIT 1").fetchone()
  c.close()
  event=json.loads(row[1])
  self.assertEqual(row[0],'TASK_RECEIPT_RECORDED')
  self.assertEqual(event['payload']['receipt_id'],result['receipt_id'])
  self.assertIn('receipt_sha256',event['payload'])
  self.assertNotIn('reason',event['payload'])
  self.assertNotIn('transient',row[1])
 def test_init_rejects_existing_unversioned_database_without_mutation(self):
  bad=str(Path(self.tmp.name)/'unversioned.sqlite')
  c=sqlite3.connect(bad); c.execute('CREATE TABLE unrelated(value TEXT)'); c.commit(); c.close()
  p=subprocess.run([sys.executable,str(CLI),'init','--db',bad],capture_output=True,text=True)
  self.assertNotEqual(p.returncode,0)
  self.assertIn('SCHEMA_HISTORY_UNKNOWN',p.stderr)
  c=sqlite3.connect(bad)
  names={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
  c.close()
  self.assertEqual(names,{'unrelated'})

 def test_module_execution_imports_sync_dependencies(self):
  p=subprocess.run([sys.executable,"-m","tools.auren_tasks","--help"],cwd=ROOT,capture_output=True,text=True)
  self.assertEqual(p.returncode,0,p.stderr)
  self.assertIn("usage:",p.stdout.lower())
 def test_append_only_events_and_receipts(self):
  t=self.create(); c=sqlite3.connect(self.db)
  with self.assertRaises(sqlite3.IntegrityError): c.execute("DELETE FROM execution_events WHERE task_id=?",(t,))
  with self.assertRaises(sqlite3.IntegrityError): c.execute("UPDATE execution_tasks SET state='TESTED' WHERE task_id=?",(t,))
  c.close()
if __name__=='__main__': unittest.main()
