import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOL=ROOT/'tools'/'auren_research.py'
class AdaptiveResearchTests(unittest.TestCase):
 def run_cli(self, db, *args):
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
   self.assertEqual(report['recommendation'],'CONTINUE_SEARCH')
   self.assertTrue(any('Required search coverage is missing' in reason for reason in report['reasons']))
   self.assertEqual(report['results']['total'],1)
   self.assertEqual(report['results']['contradicts'],1)
   self.assertIn('cannot prove',report['warning'])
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
   import sqlite3
   with sqlite3.connect(db) as con:
    candidates=[row[0] for row in con.execute('SELECT candidate_id FROM source_candidates ORDER BY provider')]
    self.assertEqual(len(candidates),2)
    self.assertEqual(con.execute('SELECT COUNT(*) FROM research_result_candidate_links').fetchone()[0],2)
   # A single DOI-deduplicated session result must retain both provider candidate lineages.
   discovery.accept_candidate(SimpleNamespace(db=str(db),candidate_id=candidates[0]))
   # The second provider candidate has the same DOI and must resolve to the existing canonical source.
   discovery.accept_candidate(SimpleNamespace(db=str(db),candidate_id=candidates[1]))
   with sqlite3.connect(db) as con:
    chain=con.execute('''SELECT r.result_id,c.candidate_id,cs.source_id,s.title,cs.resolution_type
      FROM research_result_candidate_links rc
      JOIN research_results r ON r.result_id=rc.result_id
      JOIN source_candidates c ON c.candidate_id=rc.candidate_id
      JOIN source_candidate_source_links cs ON cs.candidate_id=c.candidate_id
      JOIN sources s ON s.source_id=cs.source_id
      ORDER BY c.candidate_id''').fetchall()
    self.assertEqual(len(chain),2)
    self.assertEqual({row[3] for row in chain},{'Shared study'})
    self.assertEqual(len({row[2] for row in chain}),1)
    self.assertEqual({row[4] for row in chain},{'CREATED','EXISTING_DOI'})
    statuses={row[0]:row[1] for row in con.execute('SELECT candidate_id,review_status FROM source_candidates')}
    self.assertEqual(set(statuses.values()),{'ACCEPTED','DUPLICATE'})
    with self.assertRaises(sqlite3.IntegrityError):
     con.execute('DELETE FROM research_result_candidate_links WHERE candidate_id=?',(candidates[0],))
    with self.assertRaises(sqlite3.IntegrityError):
     con.execute('DELETE FROM source_candidate_source_links WHERE candidate_id=?',(candidates[0],))


 def test_duplicate_query_guard_only_collapses_exact_normalized_same_role_provider(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','Query deduplication')['session_id']
   first=self.run_cli(db,'add-query','--session',sid,'--query','  AGENT   Search  ','--provider','all','--role','DISCOVERY')
   duplicate=self.run_cli(db,'add-query','--session',sid,'--query','agent search','--provider','all','--role','DISCOVERY')
   distinct_role=self.run_cli(db,'add-query','--session',sid,'--query','agent search','--provider','all','--role','COUNTER_EVIDENCE')
   self.assertEqual(first['status'],'PLANNED')
   self.assertEqual(duplicate['status'],'DUPLICATE')
   self.assertEqual(duplicate['existing_query_id'],first['query_id'])
   self.assertEqual(distinct_role['status'],'PLANNED')

 def test_stopping_review_requires_coverage_review_and_two_zero_yield_queries(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','Search stopping gate')['session_id']
   empty=self.run_cli(db,'report','--session',sid)
   self.assertEqual(empty['recommendation'],'CONTINUE_SEARCH')
   self.assertIn('No research queries', ' '.join(empty['reasons']))
   roles=[
    ('DISCOVERY',1,1),
    ('COUNTER_EVIDENCE',1,1),
    ('VALIDATION',0,0),
    ('BACKWARD_CITATION',0,0)
   ]
   query_ids={}
   for role,results,new in roles:
    q=self.run_cli(db,'add-query','--session',sid,'--query','query for '+role,'--provider','all','--role',role)
    query_ids[role]=q['query_id']
   self.run_cli(db,'record-result','--session',sid,'--query-id',query_ids['DISCOVERY'],'--provider','manual','--doi','10.5555/relevant','--title','Reviewed seed','--relevance','RELEVANT','--evidence-role','SUPPORTS')
   for role,results,new in roles:
    self.run_cli(db,'finish-query','--query-id',query_ids[role],'--status','EXECUTED','--results',str(results),'--new-results',str(new))
   ready=self.run_cli(db,'report','--session',sid)
   self.assertEqual(ready['recommendation'],'REVIEW_FOR_STOPPING')
   self.assertTrue(ready['metrics']['latest_two_queries_zero_yield'])
   self.assertIn('cannot prove',ready['warning'])

 def test_recent_new_results_or_unreviewed_records_block_stopping_review(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','No premature stopping')['session_id']
   roles=[
    ('DISCOVERY',1,1),
    ('COUNTER_EVIDENCE',1,1),
    ('VALIDATION',0,0),
    ('FORWARD_CITATION',1,1)
   ]
   query_ids={}
   for role,results,new in roles:
    q=self.run_cli(db,'add-query','--session',sid,'--query','query for '+role,'--provider','all','--role',role)
    query_ids[role]=q['query_id']
   self.run_cli(db,'record-result','--session',sid,'--query-id',query_ids['DISCOVERY'],'--provider','manual','--doi','10.5555/unreviewed','--title','Unreviewed seed')
   for role,results,new in roles:
    self.run_cli(db,'finish-query','--query-id',query_ids[role],'--status','EXECUTED','--results',str(results),'--new-results',str(new))
   report=self.run_cli(db,'report','--session',sid)
   self.assertEqual(report['recommendation'],'CONTINUE_SEARCH')
   self.assertTrue(any('zero-new-record' in reason for reason in report['reasons']))
   self.assertTrue(any('Unreviewed' in reason for reason in report['reasons']))

 def test_url_fingerprints_preserve_case_and_query_order(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','URL fingerprint safety')['session_id']
   def record(url,title):
    return self.run_cli(db,'record-result','--session',sid,'--provider','manual','--url',url,'--title',title)
   a=record('https://example.org/Case?a=1&b=2','Upper path')
   b=record('https://example.org/case?a=1&b=2','Lower path')
   c=record('https://example.org/Case?b=2&a=1','Reordered query')
   d1=record('https://example.org/Case?a=1&b=2&utm_source=tracker','Tracking variant')
   self.assertEqual(a['status'],'RECORDED')
   self.assertEqual(b['status'],'RECORDED')
   self.assertEqual(c['status'],'RECORDED')
   self.assertEqual(d1['status'],'DUPLICATE')


 def test_discovery_fingerprint_preserves_url_path_case_and_query_order(self):
  import importlib.util
  spec=importlib.util.spec_from_file_location('auren_discovery_fingerprint',ROOT/'tools'/'auren_discovery.py')
  module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
  def fp(url): return module.canonical_fingerprint({'url':url})
  original='https://example.org/Case?a=1&b=2'
  self.assertNotEqual(fp(original),fp('https://example.org/case?a=1&b=2'))
  self.assertNotEqual(fp(original),fp('https://example.org/Case?b=2&a=1'))
  self.assertEqual(fp(original),fp('https://example.org/Case?a=1&b=2&utm_source=tracker'))


 def test_query_result_counts_reject_new_count_above_total(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','Count integrity')['session_id']
   q=self.run_cli(db,'add-query','--session',sid,'--query','count integrity','--provider','manual')
   p=subprocess.run([sys.executable,str(TOOL),'finish-query','--query-id',q['query_id'],'--status','EXECUTED','--results','1','--new-results','2','--db',str(db)],capture_output=True,text=True)
   self.assertNotEqual(p.returncode,0)
   self.assertIn('--new-results cannot exceed --results',p.stderr)


 def test_failed_query_can_be_resolved_by_successful_retry_without_erasing_failure(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','Retry a failed provider query')['session_id']
   failed=self.run_cli(db,'add-query','--session',sid,'--query','original provider query','--provider','crossref')['query_id']
   self.run_cli(db,'finish-query','--query-id',failed,'--status','FAILED','--error','temporary provider outage')
   retry=self.run_cli(db,'add-query','--session',sid,'--query','retry provider query','--provider','crossref')['query_id']
   self.run_cli(db,'finish-query','--query-id',retry,'--status','EXECUTED','--results','0','--new-results','0')
   resolution=self.run_cli(db,'resolve-query','--query-id',failed,'--resolution','RETRIED','--replacement-query-id',retry,'--reason','Successful replacement attempt recorded')
   self.assertEqual(resolution['status'],'RECORDED')
   report=self.run_cli(db,'report','--session',sid)
   self.assertEqual(report['queries']['failed_or_partial'],0)
   self.assertEqual(report['queries']['resolved'],1)
   import sqlite3
   with sqlite3.connect(db) as con:
    self.assertEqual(con.execute('SELECT status FROM research_queries WHERE query_id=?',(failed,)).fetchone()[0],'FAILED')
    self.assertEqual(con.execute('SELECT COUNT(*) FROM research_query_resolutions WHERE query_id=?',(failed,)).fetchone()[0],1)

 def test_skipped_query_requires_explicit_non_applicability_resolution(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','Skipped query disposition')['session_id']
   qid=self.run_cli(db,'add-query','--session',sid,'--query','not applicable search','--provider','manual')['query_id']
   self.run_cli(db,'finish-query','--query-id',qid,'--status','SKIPPED','--error','out of scope')
   blocked=self.run_cli(db,'report','--session',sid)
   self.assertEqual(blocked['queries']['skipped'],1)
   self.assertTrue(any('Skipped queries' in x for x in blocked['reasons']))
   resolved=self.run_cli(db,'resolve-query','--query-id',qid,'--resolution','NOT_APPLICABLE','--reason','The search concept is outside the declared population and scope')
   self.assertEqual(resolved['status'],'RECORDED')
   after=self.run_cli(db,'report','--session',sid)
   self.assertEqual(after['queries']['skipped'],0)
   self.assertEqual(after['queries']['resolved'],1)

 def test_report_uses_execution_order_not_query_creation_order(self):
  import sqlite3
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','Execution order stopping gate')['session_id']
   ids={}
   for role in ('DISCOVERY','COUNTER_EVIDENCE','VALIDATION','BACKWARD_CITATION'):
    ids[role]=self.run_cli(db,'add-query','--session',sid,'--query','order '+role,'--provider','manual','--role',role)['query_id']
   self.run_cli(db,'record-result','--session',sid,'--query-id',ids['DISCOVERY'],'--provider','manual','--doi','10.5555/order-seed','--title','Reviewed relevant source','--relevance','RELEVANT')
   for role in ('VALIDATION','BACKWARD_CITATION','DISCOVERY','COUNTER_EVIDENCE'):
    count=1 if role=='DISCOVERY' else 0
    self.run_cli(db,'finish-query','--query-id',ids[role],'--status','EXECUTED','--results',str(count),'--new-results',str(count))
   # Force distinct, known execution timestamps: creation order's last two are zero-yield,
   # but the latest executed pair includes the discovery query that found a new record.
   with sqlite3.connect(db) as con:
    for role,stamp in (('VALIDATION','2026-01-01T00:00:01Z'),('BACKWARD_CITATION','2026-01-01T00:00:02Z'),('DISCOVERY','2026-01-01T00:00:03Z'),('COUNTER_EVIDENCE','2026-01-01T00:00:04Z')):
     con.execute('UPDATE research_queries SET executed_at=? WHERE query_id=?',(stamp,ids[role]))
   report=self.run_cli(db,'report','--session',sid)
   self.assertFalse(report['metrics']['latest_two_queries_zero_yield'])
   self.assertEqual([x['query_id'] for x in report['recent_queries']],[ids['COUNTER_EVIDENCE'],ids['DISCOVERY']])

 def test_result_provider_and_query_lifecycle_are_enforced(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','Result attribution and lifecycle')['session_id']
   qid=self.run_cli(db,'add-query','--session',sid,'--query','crossref only','--provider','crossref')['query_id']
   mismatch=subprocess.run([sys.executable,str(TOOL),'record-result','--session',sid,'--query-id',qid,'--provider','openalex','--doi','10.5555/mismatch','--title','Wrong provider','--db',str(db)],capture_output=True,text=True)
   self.assertNotEqual(mismatch.returncode,0)
   self.assertIn('does not match',mismatch.stderr)
   manual_mismatch=subprocess.run([sys.executable,str(TOOL),'record-result','--session',sid,'--query-id',qid,'--provider','manual','--doi','10.5555/manual-mismatch','--title','Manual provider mismatch','--db',str(db)],capture_output=True,text=True)
   self.assertNotEqual(manual_mismatch.returncode,0)
   self.assertIn('does not match',manual_mismatch.stderr)
   self.run_cli(db,'record-result','--session',sid,'--query-id',qid,'--provider','crossref','--doi','10.5555/match','--title','Correct provider')
   self.run_cli(db,'finish-query','--query-id',qid,'--status','EXECUTED','--results','1','--new-results','1')
   late=subprocess.run([sys.executable,str(TOOL),'record-result','--session',sid,'--query-id',qid,'--provider','crossref','--doi','10.5555/late','--title','Late arrival','--db',str(db)],capture_output=True,text=True)
   self.assertNotEqual(late.returncode,0)
   self.assertIn('completed query',late.stderr)

 def test_recording_results_does_not_double_count_caller_reported_totals(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'a.sqlite'
   sid=self.run_cli(db,'create','--question','Single source of query count truth')['session_id']
   qid=self.run_cli(db,'add-query','--session',sid,'--query','manual count example','--provider','manual')['query_id']
   self.run_cli(db,'record-result','--session',sid,'--query-id',qid,'--provider','manual','--doi','10.5555/count-example','--title','One manually recorded item')
   self.run_cli(db,'finish-query','--query-id',qid,'--status','EXECUTED','--results','12','--new-results','8')
   report=self.run_cli(db,'report','--session',sid)
   self.assertEqual(report['queries']['reported_results'],12)
   self.assertEqual(report['queries']['new_results'],8)
   self.assertEqual(report['results']['total'],1)


 def test_existing_schema_v4_database_migrates_to_v9_without_losing_sessions(self):
  import sqlite3
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'legacy-v4.sqlite'
   schema=(ROOT/'database'/'schema.sql').read_text(encoding='utf-8')
   legacy_schema=schema.split('-- Schema v5:',1)[0]
   with sqlite3.connect(db) as con:
    con.executescript(legacy_schema)
    con.execute("INSERT INTO research_sessions(session_id,research_question) VALUES('legacy-session','Preserve existing v4 session')")
    self.assertEqual(con.execute('SELECT MAX(version) FROM schema_migrations').fetchone()[0],4)
   self.run_cli(db,'report','--session','legacy-session')
   with sqlite3.connect(db) as con:
    self.assertEqual(con.execute('SELECT MAX(version) FROM schema_migrations').fetchone()[0],10)
    self.assertEqual(con.execute('SELECT research_question FROM research_sessions WHERE session_id=?',('legacy-session',)).fetchone()[0],'Preserve existing v4 session')
    self.assertIsNotNone(con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='research_query_resolutions'").fetchone())
    self.assertIsNotNone(con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='research_result_candidate_links'").fetchone())
    self.assertIsNotNone(con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='source_candidate_source_links'").fetchone())

if __name__=='__main__': unittest.main()
