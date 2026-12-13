import json, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from ivs0r_audit import audit_task
CLI=ROOT/'tools'/'auren_tasks.py'

def pag_record():
 return {
  'pag_version':'PAG-0',
  'checks':{
   name:{'status':'YES','rationale':'reviewed','evidence_refs':['fixture:'+name]}
   for name in ('purpose_contribution','prior_work_recovery','stage_integrity','measured_improvement','unknown_preservation','simpler_alternative')
  },
  'decision':'PASS',
  'baseline':{'metric':'error_rate','value':0.5,'sample_size':10,'dataset_sha256':'a'*64,'environment':'python-3.11'},
  'observed_result':{'metric':'error_rate','value':0.25,'sample_size':10,'dataset_sha256':'a'*64,'environment':'python-3.11'},
  'direction':'lower_is_better','acceptance_criteria':['criterion A'],'outcome_evidence':['fixture result']
 }

class IVS0RAuditTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.db=str(Path(self.tmp.name)/'audit.sqlite')
  subprocess.run([sys.executable,str(CLI),'init','--db',self.db],check=True,capture_output=True,text=True)
  self.task=json.loads(subprocess.run([sys.executable,str(CLI),'create','--db',self.db,'--objective','audit test','--implementer-id','writer-1','--idempotency-key','audit-1','--acceptance-json','["criterion A"]'],check=True,capture_output=True,text=True).stdout)['task_id']
  gov=ROOT/'tools'/'auren_governance.py'
  subprocess.run([sys.executable,str(gov),'goal-create','--db',self.db,'--goal','goal.audit','--title','Audit goal','--statement','Validate append-only evidence audit','--owner','audit-test'],check=True,capture_output=True,text=True)
  subprocess.run([sys.executable,str(gov),'goal-link','--db',self.db,'--task',self.task,'--goal','goal.audit','--relation','SUPPORTS','--rationale','Audit fixture validates registered goal','--actor','audit-test'],check=True,capture_output=True,text=True)
 def tearDown(self): self.tmp.cleanup()
 def advance(self,state,evidence):
  subprocess.run([sys.executable,str(CLI),'transition','--db',self.db,'--task',self.task,'--to-state',state,'--evidence-json',json.dumps(evidence)],check=True,capture_output=True,text=True)
 def complete(self):
  self.advance('INVESTIGATED',{'sources':['official docs'],'search_scope':'official docs + repo','prior_work_reviewed':True,'pag0':pag_record()})
  self.advance('DESIGNED',{'acceptance_criteria':['criterion A'],'falsification_test':'force regression failure','competing_hypothesis':'existing code already guarantees it','pag0':pag_record()})
  self.advance('IMPLEMENTED',{'changed_paths':['tools/change.py'],'change_summary':'add verified behavior','pag0':pag_record()})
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
