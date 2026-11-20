import contextlib,io,json,sqlite3,subprocess,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tools.auren_kb import adjudicate
ROOT=Path(__file__).resolve().parents[1]
class AdjudicationTests(unittest.TestCase):
 def test_adjudication_reads_and_writes_with_one_immediate_transaction(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'; c=sqlite3.connect(db); c.execute('PRAGMA foreign_keys=ON')
   c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
   c.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Test claim','HYPOTHESIS')")
   c.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s1','https://a.example','A','ACTIVE')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','supports')")
   c.commit(); c.close()
   statements=[]
   def traced_connect(path):
    con=sqlite3.connect(path); con.row_factory=sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON'); con.set_trace_callback(statements.append)
    return con
   with patch('tools.auren_kb.connect',side_effect=traced_connect) as factory:
    with contextlib.redirect_stdout(io.StringIO()):
     adjudicate(SimpleNamespace(db=str(db),claim='c1'))
   self.assertEqual(factory.call_count,1)
   begin=next(i for i,s in enumerate(statements) if s.strip().upper()=='BEGIN IMMEDIATE')
   first_read=next(i for i,s in enumerate(statements) if s.lstrip().upper().startswith('SELECT'))
   self.assertLess(begin,first_read)
   self.assertTrue(any(s.lstrip().upper().startswith('INSERT INTO ADJUDICATIONS') for s in statements))
   self.assertTrue(any(s.lstrip().upper().startswith('INSERT INTO CHANGE_EVENTS') for s in statements))
 def test_mixed_evidence_creates_proposal_without_changing_claim(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'; c=sqlite3.connect(db); c.execute('PRAGMA foreign_keys=ON')
   c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
   c.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Test claim','HYPOTHESIS')")
   c.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s1','https://a.example','A','ACTIVE')")
   c.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s2','https://b.example','B','ACTIVE')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','supports')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e2','c1','s2','CONTRADICTS','p.2','contradicts')")
   c.commit(); c.close()
   p=subprocess.run([sys.executable,str(ROOT/'tools/auren_kb.py'),'adjudicate','--db',str(db),'--claim','c1'],capture_output=True,text=True,check=True)
   result=json.loads(p.stdout)
   self.assertEqual(result['verdict'],'MIXED')
   self.assertEqual(result['support'],1); self.assertEqual(result['contradict'],1)
   self.assertEqual(result['review_state'],'PROPOSED')
   c=sqlite3.connect(db)
   self.assertEqual(c.execute("SELECT epistemic_status FROM claims WHERE claim_id='c1'").fetchone()[0],'HYPOTHESIS')
   self.assertEqual(c.execute("SELECT review_state FROM adjudications").fetchone()[0],'PROPOSED')
   self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
   c.close()
 def test_unreviewed_candidate_revision_is_excluded_from_active_evidence(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'; c=sqlite3.connect(db); c.execute('PRAGMA foreign_keys=ON')
   c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
   body='old accepted body'; digest=__import__('hashlib').sha256(body.encode()).hexdigest()
   raw=json.dumps({'body_sha256':digest})
   c.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Test claim','HYPOTHESIS')")
   c.execute("INSERT INTO sources(source_id,canonical_url,title,status,content_hash) VALUES('s1','https://a.example','A','ACTIVE',?)",(digest,))
   c.execute("""INSERT INTO source_candidates(candidate_id,provider,provider_id,title,landing_url,abstract,raw_json,review_status)
    VALUES('cand1','stackexchange','stackoverflow:question:1','A','https://a.example',?,?,'PENDING')""",(body,raw))
   c.execute("INSERT INTO candidate_promotions(candidate_id,source_id,revision_hash,rationale) VALUES('cand1','s1',?,'accepted earlier version')",(digest,))
   c.execute("""INSERT INTO source_candidates(candidate_id,provider,provider_id,title,landing_url,abstract,raw_json,review_status)
    VALUES('cand2','github','owner/repo#17','A mirror','https://a.example',?,?,'ACCEPTED')""",(body,raw))
   c.execute("INSERT INTO candidate_promotions(candidate_id,source_id,revision_hash,rationale) VALUES('cand2','s1',?,'second discovery path')",(digest,))
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','old support')")
   c.commit(); c.close()
   p=subprocess.run([sys.executable,str(ROOT/'tools/auren_kb.py'),'adjudicate','--db',str(db),'--claim','c1'],capture_output=True,text=True,check=True)
   result=json.loads(p.stdout)
   self.assertEqual(result['verdict'],'INSUFFICIENT')
   self.assertEqual(result['active_evidence'],0)
   self.assertTrue(any('unaccepted or changed revision' in x for x in result['limitations']))


 def test_multiple_excerpts_from_one_source_do_not_inflate_directional_count(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'; c=sqlite3.connect(db); c.execute('PRAGMA foreign_keys=ON')
   c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
   c.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Test claim','HYPOTHESIS')")
   c.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s1','https://a.example','A','ACTIVE')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','first')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e2','c1','s1','SUPPORTS','p.2','second')")
   c.commit(); c.close()
   p=subprocess.run([sys.executable,str(ROOT/'tools/auren_kb.py'),'adjudicate','--db',str(db),'--claim','c1'],capture_output=True,text=True,check=True)
   result=json.loads(p.stdout)
   self.assertEqual(result['support'],1)
   self.assertEqual(result['source_count'],1)
   self.assertEqual(result['active_evidence'],2)
   self.assertTrue(any('independent study corroboration is NOT established' in x for x in result['limitations']))
   with sqlite3.connect(db) as con:
    row=con.execute("SELECT support_count,evidence_count FROM adjudications").fetchone()
   self.assertEqual(row,(1,2))

 def test_one_source_can_count_once_in_each_opposing_direction(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'; c=sqlite3.connect(db); c.execute('PRAGMA foreign_keys=ON')
   c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
   c.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Test claim','HYPOTHESIS')")
   c.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s1','https://a.example','A','ACTIVE')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','supports')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e2','c1','s1','CONTRADICTS','p.2','contradicts')")
   c.commit(); c.close()
   p=subprocess.run([sys.executable,str(ROOT/'tools/auren_kb.py'),'adjudicate','--db',str(db),'--claim','c1'],capture_output=True,text=True,check=True)
   result=json.loads(p.stdout)
   self.assertEqual(result['verdict'],'MIXED')
   self.assertEqual(result['support'],1)
   self.assertEqual(result['contradict'],1)
   self.assertEqual(result['source_count'],1)

if __name__=='__main__': unittest.main()
