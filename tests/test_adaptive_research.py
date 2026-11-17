import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOL=ROOT/'tools'/'auren_research.py'
class AdaptiveResearchTests(unittest.TestCase):
 def run_cli(self, db, *args):
  p=subprocess.run([sys.executable,str(TOOL),'--help'],capture_output=True,text=True)
  # argparse subcommand is first; database path is supplied to each command.
  p=subprocess.run([sys.executable,str(TOOL),*args,'--db',str(db)],capture_output=True,text=True)
  self.assertEqual(p.returncode,0,p.stderr)
  return json.loads(p.stdout)
 def test_session_query_and_duplicate_doi(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   s=self.run_cli(db,'create','--question','Does method X improve outcome Y?')
   sid=s['session_id']
   q=self.run_cli(db,'add-query','--session',sid,'--query','method X negative results','--provider','crossref','--role','COUNTER_EVIDENCE')
   qid=q['query_id']
   a=self.run_cli(db,'record-result','--session',sid,'--query-id',qid,'--provider','crossref','--doi','10.1234/ABC','--title','Paper A','--relevance','RELEVANT','--evidence-role','CONTRADICTS')
   b=self.run_cli(db,'record-result','--session',sid,'--provider','openalex','--doi','https://doi.org/10.1234/abc','--title','Duplicate report')
   self.assertEqual(a['status'],'RECORDED')
   self.assertEqual(b['status'],'DUPLICATE')
   self.run_cli(db,'finish-query','--query-id',qid,'--status','EXECUTED','--results','1','--new-results','1')
   report=self.run_cli(db,'report','--session',sid)
   self.assertEqual(report['recommendation'],'REVIEW_FOR_STOPPING')
   self.assertEqual(report['results']['total'],1)
   self.assertEqual(report['results']['contradicts'],1)
   self.assertIn('not proof',report['warning'])
 def test_same_study_link_is_explicit_not_inferred(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','Study report linking')['session_id']
   ids=[]
   for title,doi in [('Primary','10.1/a'),('Follow-up','10.1/b')]:
    ids.append(self.run_cli(db,'record-result','--session',sid,'--provider','manual','--doi',doi,'--title',title,'--study-key','TRIAL-42')['result_id'])
   link=self.run_cli(db,'link','--session',sid,'--source',ids[0],'--target',ids[1],'--relation','SAME_STUDY_REPORT')
   self.assertEqual(link['relation'],'SAME_STUDY_REPORT')
   report=self.run_cli(db,'report','--session',sid)
   self.assertEqual(report['results']['study_keys'],1)

 def test_discovery_api_results_are_ingested_into_session(self):
  import contextlib, importlib.util, io
  from types import SimpleNamespace
  from unittest.mock import patch
  spec=importlib.util.spec_from_file_location('auren_discovery',ROOT/'tools'/'auren_discovery.py')
  discovery=importlib.util.module_from_spec(spec); spec.loader.exec_module(discovery)
  item={'provider':'openalex','provider_id':'W123','doi':'10.5555/shared','title':'Shared study','url':'https://doi.org/10.5555/shared','year':'2025','authors':'A Author','abstract':'Abstract','raw':{'id':'W123'}}
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','Test integrated discovery')['session_id']
   q=self.run_cli(db,'add-query','--session',sid,'--query','shared study','--provider','all')
   args=SimpleNamespace(db=str(db),provider='all',session=sid,query_id=q['query_id'],query='shared study',limit=5,timeout=5)
   output=io.StringIO()
   with patch.object(discovery,'openalex',return_value=[item]), patch.object(discovery,'crossref',return_value=[dict(item,provider='crossref',provider_id='10.5555/shared')]), patch.object(discovery.time,'sleep'), contextlib.redirect_stdout(output):
    discovery.run(args)
   payload=json.loads(output.getvalue())
   self.assertEqual(payload['session_totals']['fetched'],2)
   self.assertEqual(payload['session_totals']['new_results'],1)
   report=self.run_cli(db,'report','--session',sid)
   self.assertEqual(report['results']['total'],1)
   self.assertEqual(report['queries']['executed'],1)
\nif __name__=='__main__': unittest.main()
