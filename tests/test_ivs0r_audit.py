import hashlib, json, sqlite3, subprocess, sys, tempfile, unittest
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
  con=sqlite3.connect(self.db)
  con.execute("INSERT INTO memory_items(memory_id,memory_type,title,body,scope,confidence) VALUES(?,?,?,?,?,?)",
              ("m-audit","PROCEDURAL","Audit test constraint","Synthetic current context for audit tests","test",1.0))
  row=con.execute("SELECT memory_id,memory_type,title,body,status,scope,confidence,valid_from,valid_until,created_at,updated_at FROM memory_items WHERE memory_id='m-audit'").fetchone()
  names=["memory_id","memory_type","title","body","status","scope","confidence","valid_from","valid_until","created_at","updated_at"]
  canonical=json.dumps(dict(zip(names,row)),ensure_ascii=False,sort_keys=True,separators=(",",":"))
  digest=hashlib.sha256(canonical.encode("utf-8")).hexdigest()
  con.commit(); con.close()
  self.context_manifest={'manifest_id':'audit-context-v1','version':1,'owner':'synthetic-test','scope':'audit fixture','requirements':[{'entity_type':'memory','entity_id':'m-audit','query':'Synthetic current context for audit tests','content_sha256':digest}],'coverage_attestation':True}
  self.task=json.loads(subprocess.run([sys.executable,str(CLI),'create','--db',self.db,'--objective','audit test','--implementer-id','writer-1','--idempotency-key','audit-1','--acceptance-json','["criterion A"]'],check=True,capture_output=True,text=True).stdout)['task_id']
 def tearDown(self): self.tmp.cleanup()
 def advance(self,state,evidence):
  evidence=dict(evidence)
  evidence.setdefault('context_manifest',self.context_manifest)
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
