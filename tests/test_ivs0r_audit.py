import hashlib, json, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from ivs0r_audit import audit_task, _probe_trigger_rejection
CLI=ROOT/'tools'/'auren_tasks.py'

class IVS0RAuditTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.db=str(Path(self.tmp.name)/'audit.sqlite')
  subprocess.run([sys.executable,str(CLI),'init','--db',self.db],check=True,capture_output=True,text=True)
  self.task=json.loads(subprocess.run([sys.executable,str(CLI),'create','--db',self.db,'--objective','audit test','--implementer-id','writer-1','--idempotency-key','audit-1','--acceptance-json','["criterion A"]'],check=True,capture_output=True,text=True).stdout)['task_id']
 def tearDown(self): self.tmp.cleanup()
 def advance(self,state,evidence):
  subprocess.run([sys.executable,str(CLI),'transition','--db',self.db,'--task',self.task,'--to-state',state,'--evidence-json',json.dumps(evidence)],check=True,capture_output=True,text=True)
 def complete(self):
  self.advance('INVESTIGATED',{'sources':['official docs'],'search_scope':'official docs + repo','prior_work_reviewed':True,
   'context_retrieval':{'outcome':'FOUND','search_completed':True,'searched_sources':['AUREN-9 README','open PRs'],
    'source_refs':['README.md','PR#140'],'record_state':'CURRENT','retrieval_method':'repository and PR search','scope_match':True}})
  self.advance('DESIGNED',{'acceptance_criteria':['criterion A'],'falsification_test':'force regression failure','competing_hypothesis':'existing code already guarantees it'})
  self.advance('IMPLEMENTED',{'changed_paths':['tools/change.py'],'change_summary':'add verified behavior'})
  self.advance('TESTED',{'command':'python -m unittest','exit_code':0,'environment':'Python 3.11','output_sha256':'a'*64,'output_reference':'https://github.com/example/repo/actions/runs/1'})
  self.advance('VERIFIED',{'verifier_id':'reviewer-2','verifier_role':'independent reviewer','verification_method':'fresh checkout and read-back','evidence_refs':['https://github.com/example/repo/pull/1'],'acceptance_results':[{'criterion':'criterion A','result':'PASS','evidence_ref':'sha256:abc'}]})
  self.advance('COMMITTED',{'commit_sha':'b'*40,'commit_url':'https://github.com/example/repo/commit/'+'b'*40})
  self.advance('PERSISTED',{'expected_sha256':'c'*64,'observed_sha256':'c'*64,'readback_reference':'https://github.com/example/repo/blob/main/file'})
 def test_complete_ledger_is_structurally_valid_but_not_self_certified(self):
  self.complete()
  result=audit_task(self.db,self.task)
  self.assertEqual(result['structural_status'],'PASS', json.dumps(result, ensure_ascii=False))
  self.assertEqual(result['verdict'],'INDETERMINATE')
  self.assertEqual(result['findings'],[])
 def test_blocked_task_resume_record_is_audited(self):
  self.advance('BLOCKED',{'blocker':'missing dependency'})
  result=audit_task(self.db,self.task)
  self.assertEqual(result['structural_status'],'PASS')
  self.assertEqual(result['verdict'],'INDETERMINATE')
  self.assertEqual(result['findings'],[])
 def test_missing_context_provenance_is_detected_even_with_rehashed_receipt(self):
  self.complete()
  con=sqlite3.connect(self.db)
  con.row_factory=sqlite3.Row
  con.execute('DROP TRIGGER execution_receipts_no_update')
  con.execute('DROP TRIGGER execution_events_no_update')
  receipt=con.execute("SELECT receipt_id,payload_json FROM execution_receipts WHERE task_id=? AND stage='INVESTIGATION'",(self.task,)).fetchone()
  evidence=json.loads(receipt['payload_json'])
  evidence.pop('context_retrieval',None)
  raw=json.dumps(evidence,ensure_ascii=False,sort_keys=True,separators=(',',':'))
  digest=hashlib.sha256(raw.encode('utf-8')).hexdigest()
  con.execute('UPDATE execution_receipts SET payload_json=?,payload_sha256=? WHERE receipt_id=?',(raw,digest,receipt['receipt_id']))
  event=con.execute("SELECT event_id,payload_json FROM execution_events WHERE task_id=? AND action='STATE_TRANSITION' AND to_state='INVESTIGATED'",(self.task,)).fetchone()
  payload=json.loads(event['payload_json'])
  payload['evidence']=evidence
  payload['receipt_sha256']=digest
  event_raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':'))
  con.execute('UPDATE execution_events SET payload_json=? WHERE event_id=?',(event_raw,event['event_id']))
  con.commit()
  con.close()
  result=audit_task(self.db,self.task)
  self.assertEqual(result['verdict'],'FAIL')
  self.assertTrue(any('lacks structured context_retrieval evidence' in item for item in result['findings']))

 def test_orphan_receipt_without_ledger_event_is_detected(self):
  self.complete()
  con=sqlite3.connect(self.db)
  raw=json.dumps({'exit_code':0,'command':'forged','environment':'test','output_sha256':'a'*64,'output_reference':'https://example.invalid'},sort_keys=True,separators=(',',':'))
  con.execute("INSERT INTO execution_receipts(receipt_id,task_id,stage,payload_json,payload_sha256,recorded_at) VALUES(?,?,?,?,?,?)",
              ("rcp_orphan",self.task,"TEST",raw,hashlib.sha256(raw.encode()).hexdigest(),"2099-01-01T00:00:00Z"))
  con.commit()
  con.close()
  result=audit_task(self.db,self.task)
  self.assertEqual(result['verdict'],'FAIL')
  self.assertTrue(any('no matching ledger event' in x for x in result['findings']))

 def test_receipt_event_digest_binding_detects_tamper(self):
  self.complete()
  subprocess.run([sys.executable,str(CLI),'receipt','--db',self.db,'--task',self.task,'--stage','FAILURE','--payload-json','{"failure":"test receipt"}'],check=True,capture_output=True,text=True)
  con=sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_events_no_update')
  row=con.execute("SELECT sequence,payload_json FROM execution_events WHERE task_id=? AND action='RECEIPT_RECORDED' ORDER BY sequence DESC LIMIT 1",(self.task,)).fetchone()
  payload=json.loads(row[1])
  payload['payload_sha256']='f'*64
  con.execute("UPDATE execution_events SET payload_json=? WHERE task_id=? AND sequence=?",(json.dumps(payload),self.task,row[0]))
  con.commit()
  con.close()
  result=audit_task(self.db,self.task)
  self.assertEqual(result['verdict'],'FAIL')
  self.assertTrue(any('recorded receipt digest does not match' in x for x in result['findings']))

 def test_receipt_tampering_is_detected(self):
  self.complete()
  con=sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_receipts_no_update')
  con.execute("UPDATE execution_receipts SET payload_json='{}' WHERE task_id=? AND stage='TEST'",(self.task,))
  con.commit(); con.close()
  result=audit_task(self.db,self.task)
  self.assertEqual(result['verdict'],'FAIL')
  self.assertTrue(any('SHA-256 mismatch' in x for x in result['findings']))

 def test_missing_integrity_triggers_are_detected(self):
  self.complete()
  required = [
   'execution_tasks_state_guard',
   'execution_events_no_update',
   'execution_events_no_delete',
   'execution_receipts_no_update',
   'execution_receipts_no_delete',
  ]
  con = sqlite3.connect(self.db)
  for name in required:
   con.execute(f'DROP TRIGGER {name}')
  con.commit()
  con.close()
  result = audit_task(self.db, self.task)
  self.assertEqual(result['verdict'], 'FAIL')
  for name in required:
   self.assertTrue(
    any(f'required integrity trigger is missing: {name}' in item for item in result['findings']),
    name,
   )

 def test_malformed_acceptance_json_returns_audit_failure(self):
  con = sqlite3.connect(self.db)
  con.execute("UPDATE execution_tasks SET acceptance_json='{' WHERE task_id=?", (self.task,))
  con.commit()
  con.close()
  result = audit_task(self.db, self.task)
  self.assertEqual(result['verdict'], 'FAIL')
  self.assertTrue(any('acceptance_json is invalid JSON' in item for item in result['findings']))

 def test_malformed_receipt_json_returns_audit_failure_not_exception(self):
  self.complete()
  con = sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_receipts_no_update')
  con.execute("UPDATE execution_receipts SET payload_json='{' WHERE task_id=? AND stage='TEST'", (self.task,))
  con.commit()
  con.close()
  result = audit_task(self.db, self.task)
  self.assertEqual(result['verdict'], 'FAIL')
  self.assertTrue(any('invalid JSON' in item for item in result['findings']))

 def test_noop_trigger_with_expected_name_is_detected(self):
  self.complete()
  con = sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_events_no_update')
  con.execute('CREATE TRIGGER execution_events_no_update BEFORE UPDATE ON execution_events BEGIN SELECT 1; END')
  con.commit()
  con.close()
  result = audit_task(self.db, self.task)
  self.assertEqual(result['verdict'], 'FAIL')
  self.assertTrue(any('integrity trigger definition mismatch: execution_events_no_update' in item for item in result['findings']))


 def test_noop_trigger_cannot_spoof_definition_with_string_literals(self):
  self.complete()
  con = sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_events_no_update')
  con.execute("CREATE TRIGGER execution_events_no_update BEFORE UPDATE ON execution_events BEGIN SELECT 'before update on execution_events'; SELECT 'execution_events is append-only'; END")
  con.commit()
  con.close()
  result = audit_task(self.db, self.task)
  self.assertEqual(result['verdict'], 'FAIL')
  self.assertTrue(any('integrity trigger definition mismatch: execution_events_no_update' in item for item in result['findings']))
 def test_behavior_probe_detects_noop_append_only_trigger(self):
  self.complete()
  con = sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_events_no_update')
  con.execute('CREATE TRIGGER execution_events_no_update BEFORE UPDATE ON execution_events BEGIN SELECT 1; END')
  con.commit()
  con.close()
  result = audit_task(self.db, self.task)
  self.assertEqual(result['verdict'], 'FAIL')
  self.assertTrue(any('behavior failure: execution_events_no_update allowed a forbidden mutation' in x for x in result['findings']))

 def test_behavior_probe_detects_noop_state_guard(self):
  self.complete()
  con = sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_tasks_state_guard')
  con.execute('CREATE TRIGGER execution_tasks_state_guard BEFORE UPDATE OF state ON execution_tasks BEGIN SELECT 1; END')
  con.commit()
  con.close()
  result = audit_task(self.db, self.task)
  self.assertEqual(result['verdict'], 'FAIL')
  self.assertTrue(any('execution_tasks_state_guard allowed an illegal transition' in x for x in result['findings']))
 def test_audit_trigger_probes_do_not_modify_source_database(self):
  self.complete()
  before = Path(self.db).read_bytes()
  result = audit_task(self.db, self.task)
  after = Path(self.db).read_bytes()
  self.assertEqual(result['verdict'], 'INDETERMINATE', json.dumps(result, ensure_ascii=False))
  self.assertEqual(before, after)
 def test_probe_insert_failure_is_not_misreported_as_trigger_success(self):
  con = sqlite3.connect(':memory:')
  con.execute("CREATE TABLE probe_rows (id INTEGER PRIMARY KEY, value TEXT CHECK(value='allowed'))")
  findings = []
  _probe_trigger_rejection(con, 'probe_guard',
   'INSERT INTO probe_rows(id,value) VALUES(?,?)', (1,'rejected-by-check'),
   'UPDATE probe_rows SET value=? WHERE id=?', ('changed',1), findings)
  self.assertEqual(len(findings), 1)
  self.assertIn('probe row insertion failed', findings[0])
  self.assertNotIn('allowed a forbidden mutation', findings[0])
  con.close()

 def test_probe_mutation_rejection_is_distinguished_from_insert_failure(self):
  con = sqlite3.connect(':memory:')
  con.execute('CREATE TABLE probe_rows (id INTEGER PRIMARY KEY, value TEXT)')
  con.execute("CREATE TRIGGER probe_rows_no_update BEFORE UPDATE ON probe_rows BEGIN SELECT RAISE(ABORT,'append only'); END")
  findings = []
  _probe_trigger_rejection(con, 'probe_guard',
   'INSERT INTO probe_rows(id,value) VALUES(?,?)', (1,'seed'),
   'UPDATE probe_rows SET value=? WHERE id=?', ('changed',1), findings)
  self.assertEqual(findings, [])
  self.assertIsNone(con.execute('SELECT value FROM probe_rows WHERE id=1').fetchone())
  con.close()
 def test_behavior_probe_detects_noop_event_delete_trigger(self):
  self.complete()
  con = sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_events_no_delete')
  con.execute('CREATE TRIGGER execution_events_no_delete BEFORE DELETE ON execution_events BEGIN SELECT 1; END')
  con.commit(); con.close()
  result = audit_task(self.db, self.task)
  self.assertEqual(result['verdict'], 'FAIL')
  self.assertTrue(any('execution_events_no_delete allowed a forbidden mutation' in x for x in result['findings']))

 def test_behavior_probe_detects_noop_receipt_update_trigger(self):
  self.complete()
  con = sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_receipts_no_update')
  con.execute('CREATE TRIGGER execution_receipts_no_update BEFORE UPDATE ON execution_receipts BEGIN SELECT 1; END')
  con.commit(); con.close()
  result = audit_task(self.db, self.task)
  self.assertEqual(result['verdict'], 'FAIL')
  self.assertTrue(any('execution_receipts_no_update allowed a forbidden mutation' in x for x in result['findings']))

 def test_behavior_probe_detects_noop_receipt_delete_trigger(self):
  self.complete()
  con = sqlite3.connect(self.db)
  con.execute('DROP TRIGGER execution_receipts_no_delete')
  con.execute('CREATE TRIGGER execution_receipts_no_delete BEFORE DELETE ON execution_receipts BEGIN SELECT 1; END')
  con.commit(); con.close()
  result = audit_task(self.db, self.task)
  self.assertEqual(result['verdict'], 'FAIL')
  self.assertTrue(any('execution_receipts_no_delete allowed a forbidden mutation' in x for x in result['findings']))
if __name__=='__main__': unittest.main()
