import importlib.util, json, unittest, urllib.parse, sqlite3, tempfile, time
from pathlib import Path
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from email.message import Message
from datetime import datetime, timezone
from threading import Event, Thread
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('auren_discovery_under_test',ROOT/'tools'/'auren_discovery.py')
discovery=importlib.util.module_from_spec(spec); spec.loader.exec_module(discovery)
class DiscoveryReliabilityTests(unittest.TestCase):
 def test_doi_normalization(self):
  values=['https://doi.org/10.1234/ABC','http://dx.doi.org/10.1234/ABC','doi:10.1234/ABC','<10.1234/ABC>']
  self.assertEqual({discovery.normalize_doi(x) for x in values},{'10.1234/abc'})
 def test_retry_after_seconds_and_http_date(self):
  self.assertEqual(discovery._retry_delay('4',0),4)
  self.assertGreaterEqual(discovery._retry_delay('Wed, 21 Oct 2099 07:28:00 GMT',0),1)
  self.assertGreater(discovery._retry_delay('Wed, 21 Oct 2099 07:28:00 GMT',0),60)
 def test_retry_after_http_date_rounds_up(self):
  class FrozenDateTime(datetime):
   @classmethod
   def now(cls,tz=None):
    return cls(2026,12,7,0,0,0,900000,tzinfo=timezone.utc)
  with patch.object(discovery,'datetime',FrozenDateTime):
   self.assertEqual(discovery._retry_delay('Mon, 07 Dec 2026 00:00:02 GMT',0),2)

 def test_openalex_requests_retraction_fields_and_retains_observation(self):
  payload={'results':[{'id':'https://openalex.org/W1','doi':'https://doi.org/10.1234/ABC','title':'Test','is_retracted':True,'is_pulled':True,'pull_notice_works':[{'id':'W2','link_type':'retraction'}],'updated_date':'2026-12-01'}]}
  with patch.object(discovery,'get_json',return_value=payload) as get:
   rows=discovery.openalex('test',50,5)
  params=urllib.parse.parse_qs(urllib.parse.urlsplit(get.call_args.args[0]).query)
  self.assertEqual(params['per-page'],['50'])
  self.assertIn('is_retracted',params['select'][0])
  self.assertIn('pull_notice_works',params['select'][0])
  self.assertEqual(params['include_pulled'],['true'])
  self.assertTrue(rows[0]['provider_status']['is_retracted'])
  self.assertEqual(rows[0]['doi'],'10.1234/abc')
 def test_crossref_requests_update_metadata(self):
  payload={'message':{'items':[{'DOI':'10.1234/ABC','title':['Test'],'update-to':[{'DOI':'10.1234/XYZ','type':'retraction'}],'updated-by':[],'relation':{'has-update':[]}}]}}
  with patch.object(discovery,'get_json',return_value=payload) as get:
   rows=discovery.crossref('test',40,5)
  params=urllib.parse.parse_qs(urllib.parse.urlsplit(get.call_args.args[0]).query)
  self.assertIn('update-to',params['select'][0])
  self.assertEqual(rows[0]['provider_status']['update_to'][0]['DOI'],'10.1234/XYZ')
 def test_openalex_completion_metadata_marks_unpaged_results_partial(self):
  payload={'meta':{'count':250,'page':1,'per_page':50},'results':[{'id':'https://openalex.org/W1','doi':'https://doi.org/10.1234/ABC','title':'Test'}]}
  with patch.object(discovery,'get_json',return_value=payload):
   rows,meta=discovery.openalex('test',50,5,return_meta=True)
  self.assertEqual(len(rows),1)
  self.assertFalse(meta['provider_complete'])
  self.assertFalse(meta['pages_exhausted'])
 def test_crossref_completion_metadata_uses_total_results(self):
  payload={'message':{'total-results':1,'items':[{'DOI':'10.1234/ABC','title':['Test']}]}}
  with patch.object(discovery,'get_json',return_value=payload):
   rows,meta=discovery.crossref('test',10,5,return_meta=True)
  self.assertEqual(len(rows),1)
  self.assertTrue(meta['provider_complete'])
  self.assertTrue(meta['pages_exhausted'])

 def test_openalex_paginates_until_provider_total_is_exhausted(self):
  payloads=[
   {'meta':{'count':2,'page':1,'per_page':1},'results':[{'id':'W1','title':'one'}]},
   {'meta':{'count':2,'page':2,'per_page':1},'results':[{'id':'W2','title':'two'}]},
  ]
  with patch.dict(discovery.os.environ,{},clear=True):
   with patch.object(discovery,'get_json',side_effect=payloads) as get:
    rows,meta=discovery.openalex('test',1,5,return_meta=True,max_pages=3)
  self.assertEqual([x['provider_id'] for x in rows],['W1','W2'])
  self.assertTrue(meta['provider_complete'])
  self.assertTrue(meta['pages_exhausted'])
  self.assertEqual(len(meta['pages']),2)
  pages=[urllib.parse.parse_qs(urllib.parse.urlsplit(c.args[0]).query)['page'][0] for c in get.call_args_list]
  self.assertEqual(pages,['1','2'])

 def test_openalex_page_budget_exhaustion_is_partial(self):
  payload={'meta':{'count':250,'page':1,'per_page':100},'results':[{'id':f'W{i}'} for i in range(100)]}
  with patch.dict(discovery.os.environ,{},clear=True):
   with patch.object(discovery,'get_json',return_value=payload):
    rows,meta=discovery.openalex('test',100,5,return_meta=True,max_pages=1)
  self.assertEqual(len(rows),100)
  self.assertFalse(meta['provider_complete'])
  self.assertEqual(meta['next_page'],2)
  self.assertTrue(meta['error_reason'])

 def test_crossref_uses_cursor_and_stops_on_short_terminal_page(self):
  payloads=[
   {'message':{'total-results':3,'items':[{'DOI':'10.1/a'},{'DOI':'10.1/b'}],'next-cursor':'cursor-2'}},
   {'message':{'total-results':3,'items':[{'DOI':'10.1/c'}],'next-cursor':'cursor-3'}},
  ]
  with patch.object(discovery,'get_json',side_effect=payloads) as get:
   rows,meta=discovery.crossref('test',2,5,return_meta=True,max_pages=4)
  self.assertEqual(len(rows),3)
  self.assertTrue(meta['provider_complete'])
  self.assertTrue(meta['pages_exhausted'])
  cursors=[urllib.parse.parse_qs(urllib.parse.urlsplit(c.args[0]).query)['cursor'][0] for c in get.call_args_list]
  self.assertEqual(cursors,['*','cursor-2'])

 def test_crossref_page_budget_exhaustion_preserves_cursor_as_partial(self):
  payload={'message':{'total-results':10,'items':[{'DOI':'10.1/only'}],'next-cursor':'cursor-2'}}
  with patch.object(discovery,'get_json',return_value=payload):
   rows,meta=discovery.crossref('test',1,5,return_meta=True,max_pages=1)
  self.assertEqual(len(rows),1)
  self.assertFalse(meta['provider_complete'])
  self.assertEqual(meta['next_cursor'],'cursor-2')

 def test_malformed_provider_candidates_are_partial_not_success(self):
  from types import SimpleNamespace
  import contextlib, io
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   items=[
    {'provider':'openalex','provider_id':'W1','doi':None,'title':'valid','url':'https://openalex.org/W1',
     'year':'2026','authors':'','abstract':'','raw':{}},
    {'provider':'openalex','provider_id':'W2'},
   ]
   completion={'provider_complete':True,'total_results':1,'pages':[{'page':1,'returned_count':2}]}
   args=SimpleNamespace(db=tmp.name,provider='openalex',query='integrity',limit=5,timeout=5,
                        max_pages=2,session=None,query_id=None)
   with patch.object(discovery,'openalex',return_value=(items,completion)), contextlib.redirect_stdout(io.StringIO()):
    discovery.run(args)
   with sqlite3.connect(tmp.name) as con:
    status,fetched,inserted,error=con.execute(
     "SELECT status,fetched_count,inserted_count,error FROM ingestion_runs").fetchone()
    count=con.execute("SELECT count(*) FROM source_candidates").fetchone()[0]
   self.assertEqual(status,'PARTIAL')
   self.assertEqual((fetched,inserted,count),(2,1,1))
   self.assertIn('1 malformed',error)

 def test_provider_error_sanitizer_removes_credentials_and_url_userinfo(self):
  with patch.dict(discovery.os.environ,{'OPENALEX_API_KEY':'secret-key','OPENALEX_MAILTO':'private@example.test'},clear=True):
   error=RuntimeError('failed https://user:pass@api.openalex.org/works?api_key=secret-key&mailto=private@example.test&search=private-query')
   safe=discovery._safe_error(error)
  decoded=urllib.parse.unquote(safe)
  self.assertNotIn('secret-key',safe)
  self.assertNotIn('private@example.test',safe)
  self.assertNotIn('user:pass',safe)
  self.assertNotIn('private-query',safe)
  self.assertNotIn('/works?',safe)
  self.assertIn('https://api.openalex.org',safe)

 def test_provider_exception_is_redacted_before_database_persistence(self):
  from types import SimpleNamespace
  import contextlib, io
  secret='api-secret-987'
  url='https://api.openalex.org/works?api_key='+secret
  args=SimpleNamespace(db=':memory:',provider='openalex',query='integrity',limit=5,timeout=5,
                       max_pages=2,session=None,query_id=None)
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   args.db=tmp.name
   with patch.dict(discovery.os.environ,{'OPENALEX_API_KEY':secret},clear=True):
    with patch.object(discovery,'openalex',side_effect=RuntimeError('request failed '+url)), contextlib.redirect_stdout(io.StringIO()):
     with self.assertRaises(SystemExit):
      discovery.run(args)
   with sqlite3.connect(tmp.name) as con:
    status,error=con.execute("SELECT status,error FROM ingestion_runs").fetchone()
   self.assertEqual(status,'FAILED')
   self.assertNotIn(secret,error)
   self.assertIn('https://api.openalex.org',error)\n   self.assertNotIn('/works?',error)

 def test_provider_adapter_wrong_return_shape_is_failed(self):
  from types import SimpleNamespace
  import contextlib, io
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   args=SimpleNamespace(db=tmp.name,provider='openalex',query='integrity',limit=5,timeout=5,
                        max_pages=2,session=None,query_id=None)
   with patch.object(discovery,'openalex',return_value={'results':[]}), contextlib.redirect_stdout(io.StringIO()):
    with self.assertRaises(SystemExit):
     discovery.run(args)
   with sqlite3.connect(tmp.name) as con:
    status,error=con.execute("SELECT status,error FROM ingestion_runs").fetchone()
   self.assertEqual(status,'FAILED')
   self.assertIn('two-item tuple',error)

 def test_provider_limit_is_bounded(self):
  with self.assertRaises(ValueError): discovery.openalex('test',101,5)
  with self.assertRaises(ValueError): discovery.crossref('test',0,5)

 def test_persistent_cache_avoids_repeat_provider_request(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
   payload={'ok':True}
   response=MagicMock()
   response.__enter__.return_value.read.return_value=json.dumps(payload).encode()
   with patch.object(discovery.urllib.request,'urlopen',return_value=response) as request:
    first=discovery.get_json('https://api.openalex.org/test?api_key=secret',5,db_path=tmp.name,provider='openalex')
    second=discovery.get_json('https://api.openalex.org/test?api_key=secret',5,db_path=tmp.name,provider='openalex')
   self.assertEqual(first,second)
   self.assertEqual(request.call_count,1)
   with sqlite3.connect(tmp.name) as con:
    stored=con.execute('SELECT request_url,response_sha256 FROM provider_http_cache').fetchone()
   self.assertNotIn('secret',stored[0])
   self.assertEqual(len(stored[1]),64)
 def test_crossref_cursor_responses_are_not_cached_past_cursor_expiry(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
   def response(payload):
    item=MagicMock()
    item.__enter__.return_value.read.return_value=json.dumps(payload).encode()
    return item
   url='https://api.crossref.org/works?cursor=*&rows=2'
   with patch.object(discovery,'_acquire_provider_slot'), patch.object(discovery,'_release_provider_slot'):
    with patch.object(discovery.urllib.request,'urlopen',side_effect=[response({'message':{'items':[1]}}),response({'message':{'items':[2]}})]) as request:
     one=discovery.get_json(url,5,db_path=tmp.name,provider='crossref')
     two=discovery.get_json(url,5,db_path=tmp.name,provider='crossref')
   self.assertEqual(request.call_count,2)
   self.assertNotEqual(one,two)
   with sqlite3.connect(tmp.name) as con:
    count=con.execute('SELECT count(*) FROM provider_http_cache WHERE provider="crossref"').fetchone()[0]
   self.assertEqual(count,0)

 def test_openalex_cursor_requests_are_not_cached(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
   def response(payload):
    item=MagicMock()
    item.__enter__.return_value.read.return_value=json.dumps(payload).encode()
    return item
   url='https://api.openalex.org/works?cursor=cursor-2&api_key=secret'
   with patch.object(discovery,'_acquire_provider_slot',return_value='lease-1'), patch.object(discovery,'_release_provider_slot') as release:
    with patch.object(discovery.urllib.request,'urlopen',side_effect=[response({'page':2}),response({'page':3})]) as request:
     one=discovery.get_json(url,5,db_path=tmp.name,provider='openalex')
     two=discovery.get_json(url,5,db_path=tmp.name,provider='openalex')
   self.assertEqual(request.call_count,2)
   self.assertEqual(one,{'page':2})
   self.assertEqual(two,{'page':3})
   self.assertEqual(release.call_count,2)
   self.assertEqual(release.call_args.args[2],'lease-1')

 def test_stale_request_cannot_release_new_provider_lease(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
    con.execute("INSERT INTO provider_request_leases(provider,next_allowed_at,lease_until,lease_token) VALUES('openalex',0,9999999999,'new-owner')")
   discovery._release_provider_slot(tmp.name,'openalex','stale-owner')
   with sqlite3.connect(tmp.name) as con:
    row=con.execute("SELECT lease_until,lease_token FROM provider_request_leases WHERE provider='openalex'").fetchone()
   self.assertEqual(row,(9999999999.0,'new-owner'))

 def test_provider_slot_wait_is_bounded_by_local_budget(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
    con.execute("INSERT INTO provider_request_leases(provider,next_allowed_at,lease_until,lease_token) VALUES('openalex',?,0,'')",(time.time()+120,))
   with self.assertRaises(TimeoutError):
    discovery._acquire_provider_slot(tmp.name,'openalex',0,5,max_wait=0.1)

 def test_concurrent_request_waits_until_current_lease_is_released(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
   first=discovery._acquire_provider_slot(tmp.name,'openalex',0,5)
   sleeping=Event()
   wake=Event()
   acquired=[]
   def controlled_sleep(_seconds):
    sleeping.set()
    wake.wait(timeout=2)
   def acquire():
    acquired.append(discovery._acquire_provider_slot(tmp.name,'openalex',0,5))
   with patch.object(discovery.time,'sleep',side_effect=controlled_sleep):
    worker=Thread(target=acquire)
    worker.start()
    self.assertTrue(sleeping.wait(timeout=1))
    self.assertEqual(acquired,[])
    discovery._release_provider_slot(tmp.name,'openalex',first)
    wake.set()
    worker.join(timeout=2)
   self.assertFalse(worker.is_alive())
   self.assertEqual(len(acquired),1)
   self.assertNotEqual(first,acquired[0])
   discovery._release_provider_slot(tmp.name,'openalex',acquired[0])

 def test_release_only_clears_matching_provider_lease(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
    con.execute("INSERT INTO provider_request_leases(provider,next_allowed_at,lease_until,lease_token) VALUES('openalex',0,9999999999,'owner')")
   discovery._release_provider_slot(tmp.name,'openalex','owner')
   with sqlite3.connect(tmp.name) as con:
    row=con.execute("SELECT lease_until,lease_token FROM provider_request_leases WHERE provider='openalex'").fetchone()
   self.assertEqual(row,(0.0,''))

 def test_429_retry_after_is_shared_between_processes(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
   with patch.object(discovery.time,'time',return_value=1000):
    discovery._set_provider_backoff(tmp.name,'openalex',12)
   with sqlite3.connect(tmp.name) as con:
    next_allowed=con.execute("SELECT next_allowed_at FROM provider_request_leases WHERE provider='openalex'").fetchone()[0]
   self.assertEqual(next_allowed,1012)

 def test_429_publishes_shared_retry_after_deadline(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
   headers=Message()
   headers['Retry-After']='2'
   error=HTTPError('https://api.openalex.org/works',429,'rate limited',headers,None)
   response=MagicMock()
   response.__enter__.return_value.read.return_value=json.dumps({'ok':True}).encode()
   with patch.object(discovery,'_acquire_provider_slot',return_value='lease-x'), patch.object(discovery,'_release_provider_slot'):
    with patch.object(discovery.urllib.request,'urlopen',side_effect=[error,response]) as request:
     with patch.object(discovery.time,'sleep'):
      with patch.object(discovery,'_set_provider_backoff',wraps=discovery._set_provider_backoff) as backoff:
       result=discovery.get_json('https://api.openalex.org/works?q=test',5,max_attempts=2,db_path=tmp.name,provider='openalex')
   self.assertEqual(result,{'ok':True})
   self.assertEqual(request.call_count,2)
   backoff.assert_called_once_with(tmp.name,'openalex',2)

 def test_final_429_attempt_still_publishes_shared_deadline(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
   headers=Message()
   headers['Retry-After']='15'
   error=HTTPError('https://api.openalex.org/works',429,'rate limited',headers,None)
   before=__import__('time').time()
   with patch.object(discovery,'_acquire_provider_slot',return_value='lease-final'), patch.object(discovery,'_release_provider_slot'):
    with patch.object(discovery.urllib.request,'urlopen',side_effect=error) as request:
     with self.assertRaises(HTTPError):
      discovery.get_json('https://api.openalex.org/works?q=final',5,max_attempts=1,db_path=tmp.name,provider='openalex')
   self.assertEqual(request.call_count,1)
   with sqlite3.connect(tmp.name) as con:
    deadline=con.execute("SELECT next_allowed_at FROM provider_request_leases WHERE provider='openalex'").fetchone()[0]
   self.assertGreaterEqual(deadline,before+14)

 def test_long_429_retry_after_is_persisted_without_early_retry(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
   headers=Message()
   headers['Retry-After']='120'
   error=HTTPError('https://api.openalex.org/works',429,'rate limited',headers,None)
   with patch.object(discovery,'_acquire_provider_slot',return_value='lease-x'), patch.object(discovery,'_release_provider_slot'):
    with patch.object(discovery.urllib.request,'urlopen',side_effect=error) as request:
     with patch.object(discovery,'_set_provider_backoff',wraps=discovery._set_provider_backoff) as backoff:
      with self.assertRaises(HTTPError):
       discovery.get_json('https://api.openalex.org/works?q=test',5,max_attempts=3,db_path=tmp.name,provider='openalex')
   self.assertEqual(request.call_count,1)
   backoff.assert_called_once_with(tmp.name,'openalex',120)

 def test_provider_status_mapping_is_conservative(self):
  self.assertEqual(discovery._provider_status_observation('openalex',{'is_pulled':True,'is_retracted':False})[0],'UNKNOWN')
  self.assertEqual(discovery._provider_status_observation('openalex',{'is_retracted':True})[0],'RETRACTED')
  self.assertEqual(discovery._provider_status_observation('crossref',{'update-to':[{'DOI':'10.1234/original','type':'retraction'}]})[0],'UNKNOWN')
  self.assertEqual(discovery._provider_status_observation('crossref',{'updated-by':[{'DOI':'10.1234/notice','type':'retraction'}]})[0],'RETRACTED')
  self.assertEqual(discovery._provider_status_observation('crossref',{'updated-by':[{'DOI':'10.1234/notice','type':'correction'}]})[0],'CORRECTED')
  self.assertIsNone(discovery._provider_status_observation('crossref',{})[0])
 def test_cache_and_request_state_tables_exist(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
    names={x[0] for x in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
   self.assertTrue({'provider_http_cache','provider_request_state','provider_request_leases'} <= names)

 def test_schema_v8_migration_is_idempotent(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
    con.execute("DROP TABLE provider_request_leases")
    migration=(ROOT/'database'/'schema_v8.sql').read_text(encoding='utf-8')
    con.executescript(migration)
    con.executescript(migration)
    columns={row[1] for row in con.execute("PRAGMA table_info(provider_request_leases)")}
    version=con.execute("SELECT count(*) FROM schema_migrations WHERE version=8").fetchone()[0]
   self.assertTrue({'provider','next_allowed_at','lease_until','lease_token','updated_at'} <= columns)
   self.assertEqual(version,1)

 def test_crossref_relation_direction_is_notice_to_original(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as tmp:
   with sqlite3.connect(tmp.name) as con:
    con.executescript((ROOT/'database'/'schema.sql').read_text(encoding='utf-8'))
    con.execute("INSERT INTO sources(source_id,canonical_url,doi,title) VALUES('original','https://doi.org/10.1234/original','10.1234/original','Original')")
    con.execute("INSERT INTO sources(source_id,canonical_url,doi,title) VALUES('notice','https://doi.org/10.1234/notice','10.1234/notice','Retraction notice')")
    con.row_factory=sqlite3.Row
    discovery._record_crossref_relations(con,'notice',{'update-to':[{'DOI':'10.1234/original','type':'retraction'}]})
    relation=con.execute('SELECT from_source_id,to_source_id,relation_type FROM source_relations').fetchone()
   self.assertEqual(tuple(relation),('notice','original','RETRACTS'))

if __name__=='__main__': unittest.main()
