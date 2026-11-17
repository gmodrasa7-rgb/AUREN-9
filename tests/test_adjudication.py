import json,sqlite3,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class AdjudicationTests(unittest.TestCase):
 def test_mixed_evidence_creates_proposal_without_changing_claim(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'; c=sqlite3.connect(db); c.execute('PRAGMA foreign_keys=ON')
   c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
   c.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Test claim','HYPOTHESIS')")
   c.execute("INSERT INTO sources(source_id,canonical_url,title,status,authors,publisher) VALUES('s1','https://a.example','A','ACTIVE','Alice Smith, Bob Jones','Publisher X')")
   c.execute("INSERT INTO sources(source_id,canonical_url,title,status,authors,publisher) VALUES('s2','https://b.example','B','ACTIVE','Alice Smith, Carol Lee','Publisher Y')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','supports')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e2','c1','s2','CONTRADICTS','p.2','contradicts')")
   c.commit(); c.close()
   p=subprocess.run([sys.executable,str(ROOT/'tools/auren_kb.py'),'adjudicate','--db',str(db),'--claim','c1'],capture_output=True,text=True,check=True)
   result=json.loads(p.stdout)
   self.assertEqual(result['verdict'],'MIXED')
   self.assertEqual(result['support'],1); self.assertEqual(result['contradict'],1)
   self.assertEqual(result['review_state'],'PROPOSED')\n   self.assertFalse(result['independence_audit']['independence_established'])\n   self.assertEqual(len(result['independence_audit']['pairs_with_overlap_signals']),1)\n   self.assertIn('shared_author',result['independence_audit']['pairs_with_overlap_signals'][0]['signals'])
   c=sqlite3.connect(db)
   self.assertEqual(c.execute("SELECT epistemic_status FROM claims WHERE claim_id='c1'").fetchone()[0],'HYPOTHESIS')
   self.assertEqual(c.execute("SELECT review_state FROM adjudications").fetchone()[0],'PROPOSED')
   self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
   c.close()
if __name__=='__main__': unittest.main()
