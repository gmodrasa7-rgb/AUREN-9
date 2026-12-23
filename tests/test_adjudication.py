import json,sqlite3,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class AdjudicationTests(unittest.TestCase):
 def _db(self,d):
  db=Path(d)/'a.sqlite'; c=sqlite3.connect(db); c.execute('PRAGMA foreign_keys=ON')
  c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
  c.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Test claim','HYPOTHESIS')")
  c.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s1','https://a.example','A','ACTIVE')")
  c.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s2','https://b.example','B','ACTIVE')")
  return db,c
 def _run(self,db):
  p=subprocess.run([sys.executable,str(ROOT/'tools/auren_kb.py'),'adjudicate','--db',str(db),'--claim','c1'],capture_output=True,text=True,check=True)
  return json.loads(p.stdout)
 def test_mixed_evidence_creates_proposal_without_changing_claim(self):
  with tempfile.TemporaryDirectory() as d:
   db,c=self._db(d)
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','supports')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e2','c1','s2','CONTRADICTS','p.2','contradicts')")
   c.commit(); c.close()
   result=self._run(db)
   self.assertEqual(result['verdict'],'MIXED')
   self.assertEqual(result['support'],1); self.assertEqual(result['contradict'],1)
   self.assertEqual(result['source_count'],2); self.assertEqual(result['active_evidence'],2)
   self.assertEqual(result['review_state'],'PROPOSED')
   c=sqlite3.connect(db)
   self.assertEqual(c.execute("SELECT epistemic_status FROM claims WHERE claim_id='c1'").fetchone()[0],'HYPOTHESIS')
   self.assertEqual(c.execute("SELECT review_state FROM adjudications").fetchone()[0],'PROPOSED')
   self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
   c.close()
 def test_multiple_excerpts_from_one_source_do_not_inflate_source_count(self):
  with tempfile.TemporaryDirectory() as d:
   db,c=self._db(d)
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','first excerpt')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e2','c1','s1','SUPPORTS','p.2','second excerpt')")
   c.commit(); c.close()
   result=self._run(db)
   self.assertEqual(result['verdict'],'SUPPORTS')
   self.assertEqual(result['support'],1)
   self.assertEqual(result['source_count'],1)
   self.assertEqual(result['active_evidence'],2)
   self.assertTrue(any('independent study corroboration is NOT established' in x for x in result['limitations']))
 def test_adjudication_list_filters_proposed_and_all_states(self):
  with tempfile.TemporaryDirectory() as d:
   db,c=self._db(d)
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','supports')")
   c.commit(); c.close()
   self._run(db)
   for state in ('PROPOSED','ALL'):
    p=subprocess.run([sys.executable,str(ROOT/'tools/auren_kb.py'),'adjudications','--db',str(db),'--state',state],capture_output=True,text=True,check=True)
    rows=json.loads(p.stdout)
    self.assertEqual(len(rows),1)
    self.assertEqual(rows[0]['review_state'],'PROPOSED')
if __name__=='__main__': unittest.main()
