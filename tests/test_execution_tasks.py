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
 def purpose_record(self,task,target,evidence,overrides=None):
  questions={
   "1":{"status":"PASS","note":"task advances stated objective","evidence_refs":["objective-source"],"contribution":{"top_level_objective":"sustain useful research","causal_path":"prevent ungrounded task expansion","expected_outcome":"task remains tied to user outcome"}},
   "2":{"status":"PASS","note":"prior work recovered","evidence_refs":["prior-work"],"recovery":{"recovered_refs":["canonical-record","failure-log"],"reconciliation_note":"existing work reused"}},
   "3":{"status":"PASS","note":"stages distinguished","evidence_refs":["stage-log"],"stage_states":{"research":"DONE","design":"NOT_STARTED","execution":"NOT_STARTED","external_readback":"NOT_STARTED","independent_verification":"NOT_STARTED"}},
   "4":{"status":"OPEN","note":"outcome baseline not yet measured","evidence_refs":[],"evidence_gap":"no task outcome baseline/post-change sample"},
   "5":{"status":"OPEN","note":"unresolved items retained","evidence_refs":[],"evidence_gap":"unknowns require later observation"},
   "6":{"status":"PASS","note":"simple alternatives considered","evidence_refs":["alternatives"],"alternatives_considered":["manual checklist","local gate"],"selected_reason":"smallest executable control"}
  }
  if overrides: questions.update(overrides)
  binding=self.run_cli('purpose-binding','--task',task,'--to-state',target,'--evidence-json',json.dumps(evidence))
  return {"task_id":task,"scope_digest":binding["scope_digest"],"improvement_claim":False,"questions":questions}
 def advance(self,task,state,evidence=None):
  args=['transition','--task',task,'--to-state',state]
  if evidence is not None:
   if state in {'INVESTIGATED','DESIGNED','IMPLEMENTED','COMMITTED','PERSISTED'} and 'purpose_gate' not in evidence:
    evidence=dict(evidence); evidence["purpose_gate"]=self.purpose_record(task,state,evidence)
   args += ['--evidence-json',json.dumps(evidence)]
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
 def test_scope_change_and_task_close_require_fresh_purpose_gate(self):
  t=self.create()
  self.advance(t,'INVESTIGATED',{'sources':['official docs'],'search_scope':'docs + repo','prior_work_reviewed':True})
  prior=self.run_cli('show','--task',t)
  stale=next(x for x in prior['events'] if x['to_state']=='INVESTIGATED')['payload']['evidence']['purpose_gate']
  stale_evidence={'acceptance_criteria':['must persist'],'falsification_test':'fail write','competing_hypothesis':'write succeeds','purpose_gate':stale}
  self.run_cli('transition','--task',t,'--to-state','DESIGNED','--evidence-json',json.dumps(stale_evidence),ok=False)
  self.run_cli('transition','--task',t,'--to-state','DESIGNED','--evidence-json',json.dumps({'acceptance_criteria':['must persist'],'falsification_test':'fail write','competing_hypothesis':'write succeeds'}),ok=False)
  self.advance(t,'DESIGNED',{'acceptance_criteria':['must persist'],'falsification_test':'fail write','competing_hypothesis':'write succeeds'})
  self.advance(t,'IMPLEMENTED',{'changed_paths':['tools/x.py'],'change_summary':'change'})
  self.advance(t,'TESTED',{'command':'unit tests','exit_code':0,'environment':'Python','output_sha256':'a'*64,'output_reference':'CI'})
  self.advance(t,'VERIFIED',{'verifier_id':'auditor-2','verifier_role':'independent reviewer','verification_method':'fresh checkout','evidence_refs':['read-back'],'acceptance_results':[{'criterion':'must persist','result':'PASS','evidence_ref':'sha'}]})
  self.advance(t,'COMMITTED',{'commit_sha':'a'*40,'commit_url':'https://github.com/example/repo/commit/'+'a'*40})
  self.run_cli('transition','--task',t,'--to-state','PERSISTED','--evidence-json',json.dumps({'expected_sha256':'b'*64,'observed_sha256':'b'*64,'readback_reference':'GitHub read-back'}),ok=False)
  self.advance(t,'PERSISTED',{'expected_sha256':'b'*64,'observed_sha256':'b'*64,'readback_reference':'GitHub read-back'})
 def test_investigation_requires_purpose_gate(self):
  t=self.create()
  evidence={'sources':['official docs'],'search_scope':'docs + repo','prior_work_reviewed':True}
  self.run_cli('transition','--task',t,'--to-state','INVESTIGATED','--evidence-json',json.dumps(evidence),ok=False)
 def test_investigation_rejects_q1_open_and_q6_fail(self):
  t=self.create()
  q1={"1":{"status":"OPEN","note":"purpose unclear","evidence_gap":"no causal link"}}
  base={'sources':['official docs'],'search_scope':'docs + repo','prior_work_reviewed':True}
  e=dict(base); e['purpose_gate']=self.purpose_record(t,"INVESTIGATED",base,q1)
  self.run_cli('transition','--task',t,'--to-state','INVESTIGATED','--evidence-json',json.dumps(e),ok=False)
  t2=self.create()
  q6={"6":{"status":"FAIL","note":"simpler option is superior","corrective_action":"switch to simpler option"}}
  base2={'sources':['official docs'],'search_scope':'docs + repo','prior_work_reviewed':True}
  e2=dict(base2); e2['purpose_gate']=self.purpose_record(t2,"INVESTIGATED",base2,q6)
  self.run_cli('transition','--task',t2,'--to-state','INVESTIGATED','--evidence-json',json.dumps(e2),ok=False)
 def test_investigation_preserves_open_unknowns_and_measurement_limit(self):
  t=self.create()
  self.advance(t,'INVESTIGATED',{'sources':['official docs'],'search_scope':'docs + repo','prior_work_reviewed':True})
  result=self.run_cli('show','--task',t)
  receipt=next(x for x in result['events'] if x['to_state']=='INVESTIGATED')['payload']['evidence']
  self.assertEqual(receipt['purpose_gate_result']['decision'],'PROCEED_WITH_RECORDED_CONDITIONS')
  self.assertFalse(receipt['purpose_gate_result']['improvement_claim_allowed'])
  self.assertTrue(receipt['purpose_gate_result']['open_unknowns_must_remain_visible'])
 def test_implemented_rejects_empty_changed_paths(self):
  t=self.create()
  self.advance(t,'INVESTIGATED',{'sources':['official docs'],'search_scope':'docs + repo','prior_work_reviewed':True})
  self.advance(t,'DESIGNED',{'acceptance_criteria':['must persist'],'falsification_test':'fail write','competing_hypothesis':'write succeeds'})
  self.run_cli('transition','--task',t,'--to-state','IMPLEMENTED','--evidence-json',json.dumps({'changed_paths':[],'change_summary':'no files changed'}),ok=False)

 def test_implemented_rejects_unsafe_or_duplicate_paths(self):
  t=self.create()
  self.advance(t,'INVESTIGATED',{'sources':['official docs'],'search_scope':'docs + repo','prior_work_reviewed':True})
  self.advance(t,'DESIGNED',{'acceptance_criteria':['must persist'],'falsification_test':'fail write','competing_hypothesis':'write succeeds'})
  for paths in (['../outside.py'],['/absolute.py'],['tools/x.py','tools/x.py']):
   self.run_cli('transition','--task',t,'--to-state','IMPLEMENTED','--evidence-json',json.dumps({'changed_paths':paths,'change_summary':'invalid path set'}),ok=False)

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
 def test_append_only_events_and_receipts(self):
  t=self.create(); c=sqlite3.connect(self.db)
  with self.assertRaises(sqlite3.IntegrityError): c.execute("DELETE FROM execution_events WHERE task_id=?",(t,))
  with self.assertRaises(sqlite3.IntegrityError): c.execute("UPDATE execution_tasks SET state='TESTED' WHERE task_id=?",(t,))
  c.close()
if __name__=='__main__': unittest.main()
