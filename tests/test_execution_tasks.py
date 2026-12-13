import json, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'tools'/'auren_tasks.py'
def pag_record(statuses=None, decision="PASS", **extra):
 statuses = statuses or {}
 record = {
  'pag_version':'PAG-0',
  'checks':{
   name:{'status':statuses.get(name, 'YES'),'rationale':'reviewed','evidence_refs':['fixture:'+name] if statuses.get(name, 'YES') == 'YES' else []}
   for name in ('purpose_contribution','prior_work_recovery','stage_integrity','measured_improvement','unknown_preservation','simpler_alternative')
  },
  'decision':decision,'baseline':'fixture baseline',
  'acceptance_criteria':['must persist'],'outcome_evidence':['fixture result']
 }
 record.update(extra)
 return record

def pag_conditional(**extra):
 record = pag_record({'measured_improvement':'UNKNOWN'}, 'CONDITIONAL', baseline='', outcome_evidence=[], bounded_investigation_only=True)
 record.update(extra)
 return record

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
  self.advance(t,'INVESTIGATED',{'sources':['official docs'],'search_scope':'docs + repo','prior_work_reviewed':True,'pag0':pag_record()})
  self.advance(t,'DESIGNED',{'acceptance_criteria':['must persist'],'falsification_test':'force exit 1','competing_hypothesis':'docs alone may suffice','pag0':pag_record()})
  self.advance(t,'IMPLEMENTED',{'changed_paths':['tools/x.py'],'change_summary':'add code','pag0':pag_record()})
  self.advance(t,'TESTED',{'command':'python -m unittest','exit_code':0,'environment':'Python 3','output_sha256':'a'*64,'output_reference':'CI run log'})
  self.advance(t,'VERIFIED',{'verifier_id':'auditor-2','verifier_role':'independent reviewer','verification_method':'fresh checkout and rerun','evidence_refs':['CI run log','fresh read-back'],'acceptance_results':[{'criterion':'must persist','result':'PASS','evidence_ref':'read-back hash'}]})
  self.advance(t,'COMMITTED',{'commit_sha':'a'*40,'commit_url':'https://github.com/example/repo/commit/'+'a'*40})
  self.advance(t,'PERSISTED',{'expected_sha256':'b'*64,'observed_sha256':'b'*64,'readback_reference':'GitHub read-back'})
  result=self.run_cli('show','--task',t)
  self.assertEqual(result['state'],'PERSISTED'); self.assertEqual(len(result['events']),8); self.assertEqual(len(result['receipts']),7)
 def test_cannot_skip_states_or_claim_test_without_receipt(self):
  t=self.create(); self.advance(t,'INVESTIGATED',{'sources':['s'],'search_scope':'q','prior_work_reviewed':True,'pag0':pag_record()})
  self.run_cli('transition','--task',t,'--to-state','TESTED','--evidence-json','{"command":"x","exit_code":0,"environment":"x"}',ok=False)
  self.run_cli('transition','--task',t,'--to-state','DESIGNED',ok=False)
 def test_verifier_must_be_distinct_and_persistence_digest_must_match(self):
  t=self.create()
  self.advance(t,'INVESTIGATED',{'sources':['s'],'search_scope':'q','prior_work_reviewed':True,'pag0':pag_record()})
  self.advance(t,'DESIGNED',{'acceptance_criteria':['must persist'],'falsification_test':'fail a write','competing_hypothesis':'write success implies durability','pag0':pag_record()})
  self.advance(t,'IMPLEMENTED',{'changed_paths':['x.py'],'change_summary':'implementation','pag0':pag_record()})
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
 def test_append_only_events_and_receipts(self):
  t=self.create(); c=sqlite3.connect(self.db)
  with self.assertRaises(sqlite3.IntegrityError): c.execute("DELETE FROM execution_events WHERE task_id=?",(t,))
  with self.assertRaises(sqlite3.IntegrityError): c.execute("UPDATE execution_tasks SET state='TESTED' WHERE task_id=?",(t,))
  c.close()
 def test_pag0_hold_blocks_design_progression(self):
  t=self.create(); hold=pag_record({'prior_work_recovery':'UNKNOWN'},'HOLD')
  self.advance(t,'INVESTIGATED',{'sources':['repo'],'search_scope':'related PRs','prior_work_reviewed':True,'pag0':hold})
  self.run_cli('transition','--task',t,'--to-state','DESIGNED','--evidence-json',json.dumps({'acceptance_criteria':['must persist'],'falsification_test':'x','competing_hypothesis':'y','pag0':hold}),ok=False)

 def test_conditional_pag0_allows_only_reversible_evaluation_harness(self):
  t=self.create(); conditional=pag_conditional()
  self.advance(t,'INVESTIGATED',{'sources':['repo'],'search_scope':'related PRs','prior_work_reviewed':True,'pag0':conditional})
  self.advance(t,'DESIGNED',{'acceptance_criteria':['must persist'],'falsification_test':'test false pass','competing_hypothesis':'document gate may be enough','pag0':conditional})
  harness=pag_conditional(bounded_scope='reversible_evaluation_harness',no_external_effects=True)
  self.advance(t,'IMPLEMENTED',{'changed_paths':['tools/auren_pag0.py'],'change_summary':'add reversible gate test harness','pag0':harness})

 def test_pag0_hold_blocks_design_progression(self):
  t=self.create(); hold=pag_record({'prior_work_recovery':'UNKNOWN'},'HOLD')
  self.advance(t,'INVESTIGATED',{'sources':['repo'],'search_scope':'related PRs','prior_work_reviewed':True,'pag0':hold})
  self.run_cli('transition','--task',t,'--to-state','DESIGNED','--evidence-json',json.dumps({'acceptance_criteria':['must persist'],'falsification_test':'x','competing_hypothesis':'y','pag0':hold}),ok=False)

 def test_conditional_pag0_allows_only_reversible_evaluation_harness(self):
  t=self.create(); conditional=pag_conditional()
  self.advance(t,'INVESTIGATED',{'sources':['repo'],'search_scope':'related PRs','prior_work_reviewed':True,'pag0':conditional})
  self.advance(t,'DESIGNED',{'acceptance_criteria':['must persist'],'falsification_test':'test false pass','competing_hypothesis':'document gate may be enough','pag0':conditional})
  harness=pag_conditional(bounded_scope='reversible_evaluation_harness',no_external_effects=True)
  self.advance(t,'IMPLEMENTED',{'changed_paths':['tools/auren_pag0.py'],'change_summary':'add reversible gate test harness','pag0':harness})

if __name__=='__main__': unittest.main()
