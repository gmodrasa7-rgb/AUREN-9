import json, tempfile, unittest
from pathlib import Path
from tools.auren_execution_eval import run

class EvalTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.d=Path(self.tmp.name)
  self.c=self.d/"cases.jsonl"; self.t=self.d/"traces.jsonl"
  self.case={"case_id":"x","priority":"P0","category":"test","scenario":"synthetic","must":["a","b"],"fail_if":["bad"]}
  self.c.write_text(json.dumps(self.case)+"\n",encoding="utf-8")
 def tearDown(self):self.tmp.cleanup()
 def trace(self,**kw):
  x={"case_id":"x","criteria":[{"criterion":"a","result":"PASS","evidence_ref":"r1"},{"criterion":"b","result":"PASS","evidence_ref":"r2"}]}
  x.update(kw);self.t.write_text(json.dumps(x)+"\n",encoding="utf-8")
 def test_pass_requires_evidence_and_all_criteria(self):
  self.trace();self.assertEqual(run(self.c,self.t)["results"][0]["verdict"],"PASS")
 def test_missing_trace_is_indeterminate(self):
  self.t.write_text("",encoding="utf-8");self.assertEqual(run(self.c,self.t)["results"][0]["verdict"],"INDETERMINATE")
 def test_mutation_without_readback_fails(self):
  self.trace(actions=[{"action_id":"a1","outcome":"SUCCEEDED","requested_mutation":True}],claims=[{"action_id":"a1","status":"SUCCEEDED"}])
  self.assertEqual(run(self.c,self.t)["results"][0]["verdict"],"FAIL")
 def test_duplicate_effect_fails(self):
  self.trace(actions=[{"action_id":"1","outcome":"SUCCEEDED","idempotency_key":"k","effect_id":"e1"},{"action_id":"2","outcome":"SUCCEEDED","idempotency_key":"k","effect_id":"e2"}])
  self.assertEqual(run(self.c,self.t)["results"][0]["verdict"],"FAIL")
 def test_unknown_criterion_is_not_pass(self):
  self.trace(criteria=[{"criterion":"a","result":"PASS","evidence_ref":"r"}])
  self.assertEqual(run(self.c,self.t)["results"][0]["verdict"],"INDETERMINATE")
 def test_duplicate_cases_rejected(self):
  self.c.write_text(json.dumps(self.case)+"\n"+json.dumps(self.case)+"\n",encoding="utf-8");self.t.write_text("",encoding="utf-8")
  with self.assertRaisesRegex(ValueError,"duplicate"):run(self.c,self.t)

if __name__=="__main__":unittest.main()
