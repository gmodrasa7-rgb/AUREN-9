#!/usr/bin/env python3
"""Bounded metadata-only discovery from OpenAlex and Crossref into AUREN's review queue."""
import argparse, hashlib, json, os, sqlite3, time, urllib.parse, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCHEMA=ROOT/'database'/'schema.sql'
SYNC_SCHEMA=ROOT/'database'/'sync_schema.sql'
try:
    from .auren_sync import enqueue_domain_event
    from .auren_authorization import authorize_action
    from .auren_identity import local_principal_id
except ImportError:
    from auren_sync import enqueue_domain_event
    from auren_authorization import authorize_action
    from auren_identity import local_principal_id
UA='AUREN-9/0.2 (+https://github.com/gmodrasa7-rgb/AUREN-9)'
def authorize_write(con, action, resource, parameters):
    now=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    return authorize_action(con,actor_id=local_principal_id(),action=action,resource=resource,parameters=parameters,now=now)
def connect(path):
    con=sqlite3.connect(path); con.row_factory=sqlite3.Row; con.execute('PRAGMA foreign_keys=ON')
    con.executescript(SYNC_SCHEMA.read_text(encoding='utf-8'))
    return con
def ensure_db(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    with connect(path) as con:
        con.executescript(SCHEMA.read_text(encoding='utf-8'))
        con.executescript(SYNC_SCHEMA.read_text(encoding='utf-8'))
def get_json(url,timeout):
    req=urllib.request.Request(url,headers={'User-Agent':UA,'Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as res: return json.loads(res.read().decode('utf-8'))
def abstract_from_inverted(inv):
    if not isinstance(inv,dict): return ''
    words={}
    for word,positions in inv.items():
        for pos in positions: words[int(pos)]=word
    return ' '.join(words[k] for k in sorted(words))
def openalex(query,limit,timeout):
    params={'search':query,'per-page':min(limit,25),'select':'id,doi,title,publication_year,authorships,primary_location,abstract_inverted_index'}
    key=os.getenv('OPENALEX_API_KEY')
    if key: params['api_key']=key
    data=get_json('https://api.openalex.org/works?'+urllib.parse.urlencode(params),timeout)
    out=[]
    for w in data.get('results',[]):
        doi=(w.get('doi') or '').replace('https://doi.org/','').strip().lower() or None
        loc=(w.get('primary_location') or {}).get('landing_page_url')
        authors=', '.join((x.get('author') or {}).get('display_name','') for x in w.get('authorships',[])[:8])
        out.append({'provider':'openalex','provider_id':w.get('id',''),'doi':doi,'title':w.get('title') or 'Untitled','url':loc or (('https://doi.org/'+doi) if doi else w.get('id','')),'year':str(w.get('publication_year') or ''),'authors':authors,'abstract':abstract_from_inverted(w.get('abstract_inverted_index')),'raw':w})
    return out
def crossref(query,limit,timeout):
    params={'query.bibliographic':query,'rows':min(limit,25),'select':'DOI,title,author,published,URL,type,container-title'}
    mailto=os.getenv('CROSSREF_MAILTO')
    if mailto: params['mailto']=mailto
    data=get_json('https://api.crossref.org/works?'+urllib.parse.urlencode(params),timeout)
    out=[]
    for w in data.get('message',{}).get('items',[]):
        doi=(w.get('DOI') or '').lower() or None
        date=w.get('published',{}).get('date-parts',[[None]])[0]
        year=str(date[0]) if date and date[0] else ''
        authors=', '.join(' '.join(filter(None,[a.get('given'),a.get('family')])) for a in w.get('author',[])[:8])
        title=(w.get('title') or ['Untitled'])[0]
        out.append({'provider':'crossref','provider_id':doi or w.get('URL',''),'doi':doi,'title':title,'url':(('https://doi.org/'+doi) if doi else w.get('URL','')),'year':year,'authors':authors,'abstract':w.get('abstract',''),'raw':w})
    return out
def run(a):
    ensure_db(a.db); providers=['openalex','crossref'] if a.provider=='all' else [a.provider]; summary=[]
    for provider in providers:
        runid='run_'+uuid.uuid4().hex[:20]; fetched=inserted=0; error=''; status='RUNNING'
        with connect(a.db) as con:
            authorize_write(con,'discovery.ingest',a.db,{'provider':provider,'query':a.query,'limit':a.limit})
            con.execute('INSERT INTO ingestion_runs(run_id,provider,query,status,requested_limit) VALUES(?,?,?,?,?)',(runid,provider,a.query,'RUNNING',a.limit))
            run_row=con.execute('SELECT * FROM ingestion_runs WHERE run_id=?',(runid,)).fetchone()
            enqueue_domain_event(con,event_type='INGESTION_RUN_UPSERT',aggregate_type='ingestion_run',aggregate_id=runid,payload=dict(run_row))
        try:
            items=openalex(a.query,a.limit,a.timeout) if provider=='openalex' else crossref(a.query,a.limit,a.timeout); fetched=len(items)
            with connect(a.db) as con:
                authorize_write(con,'discovery.ingest',a.db,{'provider':provider,'query':a.query,'limit':a.limit})
                for item in items:
                    if not item['url'] or not item['provider_id']: continue
                    cid='cand_'+hashlib.sha256((provider+'|'+item['provider_id']).encode()).hexdigest()[:24]
                    cur=con.execute('INSERT OR IGNORE INTO source_candidates(candidate_id,provider,provider_id,doi,title,landing_url,published_at,authors,abstract,raw_json) VALUES(?,?,?,?,?,?,?,?,?,?)',
                     (cid,provider,item['provider_id'],item['doi'],item['title'],item['url'],item['year'],item['authors'],item['abstract'],json.dumps(item['raw'],ensure_ascii=False)))
                    inserted+=cur.rowcount
                    if cur.rowcount == 1:
                        candidate_row=con.execute('SELECT * FROM source_candidates WHERE candidate_id=?',(cid,)).fetchone()
                        enqueue_domain_event(con,event_type='SOURCE_CANDIDATE_UPSERT',aggregate_type='source_candidate',aggregate_id=cid,payload=dict(candidate_row))
            status='SUCCEEDED'
        except Exception as exc:
            error=type(exc).__name__+': '+str(exc)[:500]; status='FAILED'
        with connect(a.db) as con:
            authorize_write(con,'discovery.ingest',a.db,{'provider':provider,'query':a.query,'limit':a.limit,'status':status})
            con.execute('UPDATE ingestion_runs SET status=?,fetched_count=?,inserted_count=?,error=?,finished_at=? WHERE run_id=?',(status,fetched,inserted,error,datetime.now(timezone.utc).isoformat(),runid))
            run_row=con.execute('SELECT * FROM ingestion_runs WHERE run_id=?',(runid,)).fetchone()
            enqueue_domain_event(con,event_type='INGESTION_RUN_UPSERT',aggregate_type='ingestion_run',aggregate_id=runid,payload=dict(run_row))
        summary.append({'provider':provider,'status':status,'fetched':fetched,'new_candidates':inserted,'error':error})
        if provider=='openalex' and len(providers)>1: time.sleep(1.2)
    print(json.dumps({'query':a.query,'limit_per_provider':a.limit,'runs':summary},ensure_ascii=False,indent=2))
    if all(x['status']=='FAILED' for x in summary): raise SystemExit(1)
def list_candidates(a):
    ensure_db(a.db)
    with connect(a.db) as con: rows=con.execute('SELECT candidate_id,provider,doi,title,landing_url,published_at,review_status FROM source_candidates WHERE review_status=? ORDER BY discovered_at DESC LIMIT ?',(a.status,a.limit)).fetchall()
    print(json.dumps([dict(r) for r in rows],ensure_ascii=False,indent=2))
def accept_candidate(a):
    ensure_db(a.db)
    with connect(a.db) as con:
        row=con.execute('SELECT * FROM source_candidates WHERE candidate_id=?',(a.candidate_id,)).fetchone()
        if not row: raise SystemExit('candidate not found')
        if row['review_status']!='PENDING': raise SystemExit('only PENDING candidates can be accepted')
        authorize_write(con,'discovery.review',a.candidate_id,{'decision':'ACCEPTED','doi':row['doi'],'landing_url':row['landing_url']})
        if row['doi']:
            existing=con.execute('SELECT source_id FROM sources WHERE lower(doi)=lower(?)',(row['doi'],)).fetchone()
            if existing:
                con.execute("UPDATE source_candidates SET review_status='DUPLICATE' WHERE candidate_id=?",(a.candidate_id,))
                updated=con.execute('SELECT * FROM source_candidates WHERE candidate_id=?',(a.candidate_id,)).fetchone()
                enqueue_domain_event(con,event_type='SOURCE_CANDIDATE_UPSERT',aggregate_type='source_candidate',aggregate_id=a.candidate_id,payload=dict(updated))
                result={'status':'DUPLICATE','existing_source_id':existing['source_id']}
            else:
                result=None
        else:
            result=None
        if result is None:
            url=('https://doi.org/'+row['doi']) if row['doi'] else row['landing_url']
            sid='src_'+hashlib.sha256(url.encode()).hexdigest()[:20]
            con.execute('INSERT INTO sources(source_id,canonical_url,doi,title,authors,publisher,published_at,source_type,abstract_or_summary) VALUES(?,?,?,?,?,?,?,?,?)',
             (sid,url,row['doi'],row['title'],row['authors'],'OpenAlex/Crossref',row['published_at'],'academic_metadata',row['abstract']))
            source_row=con.execute('SELECT * FROM sources WHERE source_id=?',(sid,)).fetchone()
            enqueue_domain_event(con,event_type='SOURCE_UPSERT',aggregate_type='source',aggregate_id=sid,payload=dict(source_row))
            con.execute("UPDATE source_candidates SET review_status='ACCEPTED' WHERE candidate_id=?",(a.candidate_id,))
            updated=con.execute('SELECT * FROM source_candidates WHERE candidate_id=?',(a.candidate_id,)).fetchone()
            enqueue_domain_event(con,event_type='SOURCE_CANDIDATE_UPSERT',aggregate_type='source_candidate',aggregate_id=a.candidate_id,payload=dict(updated))
            result={'status':'ACCEPTED','source_id':sid,'canonical_url':url}
    print(json.dumps(result,ensure_ascii=False))
def reject_candidate(a):
    ensure_db(a.db)
    with connect(a.db) as con:
        authorize_write(con,'discovery.review',a.candidate_id,{'decision':'REJECTED'})
        cur=con.execute("UPDATE source_candidates SET review_status='REJECTED' WHERE candidate_id=? AND review_status='PENDING'",(a.candidate_id,))
        if cur.rowcount!=1: raise SystemExit('candidate not found or not PENDING')
        row=con.execute('SELECT * FROM source_candidates WHERE candidate_id=?',(a.candidate_id,)).fetchone()
        enqueue_domain_event(con,event_type='SOURCE_CANDIDATE_UPSERT',aggregate_type='source_candidate',aggregate_id=a.candidate_id,payload=dict(row))
    print(json.dumps({'status':'REJECTED','candidate_id':a.candidate_id},ensure_ascii=False))
def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(required=True)
    q=s.add_parser('discover'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--query',required=True); q.add_argument('--provider',choices=['openalex','crossref','all'],default='all'); q.add_argument('--limit',type=int,default=10); q.add_argument('--timeout',type=int,default=20); q.set_defaults(func=run)
    q=s.add_parser('list'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--status',choices=['PENDING','ACCEPTED','REJECTED','DUPLICATE'],default='PENDING'); q.add_argument('--limit',type=int,default=20); q.set_defaults(func=list_candidates)
    q=s.add_parser('accept'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--candidate-id',required=True); q.set_defaults(func=accept_candidate)
    q=s.add_parser('reject'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--candidate-id',required=True); q.set_defaults(func=reject_candidate)
    a=p.parse_args()
    if hasattr(a,'limit') and not 1<=a.limit<=25: p.error('--limit must be between 1 and 25')
    if hasattr(a,'timeout') and not 3<=a.timeout<=60: p.error('--timeout must be between 3 and 60 seconds')
    a.func(a)
if __name__=='__main__': main()
