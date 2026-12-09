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
  return self.run_cli('create','--objective','test task','--idempotency-key','key-1','--acceptance-json','["must persist"]')['task_id']
 def advance(self,task,state,evidence=None):
  args=['transition','--task',task,'--to-state',state]
  if evidence is not None: args += ['--evidence-json',json.dumps(evidence)]
  return self.run_cli(*args)
 def test_idempotent_create_returns_same_task_and_conflict_rejects_changed_payload(self):
  one=self.create(); again=self.run_cli('create','--objective','test task','--idempotency-key','key-1','--acceptance-json','["must persist"]')
  self.assertEqual(one,again['task_id']); self.assertTrue(again['idempotent_replay'])
  self.run_cli('create','--objective','different','--idempotency-key','key-1',ok=False)
 def test_evidence_gates_and_valid_lifecycle(self):
  t=self.create()
  self.advance(t,'INVESTIGATED',{'sources':['official docs'],'search_scope':'docs + repo','prior_work_reviewed':True})
  self.advance(t,'DESIGNED',{'acceptance_criteria':['test'],'falsification_test':'force exit 1','competing_hypothesis':'docs alone may suffice'})
  self.advance(t,'IMPLEMENTED',{'changed_paths':['tools/x.py'],'change_summary':'add code'})
  self.advance(t,'TESTED',{'command':'python -m unittest','exit_code':0,'environment':'Python 3'})
  self.advance(t,'VERIFIED',{'independent_check':True,'acceptance_results':['pass']})
  self.advance(t,'COMMITTED',{'commit_sha':'a'*40,'commit_url':'https://github.com/example/repo/commit/'+'a'*40})
  self.advance(t,'PERSISTED',{'readback_match':True,'readback_reference':'GitHub readback'})
  result=self.run_cli('show','--task',t)
  self.assertEqual(result['state'],'PERSISTED'); self.assertEqual(len(result['events']),8)
 def test_cannot_skip_states_or_claim_test_without_receipt(self):
  t=self.create(); self.advance(t,'INVESTIGATED',{'sources':['s'],'search_scope':'q','prior_work_reviewed':True})
  self.run_cli('transition','--task',t,'--to-state','TESTED','--evidence-json','{"command":"x","exit_code":0,"environment":"x"}',ok=False)
  self.run_cli('transition','--task',t,'--to-state','DESIGNED',ok=False)
 def test_append_only_events_and_receipts(self):
  t=self.create(); c=sqlite3.connect(self.db)
  with self.assertRaises(sqlite3.IntegrityError): c.execute("DELETE FROM execution_events WHERE task_id=?",(t,))
  with self.assertRaises(sqlite3.IntegrityError): c.execute("UPDATE execution_tasks SET state='TESTED' WHERE task_id=?",(t,))
  c.close()
if __name__=='__main__': unittest.main()
