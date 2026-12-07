#!/usr/bin/env python3
"""Bounded metadata-only discovery from OpenAlex and Crossref into AUREN's review queue."""
import argparse, hashlib, json, os, re, sqlite3, time, urllib.parse, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCHEMA=ROOT/'database'/'schema.sql'
UA='AUREN-9/0.2 (+https://github.com/gmodrasa7-rgb/AUREN-9)'
def connect(path):
    con=sqlite3.connect(path); con.row_factory=sqlite3.Row; con.execute('PRAGMA foreign_keys=ON'); return con
def ensure_db(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    with connect(path) as con: con.executescript(SCHEMA.read_text(encoding='utf-8'))
def _redacted_url(value):
    """Remove credentials and secret query parameters before persisting errors."""
    try:
        parts = urllib.parse.urlsplit(value)
        safe_query = [
            (key, "[REDACTED]" if key.lower() in {
                "api_key", "apikey", "token", "access_token", "authorization", "key", "mailto", "x-api-key", "client_secret", "password"
            } else item)
            for key, item in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        ]
        host = parts.hostname or ""
        if ":" in host and not host.startswith("["):
            host = "[" + host + "]"
        port = ":" + str(parts.port) if parts.port else ""
        return urllib.parse.urlunsplit((
            parts.scheme, host + port, parts.path,
            urllib.parse.urlencode(safe_query), ""
        ))
    except (TypeError, ValueError):
        return "<unparseable-url>"


def _safe_error(exc):
    """Sanitize URLs and known API credentials before storing provider errors."""
    message = str(exc)
    for secret in (os.getenv("OPENALEX_API_KEY"), os.getenv("CROSSREF_MAILTO")):
        if secret:
            message = message.replace(secret, "[REDACTED]")
    message = re.sub(
        r"https?://\S+",
        lambda match: _redacted_url(match.group(0)),
        message,
        flags=re.IGNORECASE,
    )
    return message[:500]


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
        skipped=0
        runid='run_'+uuid.uuid4().hex[:20]; fetched=inserted=0; error=''; status='RUNNING'
        with connect(a.db) as con: con.execute('INSERT INTO ingestion_runs(run_id,provider,query,status,requested_limit) VALUES(?,?,?,?,?)',(runid,provider,a.query,'RUNNING',a.limit))
        try:
            items=openalex(a.query,a.limit,a.timeout) if provider=='openalex' else crossref(a.query,a.limit,a.timeout)
            if not isinstance(items, list):
                raise TypeError("provider response must be a list")
            fetched=len(items)
            with connect(a.db) as con:
                for item in items:
                    if not isinstance(item, dict):
                        skipped+=1
                        continue
                    required=('provider','provider_id','title','url','year','authors','abstract','raw')
                    if any(key not in item for key in required):
                        skipped+=1
                        continue
                    if item['provider'] != provider or not item['provider_id'] or not item['title'] or not item['url']:
                        skipped+=1
                        continue
                    parsed=urllib.parse.urlsplit(str(item['url']))
                    if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password:
                        skipped+=1
                        continue
                    cid='cand_'+hashlib.sha256((provider+'|'+str(item['provider_id'])).encode()).hexdigest()[:24]
                    cur=con.execute('INSERT OR IGNORE INTO source_candidates(candidate_id,provider,provider_id,doi,title,landing_url,published_at,authors,abstract,raw_json) VALUES(?,?,?,?,?,?,?,?,?,?)',
                     (cid,provider,str(item['provider_id']),item.get('doi'),str(item['title']),str(item['url']),str(item['year']),str(item['authors']),str(item['abstract']),json.dumps(item['raw'],ensure_ascii=False)))
                    inserted+=cur.rowcount
            if skipped:
                status='PARTIAL'
                error=f'{skipped} malformed or unsafe candidate(s) skipped'
            else:
                status='SUCCEEDED'
        except Exception as exc:
            error=type(exc).__name__+': '+_safe_error(exc); status='FAILED'
        with connect(a.db) as con:
            con.execute('UPDATE ingestion_runs SET status=?,fetched_count=?,inserted_count=?,error=?,finished_at=? WHERE run_id=?',(status,fetched,inserted,error,datetime.now(timezone.utc).isoformat(),runid))
        summary.append({'provider':provider,'status':status,'fetched':fetched,'new_candidates':inserted,'skipped':skipped,'error':error})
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
        if row['doi']:
            existing=con.execute('SELECT source_id FROM sources WHERE lower(doi)=lower(?)',(row['doi'],)).fetchone()
            if existing:
                con.execute("UPDATE source_candidates SET review_status='DUPLICATE' WHERE candidate_id=?",(a.candidate_id,))
                print(json.dumps({'status':'DUPLICATE','existing_source_id':existing['source_id']},ensure_ascii=False)); return
        url=('https://doi.org/'+row['doi']) if row['doi'] else row['landing_url']
        sid='src_'+hashlib.sha256(url.encode()).hexdigest()[:20]
        con.execute('INSERT INTO sources(source_id,canonical_url,doi,title,authors,publisher,published_at,source_type,abstract_or_summary) VALUES(?,?,?,?,?,?,?,?,?)',
         (sid,url,row['doi'],row['title'],row['authors'],'OpenAlex/Crossref',row['published_at'],'academic_metadata',row['abstract']))
        con.execute("UPDATE source_candidates SET review_status='ACCEPTED' WHERE candidate_id=?",(a.candidate_id,))
    print(json.dumps({'status':'ACCEPTED','source_id':sid,'canonical_url':url},ensure_ascii=False))
def reject_candidate(a):
    ensure_db(a.db)
    with connect(a.db) as con:
        cur=con.execute("UPDATE source_candidates SET review_status='REJECTED' WHERE candidate_id=? AND review_status='PENDING'",(a.candidate_id,))
        if cur.rowcount!=1: raise SystemExit('candidate not found or not PENDING')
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
