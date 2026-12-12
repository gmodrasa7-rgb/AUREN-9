import json, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from ivs0r_audit import audit_task
CLI=ROOT/'tools'/'auren_tasks.py'

class IVS0RAuditTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.db=str(Path(self.tmp.name)/'audit.sqlite')
  subprocess.run([sys.executable,str(CLI),'init','--db',self.db],check=True,capture_output=True,text=True)
  self.task=json.loads(subprocess.run([sys.executable,str(CLI),'create','--db',self.db,'--objective','audit test','--implementer-id','writer-1','--idempotency-key','audit-1','--acceptance-json','["criterion A"]'],check=True,capture_output=True,text=True).stdout)['task_id']
 def tearDown(self): self.tmp.cleanup()
 def purpose_record(self,state,evidence):
  questions={
   "1":{"status":"PASS","note":"audit test advances research continuity","evidence_refs":["objective"],"contribution":{"top_level_objective":"preserve reliable research","causal_path":"gate task progression","expected_outcome":"prevent purpose drift"}},
   "2":{"status":"PASS","note":"prior work reviewed","evidence_refs":["prior"],"recovery":{"recovered_refs":["spec","failure-log"],"reconciliation_note":"existing records reused"}},
   "3":{"status":"PASS","note":"stages separated","evidence_refs":["stages"],"stage_states":{"research":"DONE","design":"NOT_STARTED","execution":"NOT_STARTED","external_readback":"NOT_STARTED","independent_verification":"NOT_STARTED"}},
   "4":{"status":"OPEN","note":"no real task outcome baseline","evidence_refs":[],"evidence_gap":"no before-after measurement"},
   "5":{"status":"OPEN","note":"unknowns remain visible","evidence_refs":[],"evidence_gap":"external state not yet independently observed"},
   "6":{"status":"PASS","note":"simpler alternatives considered","evidence_refs":["alternatives"],"alternatives_considered":["manual review","small CLI gate"],"selected_reason":"minimum enforceable mechanism"}
  }
  binding=subprocess.run([sys.executable,str(CLI),'purpose-binding','--db',self.db,'--task',self.task,'--to-state',state,'--evidence-json',json.dumps(evidence)],check=True,capture_output=True,text=True)
  return {"task_id":self.task,"scope_digest":json.loads(binding.stdout)["scope_digest"],"improvement_claim":False,"questions":questions}
 def advance(self,state,evidence):
  if state in {"INVESTIGATED","DESIGNED","IMPLEMENTED","COMMITTED","PERSISTED"} and "purpose_gate" not in evidence:
   evidence=dict(evidence); evidence["purpose_gate"]=self.purpose_record(state,evidence)
  subprocess.run([sys.executable,str(CLI),'transition','--db',self.db,'--task',self.task,'--to-state',state,'--evidence-json',json.dumps(evidence)],check=True,capture_output=True,text=True)
 def complete(self):
  self.advance('INVESTIGATED',{'sources':['official docs'],'search_scope':'official docs + repo','prior_work_reviewed':True})
  self.advance('DESIGNED',{'acceptance_criteria':['criterion A'],'falsification_test':'force regression failure','competing_hypothesis':'existing code already guarantees it'})
  self.advance('IMPLEMENTED',{'changed_paths':['tools/change.py'],'change_summary':'add verified behavior'})
  self.advance('TESTED',{'command':'python -m unittest','exit_code':0,'environment':'Python 3.11','output_sha256':'a'*64,'output_reference':'https://github.com/example/repo/actions/runs/1'})
  self.advance('VERIFIED',{'verifier_id':'reviewer-2','verifier_role':'independent reviewer','verification_method':'fresh checkout and read-back','evidence_refs':['https://github.com/example/repo/pull/1'],'acceptance_results':[{'criterion':'criterion A','result':'PASS','evidence_ref':'sha256:abc'}]})
  self.advance('COMMITTED',{'commit_sha':'b'*40,'commit_url':'https://github.com/example/repo/commit/'+'b'*40})
  self.advance('PERSISTED',{'expected_sha256':'c'*64,'observed_sha256':'c'*64,'readback_reference':'https://github.com/example/repo/blob/main/file'})
 def test_complete_ledger_is_structurally_valid_but_not_self_certified(self):
  self.complete()
  result=audit_task(self.db,self.task)
  self.assertEqual(result['structural_status'],'PASS')
  self.assertEqual(result['verdict'],'INDETERMINATE')
  self.assertEqual(result['findings'],[])
 def test_blocked_task_resume_record_is_audited(self):
  self.advance('BLOCKED',{'blocker':'missing dependency'})
  result=audit_task(self.db,self.task)
  self.assertEqual(result['structural_status'],'PASS')
  self.assertEqual(result['verdict'],'INDETERMINATE')
  self.assertEqual(result['findings'],[])
 def test_orphan_receipt_without_ledger_event_is_detected(self):
  self.complete()
  con=sqlite3.connect(self.db)
  raw='{"exit_code":0,"command":"forged","environment":"test","output_sha256":"'+'a'*64+'","output_reference":"https://example.invalid"}'
  import hashlib
  con.execute("INSERT INTO execution_receipts(receipt_id,task_id,stage,payload_json,payload_sha256,recorded_at) VALUES(?,?,?,?,?,?)",
              ("rcp_orphan",self.task,"TEST",raw,hashlib.sha256(raw.encode()).hexdigest(),"2099-01-01T00:00:00Z"))
  con.commit(); con.close()
  result=audit_task(self.db,self.task)
  self.assertEqual(result['verdict'],'FAIL')
  self.assertTrue(any('no matching ledger event' in x for x in result['findings']))

 def test_receipt_event_digest_binding_detects_tamper(self):
  self.complete()
  subprocess.run([sys.executable,str(CLI),'receipt','--db',self.db,'--task',self.task,'--stage','FAILURE','--payload-json','{"failure":"test receipt"}'],check=True,capture_output=True,text=True)
  con=sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_events_no_update')
  row=con.execute("SELECT sequence,payload_json FROM execution_events WHERE task_id=? AND action='RECEIPT_RECORDED' ORDER BY sequence DESC LIMIT 1",(self.task,)).fetchone()
  payload=json.loads(row[1]); payload['payload_sha256']='f'*64
  con.execute("UPDATE execution_events SET payload_json=? WHERE task_id=? AND sequence=?",(json.dumps(payload),self.task,row[0]))
  con.commit(); con.close()
  result=audit_task(self.db,self.task)
  self.assertEqual(result['verdict'],'FAIL')
  self.assertTrue(any('recorded receipt digest does not match' in x for x in result['findings']))

 def test_malformed_receipt_json_returns_fail_instead_of_crashing(self):
  self.complete()
  con=sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_receipts_no_update')
  con.execute("UPDATE execution_receipts SET payload_json='{' WHERE task_id=? AND stage='TEST'",(self.task,))
  con.commit(); con.close()
  result=audit_task(self.db,self.task)
  self.assertEqual(result['verdict'],'FAIL')
  self.assertTrue(any('invalid JSON' in x for x in result['findings']))

 def test_receipt_tampering_is_detected(self):
  self.complete()
  con=sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_receipts_no_update')
  con.execute("UPDATE execution_receipts SET payload_json='{}' WHERE task_id=? AND stage='TEST'",(self.task,))
  con.commit(); con.close()
  result=audit_task(self.db,self.task)
  self.assertEqual(result['verdict'],'FAIL')
  self.assertTrue(any('SHA-256 mismatch' in x for x in result['findings']))

if __name__=='__main__': unittest.main()
