import json,sqlite3,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class AdjudicationTests(unittest.TestCase):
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
   self.assertEqual(result['distinct_active_sources'],2)
   self.assertEqual(result['support_sources'],1); self.assertEqual(result['contradict_sources'],1)
   self.assertTrue(any('Source independence and study-level lineage are not assessed' in x for x in result['limitations']))
   self.assertEqual(result['review_state'],'PROPOSED')
   c=sqlite3.connect(db)
   self.assertEqual(c.execute("SELECT epistemic_status FROM claims WHERE claim_id='c1'").fetchone()[0],'HYPOTHESIS')
   self.assertEqual(c.execute("SELECT review_state FROM adjudications").fetchone()[0],'PROPOSED')
   self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
   c.close()
 def test_repeated_locators_from_one_source_do_not_claim_cross_source_corroboration(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'; c=sqlite3.connect(db); c.execute('PRAGMA foreign_keys=ON')
   c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
   c.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Test claim','HYPOTHESIS')")
   c.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s1','https://a.example','A','ACTIVE')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','first excerpt')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e2','c1','s1','SUPPORTS','p.2','second excerpt')")
   c.commit(); c.close()
   p=subprocess.run([sys.executable,str(ROOT/'tools/auren_kb.py'),'adjudicate','--db',str(db),'--claim','c1'],capture_output=True,text=True,check=True)
   result=json.loads(p.stdout)
   self.assertEqual(result['verdict'],'SUPPORTS')
   self.assertEqual(result['support'],2)
   self.assertEqual(result['active_evidence'],2)
   self.assertEqual(result['distinct_active_sources'],1)
   self.assertEqual(result['support_sources'],1)
   self.assertTrue(any('Fewer than two distinct active source IDs' in x for x in result['limitations']))
   self.assertTrue(any('Source independence and study-level lineage are not assessed' in x for x in result['limitations']))
   c=sqlite3.connect(db)
   row=c.execute('SELECT support_count,evidence_count,rationale,limitations FROM adjudications').fetchone()
   self.assertEqual(row[0],2); self.assertEqual(row[1],2)
   self.assertIn('1 distinct active source IDs',row[2])
   self.assertIn('Source independence and study-level lineage are not assessed',row[3])
   event=json.loads(c.execute("SELECT after_json FROM change_events WHERE entity_type='adjudication'").fetchone()[0])
   self.assertEqual(event['distinct_active_sources'],1)
   self.assertEqual(event['support_sources'],1)
   c.close()


 def test_two_reports_of_one_study_do_not_claim_study_independence(self):
  # Synthetic negative control: two distinct report URLs share one trial identifier.
  # The adjudicator may count source IDs, but must not infer independent studies.
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'; c=sqlite3.connect(db); c.execute('PRAGMA foreign_keys=ON')
   c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
   c.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Test claim','HYPOTHESIS')")
   c.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s1','https://reports.example/primary','Primary outcomes report SYNTHETIC-TRIAL-001','ACTIVE')")
   c.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s2','https://reports.example/follow-up','Long-term follow-up report SYNTHETIC-TRIAL-001','ACTIVE')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','primary report')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e2','c1','s2','SUPPORTS','p.2','follow-up report')")
   c.commit(); c.close()
   p=subprocess.run([sys.executable,str(ROOT/'tools/auren_kb.py'),'adjudicate','--db',str(db),'--claim','c1'],capture_output=True,text=True,check=True)
   result=json.loads(p.stdout)
   self.assertEqual(result['active_evidence'],2)
   self.assertEqual(result['distinct_active_sources'],2)
   self.assertEqual(result['support_sources'],2)
   self.assertIn('Source IDs are not study identities',result['rationale'])
   self.assertTrue(any('Source independence and study-level lineage are not assessed' in x for x in result['limitations']))
   self.assertNotIn('independent_study_count',result)
   c=sqlite3.connect(db)
   self.assertEqual(c.execute("SELECT epistemic_status FROM claims WHERE claim_id='c1'").fetchone()[0],'HYPOTHESIS')
   self.assertEqual(c.execute("SELECT review_state FROM adjudications").fetchone()[0],'PROPOSED')
   c.close()

 def test_one_real_report_covering_three_rcts_does_not_claim_study_count(self):
  # Real-world negative control: one BMJ Open report analyzes three RCTs.
  # Zafack et al. (2019), PMID 31110098, DOI 10.1136/bmjopen-2018-026953.
  # Table 1 presents three RCTs; the abstract lists a fourth registration ID (NCT02712177).
  # Preserve that distinction; one report remains one source, not a study count.
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'; c=sqlite3.connect(db); c.execute('PRAGMA foreign_keys=ON')
   c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
   c.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Source count is not study count','HYPOTHESIS')")
   summary=(
            'The abstract lists four trial registration IDs: NCT00657709, NCT00847145, '
            'NCT00721396, and NCT02712177. Table 1 presents three RCTs: '
            'NCT00721396, NCT00657709, and NCT00847145.')
   c.execute(
    "INSERT INTO sources(source_id,canonical_url,doi,title,authors,publisher,published_at,source_type,license,abstract_or_summary,status) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
    ('s1','https://pmc.ncbi.nlm.nih.gov/articles/PMC6530311/',
     '10.1136/bmjopen-2018-026953',
     'Adverse events following immunisation with four-component meningococcal serogroup B vaccine',
     'Zafack et al.','BMJ Open','2019-05-19','peer-reviewed journal article',
     'CC-BY-NC-4.0',summary,'ACTIVE'))
   c.execute(
    "INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES(?,?,?,?,?,?)",
    ('e1','c1','s1','SUPPORTS','Abstract; Methods Table 1',summary))
   c.commit(); c.close()
   p=subprocess.run([sys.executable,str(ROOT/'tools/auren_kb.py'),'adjudicate','--db',str(db),'--claim','c1'],capture_output=True,text=True,check=True)
   result=json.loads(p.stdout)
   self.assertEqual(result['active_evidence'],1)
   self.assertEqual(result['distinct_active_sources'],1)
   self.assertEqual(result['support_sources'],1)
   self.assertNotIn('independent_study_count',result)
   self.assertNotIn('study_count',result)
   self.assertTrue(any('Source independence and study-level lineage are not assessed' in x for x in result['limitations']))
   c=sqlite3.connect(db)
   stored=c.execute("SELECT doi,abstract_or_summary FROM sources WHERE source_id='s1'").fetchone()
   self.assertEqual(stored[0],'10.1136/bmjopen-2018-026953')
   for nct in ('NCT00721396','NCT00657709','NCT00847145','NCT02712177'):
    self.assertIn(nct,stored[1])
   self.assertEqual(c.execute("SELECT epistemic_status FROM claims WHERE claim_id='c1'").fetchone()[0],'HYPOTHESIS')
   self.assertEqual(c.execute("SELECT review_state FROM adjudications").fetchone()[0],'PROPOSED')
   self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
   c.close()

if __name__=='__main__': unittest.main()
