#!/usr/bin/env python3
"""Bounded metadata-only discovery from OpenAlex and Crossref into AUREN's review queue."""
import argparse, hashlib, json, math, os, re, sqlite3, time, urllib.error, urllib.parse, urllib.request, uuid
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCHEMA=ROOT/'database'/'schema.sql'
UA='AUREN-9/0.2 (+https://github.com/gmodrasa7-rgb/AUREN-9)'
def connect(path):
    con=sqlite3.connect(path); con.row_factory=sqlite3.Row; con.execute('PRAGMA foreign_keys=ON'); return con
def ensure_db(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    with connect(path) as con: con.executescript(SCHEMA.read_text(encoding='utf-8'))
def _retry_delay(retry_after,attempt):
    """Honor Retry-After seconds or HTTP-date, with a bounded fallback."""
    if retry_after:
        try: return max(1,int(retry_after.strip()))
        except (TypeError,ValueError):
            try:
                when=parsedate_to_datetime(retry_after)
                if when.tzinfo is None: when=when.replace(tzinfo=timezone.utc)
                return max(1,math.ceil((when-datetime.now(timezone.utc)).total_seconds()))
            except (TypeError,ValueError,OverflowError): pass
    return min(8,2**attempt)
def _redacted_url(url):
    """Remove URL userinfo and secret query parameters before persisting diagnostics."""
    try:
        parts=urllib.parse.urlsplit(url)
        query=urllib.parse.parse_qsl(parts.query,keep_blank_values=True)
        sensitive={'api_key','apikey','token','access_token','authorization','key',
                   'mailto','x-api-key','client_secret','password'}
        safe=urllib.parse.urlencode([(k,'[REDACTED]' if k.lower() in sensitive else v) for k,v in query])
        host=parts.hostname or ''
        if ':' in host and not host.startswith('['): host='['+host+']'
        port=':'+str(parts.port) if parts.port else ''
        return urllib.parse.urlunsplit((parts.scheme,host+port,parts.path,safe,''))
    except (TypeError,ValueError):
        return '<unparseable-url>'


def _safe_error(exc):
    """Redact credentials and remove URL paths/query terms from persisted diagnostics."""
    message=str(exc)
    for secret in (os.getenv('OPENALEX_API_KEY'),os.getenv('CROSSREF_MAILTO'),os.getenv('OPENALEX_MAILTO')):
        if secret: message=message.replace(secret,'[REDACTED]')
    def safe_origin(match):
        try:
            parts=urllib.parse.urlsplit(match.group(0))
            host=parts.hostname or ''
            if ':' in host and not host.startswith('['): host='['+host+']'
            port=':'+str(parts.port) if parts.port else ''
            return urllib.parse.urlunsplit((parts.scheme,host+port,'','',''))
        except (TypeError,ValueError):
            return '[URL REDACTED]'
    return re.sub(r'https?://\S+',safe_origin,message,flags=re.IGNORECASE)[:500]


def _cache_read(db_path,url,now=None):
    if not db_path: return None
    now=time.time() if now is None else now
    key=hashlib.sha256(url.encode('utf-8')).hexdigest()
    try:
        with connect(db_path) as con:
            row=con.execute('SELECT response_json,response_sha256 FROM provider_http_cache WHERE cache_key=? AND expires_at>?',(key,now)).fetchone()
        if not row: return None
        if hashlib.sha256(row['response_json'].encode('utf-8')).hexdigest()!=row['response_sha256']: return None
        return json.loads(row['response_json'])
    except (sqlite3.Error,ValueError,TypeError):
        return None

def _cache_write(db_path,url,provider,payload,ttl):
    if not db_path: return
    raw=json.dumps(payload,ensure_ascii=False,separators=(',',':'))
    key=hashlib.sha256(url.encode('utf-8')).hexdigest()
    digest=hashlib.sha256(raw.encode('utf-8')).hexdigest()
    with connect(db_path) as con:
        con.execute('INSERT OR REPLACE INTO provider_http_cache(cache_key,provider,request_url,response_json,response_sha256,expires_at,status_code) VALUES(?,?,?,?,?,?,200)',
          (key,provider,_redacted_url(url),raw,digest,time.time()+ttl))

def _acquire_provider_slot(db_path,provider,interval,timeout,max_wait=60.0):
    """Acquire a fenced provider lease; fail closed instead of waiting indefinitely."""
    if not db_path: return None
    started=time.monotonic()
    while True:
        now=time.time()
        token=uuid.uuid4().hex
        with connect(db_path) as con:
            con.execute('PRAGMA busy_timeout=10000')
            con.execute('BEGIN IMMEDIATE')
            row=con.execute(
                'SELECT next_allowed_at,lease_until FROM provider_request_leases WHERE provider=?',
                (provider,)
            ).fetchone()
            next_at=float(row['next_allowed_at']) if row else 0.0
            lease_until=float(row['lease_until']) if row else 0.0
            wait=max(next_at,lease_until)-now
            if wait<=0:
                lease_seconds=max(float(timeout)+30.0,60.0)
                con.execute(
                    "INSERT INTO provider_request_leases(provider,next_allowed_at,lease_until,lease_token) "
                    "VALUES(?,?,?,?) ON CONFLICT(provider) DO UPDATE SET "
                    "next_allowed_at=excluded.next_allowed_at,lease_until=excluded.lease_until,"
                    "lease_token=excluded.lease_token,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')",
                    (provider,now+interval,now+lease_seconds,token)
                )
                return token
        elapsed=time.monotonic()-started
        remaining=max_wait-elapsed
        if wait>max_wait or remaining<=0:
            raise TimeoutError(
                f"Provider {provider} request deferred; shared lease/rate limit requires "
                f"{math.ceil(wait)}s wait, local wait budget is {max_wait:.0f}s"
            )
        time.sleep(min(wait,remaining,1.0))


def _set_provider_backoff(db_path,provider,delay):
    """Publish HTTP Retry-After to every process sharing this provider database."""
    if not db_path: return
    until=time.time()+max(0.0,float(delay))
    with connect(db_path) as con:
        con.execute('PRAGMA busy_timeout=10000')
        con.execute('BEGIN IMMEDIATE')
        con.execute(
            "INSERT INTO provider_request_leases(provider,next_allowed_at,lease_until,lease_token) "
            "VALUES(?,?,0,'') ON CONFLICT(provider) DO UPDATE SET "
            "next_allowed_at=MAX(provider_request_leases.next_allowed_at,excluded.next_allowed_at),"
            "updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')",
            (provider,until)
        )


def _release_provider_slot(db_path,provider,lease_token):
    """Release only the lease still owned by this request."""
    if not db_path or not lease_token: return
    with connect(db_path) as con:
        con.execute(
            "UPDATE provider_request_leases SET lease_until=0,lease_token='',"
            "updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') "
            "WHERE provider=? AND lease_token=?",
            (provider,lease_token)
        )


def get_json(url,timeout,max_attempts=3,db_path=None,provider=None):
    """Cached JSON GET with cross-process pacing, fenced leases and shared 429 backoff."""
    host=urllib.parse.urlsplit(url).netloc.lower()
    provider=provider or ('crossref' if 'crossref' in host else 'openalex' if 'openalex' in host else host)
    ttl=max(0,int(os.getenv('AUREN_PROVIDER_CACHE_TTL','21600')))
    query_params=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    # Any cursor is a continuation token; never persist/replay cursor-page responses.
    cursor_request='cursor' in query_params
    if db_path and ttl and not cursor_request:
        cached=_cache_read(db_path,url)
        if cached is not None: return cached
    if provider=='crossref':
        interval=0.34 if os.getenv('CROSSREF_MAILTO') else 1.0
    elif provider=='openalex':
        interval=(1/30) if os.getenv('OPENALEX_API_KEY') else 0.1
    else: interval=1.0
    last_error=None
    for attempt in range(max_attempts):
        lease_token=_acquire_provider_slot(db_path,provider,interval,timeout)
        req=urllib.request.Request(url,headers={'User-Agent':UA,'Accept':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=timeout) as res:
                payload=json.loads(res.read().decode('utf-8'))
                if db_path and ttl and not cursor_request: _cache_write(db_path,url,provider,payload,ttl)
                return payload
        except urllib.error.HTTPError as exc:
            last_error=exc
            if exc.code==429:
                delay=_retry_delay(exc.headers.get('Retry-After','') if exc.headers else '',attempt)
                # Publish the server deadline even when this is the final local attempt.
                _set_provider_backoff(db_path,provider,delay)
                # Do not retry early or sleep an unbounded workflow for long server delays.
                if delay>60 or attempt+1>=max_attempts:
                    raise
            else:
                if exc.code not in (408,500,502,503,504) or attempt+1>=max_attempts:
                    raise
                delay=_retry_delay(exc.headers.get('Retry-After','') if exc.headers else '',attempt)
        except (urllib.error.URLError,TimeoutError,ConnectionError) as exc:
            last_error=exc
            if attempt+1>=max_attempts: raise
            delay=_retry_delay('',attempt)
        finally:
            _release_provider_slot(db_path,provider,lease_token)
        time.sleep(delay)
    raise last_error
def normalize_doi(value):
    """Normalize DOI strings and common resolver URL forms without altering suffix punctuation."""
    doi=(value or '').strip().strip('<>').strip()
    if not doi: return None
    lower=doi.lower()
    for prefix in ('https://doi.org/','http://doi.org/','https://dx.doi.org/','http://dx.doi.org/','doi:'):
        if lower.startswith(prefix):
            doi=doi[len(prefix):].strip(); break
    return urllib.parse.unquote(doi).strip().lower() or None
def abstract_from_inverted(inv):
    if not isinstance(inv,dict): return ''
    words={}
    for word,positions in inv.items():
        for pos in positions: words[int(pos)]=word
    return ' '.join(words[k] for k in sorted(words))
def openalex(query,limit,timeout,db_path=None,return_meta=False,max_pages=5):
    """Retrieve a bounded set of OpenAlex pages; never infer completion from page one."""
    if not 1 <= limit <= 100: raise ValueError('limit must be between 1 and 100')
    if not 1 <= max_pages <= 100: raise ValueError('max_pages must be between 1 and 100')
    params={'search':query,'per-page':limit,'include_pulled':'true','select':'id,doi,title,publication_year,authorships,primary_location,abstract_inverted_index,is_retracted,is_pulled,pull_notice_works,updated_date'}
    key=os.getenv('OPENALEX_API_KEY')
    mailto=os.getenv('OPENALEX_MAILTO')
    if key: params['api_key']=key; params['cursor']='*'
    else: params['page']=1
    if mailto: params['mailto']=mailto
    out=[]; seen=set(); page_receipts=[]; total=None; next_cursor=None
    complete=False; next_page=None; error=''
    for page_no in range(1,max_pages+1):
        try:
            data=get_json('https://api.openalex.org/works?'+urllib.parse.urlencode(params),timeout,db_path=db_path,provider='openalex')
        except Exception as exc:
            error=type(exc).__name__+': '+_safe_error(exc)[:300]
            if not page_receipts: raise
            break
        results=data.get('results',[])
        meta=data.get('meta') or {}
        if isinstance(meta,dict) and isinstance(meta.get('count'),int): total=meta['count']
        page_receipts.append({'page':page_no,'returned_count':len(results)})
        for w in results:
            pid=w.get('id') or ''
            if pid and pid in seen: continue
            if pid: seen.add(pid)
            doi=normalize_doi(w.get('doi'))
            loc=(w.get('primary_location') or {}).get('landing_page_url')
            authors=', '.join((x.get('author') or {}).get('display_name','') for x in w.get('authorships',[])[:8])
            out.append({'provider':'openalex','provider_id':pid,'doi':doi,'title':w.get('title') or 'Untitled','url':loc or (('https://doi.org/'+doi) if doi else pid),'year':str(w.get('publication_year') or ''),'authors':authors,'abstract':abstract_from_inverted(w.get('abstract_inverted_index')),'provider_status':{'is_retracted':w.get('is_retracted'),'is_pulled':w.get('is_pulled'),'pull_notice_works':w.get('pull_notice_works') or [],'updated_date':w.get('updated_date')},'raw':w})
        if key:
            next_cursor=meta.get('next_cursor') if isinstance(meta,dict) else None
            if next_cursor:
                params['cursor']=next_cursor
            elif not results:
                complete=True
                break
            else:
                error='OpenAlex cursor returned no continuation before an empty terminal page'
                break
        else:
            if isinstance(total,int) and len(out)>=total:
                complete=True
                break
            next_page=page_no+1
            if page_no*limit>=10000:
                error='OpenAlex basic paging limit reached at 10,000 results; cursor paging requires an API key'
                break
            params['page']=next_page
    if not complete and not error:
        error=f'max_pages={max_pages} reached; continuation remains'
    completion={'total_results':total,'returned_count':len(out),'provider_complete':True if complete else False,
      'pages_exhausted':complete,'truncated':not complete,'next_cursor':next_cursor if key else None,
      'next_page':next_page,'pages':page_receipts,'completeness_basis':'DOCUMENTED_TERMINAL' if complete else 'INCOMPLETE_OR_UNKNOWN','error_reason':error}
    return (out,completion) if return_meta else out

def crossref(query,limit,timeout,db_path=None,return_meta=False,max_pages=5):
    """Retrieve Crossref cursor pages with a bounded request budget."""
    if not 1 <= limit <= 1000: raise ValueError('limit must be between 1 and 1000')
    if not 1 <= max_pages <= 100: raise ValueError('max_pages must be between 1 and 100')
    params={'query.bibliographic':query,'rows':limit,'select':'DOI,title,author,published,URL,type,container-title,update-to,updated-by,relation,created,deposited,indexed','cursor':'*'}
    mailto=os.getenv('CROSSREF_MAILTO')
    if mailto: params['mailto']=mailto
    out=[]; seen=set(); page_receipts=[]; total=None; next_cursor=None
    complete=False; error=''
    for page_no in range(1,max_pages+1):
        try:
            data=get_json('https://api.crossref.org/works?'+urllib.parse.urlencode(params),timeout,db_path=db_path,provider='crossref')
        except Exception as exc:
            error=type(exc).__name__+': '+_safe_error(exc)[:300]
            if not page_receipts: raise
            break
        message=data.get('message') or {}
        items=message.get('items',[])
        if isinstance(message.get('total-results'),int): total=message['total-results']
        page_receipts.append({'page':page_no,'returned_count':len(items)})
        for w in items:
            doi=normalize_doi(w.get('DOI'))
            pid=doi or w.get('URL','')
            if pid and pid in seen: continue
            if pid: seen.add(pid)
            date=w.get('published',{}).get('date-parts',[[None]])[0]
            year=str(date[0]) if date and date[0] else ''
            authors=', '.join(' '.join(filter(None,[a.get('given'),a.get('family')])) for a in w.get('author',[])[:8])
            title=(w.get('title') or ['Untitled'])[0]
            out.append({'provider':'crossref','provider_id':pid,'doi':doi,'title':title,'url':(('https://doi.org/'+doi) if doi else w.get('URL','')),'year':year,'authors':authors,'abstract':w.get('abstract',''),'provider_status':{'update_to':w.get('update-to') or [],'updated_by':w.get('updated-by') or [],'relation':w.get('relation') or {},'deposited':w.get('deposited') or {},'indexed':w.get('indexed') or {}},'raw':w})
        next_cursor=message.get('next-cursor')
        if len(items)<limit or not next_cursor:
            complete=True
            break
        params['cursor']=next_cursor
    if not complete and not error:
        error=f'max_pages={max_pages} reached; Crossref cursor remains'
    completion={'total_results':total,'returned_count':len(out),'provider_complete':True if complete else False,
      'pages_exhausted':complete,'truncated':not complete,'next_cursor':next_cursor if not complete else None,
      'pages':page_receipts,'completeness_basis':'DOCUMENTED_TERMINAL' if complete else 'INCOMPLETE_OR_UNKNOWN','error_reason':error}
    return (out,completion) if return_meta else out

def canonical_fingerprint(item):
    doi=normalize_doi(item.get('doi')) or ''
    if doi:
        canonical='doi:'+doi
    else:
        raw=(item.get('url') or '').strip()
        try:
            p=urllib.parse.urlsplit(raw)
            host=(p.hostname or '').lower()
            if host:
                port=f':{p.port}' if p.port else ''
                kept=[]
                for part in p.query.split('&') if p.query else []:
                    key=urllib.parse.unquote_plus(part.split('=',1)[0]).lower()
                    if key.startswith('utm_') or key in {'fbclid','gclid'}: continue
                    kept.append(part)
                canonical=urllib.parse.urlunsplit((p.scheme.lower(),host+port,p.path or '/', '&'.join(kept),''))
            else:
                canonical=raw
        except Exception:
            canonical=raw
    return hashlib.sha256(canonical.encode()).hexdigest() if canonical else ''

def run(a):
    ensure_db(a.db)
    providers=['openalex','crossref'] if a.provider=='all' else [a.provider]
    if bool(a.session) != bool(a.query_id):
        raise SystemExit('--session and --query-id must be supplied together')
    if a.session:
        with connect(a.db) as con:
            q=con.execute('SELECT session_id,provider,status FROM research_queries WHERE query_id=?',(a.query_id,)).fetchone()
            if not q or q['session_id']!=a.session: raise SystemExit('query does not belong to session')
            if q['status']!='PLANNED': raise SystemExit('query must be PLANNED')
            if q['provider'] not in (a.provider,'all'):
                raise SystemExit('query provider must match discovery --provider')
    summary=[]; total_fetched=total_new=0
    for provider in providers:
        runid='run_'+uuid.uuid4().hex[:20]; fetched=inserted=research_inserted=0; error=''; status='RUNNING'; completion={}
        with connect(a.db) as con:
            con.execute('INSERT INTO ingestion_runs(run_id,provider,query,status,requested_limit) VALUES(?,?,?,?,?)',(runid,provider,a.query,'RUNNING',a.limit))
        skipped=0
        try:
            provider_result=openalex(a.query,a.limit,a.timeout,a.db,return_meta=True,max_pages=getattr(a,'max_pages',5)) if provider=='openalex' else crossref(a.query,a.limit,a.timeout,a.db,return_meta=True,max_pages=getattr(a,'max_pages',5))
            if not isinstance(provider_result,tuple) or len(provider_result)!=2:
                raise TypeError('provider adapter must return a two-item tuple')
            items,completion=provider_result
            if not isinstance(items,list) or not isinstance(completion,dict):
                raise TypeError('provider adapter must return (list, completion-dict)')
            fetched=len(items)
            if completion.get('provider_complete') is not True:
                total=completion.get('total_results')
                error=(f"Incomplete provider coverage: returned {fetched} of {total} records" if isinstance(total,int) else "Provider total-result count unavailable; pagination completeness unverified")
                error += "; bounded pagination stopped before documented terminal state: "+str(completion.get("error_reason") or "unknown")
                status='PARTIAL'
            with connect(a.db) as con:
                for item in items:
                    if not isinstance(item,dict):
                        skipped+=1
                        continue
                    required=('provider','provider_id','doi','title','url','year','authors','abstract','raw')
                    if any(key not in item for key in required):
                        skipped+=1
                        continue
                    if item.get('provider')!=provider or not item.get('provider_id') or not item.get('title') or not item.get('url'):
                        skipped+=1
                        continue
                    try:
                        parsed=urllib.parse.urlsplit(str(item['url']))
                        safe_url=(parsed.scheme in ('http','https') and bool(parsed.hostname)
                                  and not parsed.username and not parsed.password)
                    except ValueError:
                        safe_url=False
                    if not safe_url:
                        skipped+=1
                        continue
                    cid='cand_'+hashlib.sha256((provider+'|'+str(item['provider_id'])).encode()).hexdigest()[:24]
                    cur=con.execute('INSERT OR IGNORE INTO source_candidates(candidate_id,provider,provider_id,doi,title,landing_url,published_at,authors,abstract,raw_json) VALUES(?,?,?,?,?,?,?,?,?,?)',
                     (cid,provider,str(item['provider_id']),item.get('doi'),str(item['title']),str(item['url']),str(item['year']),str(item['authors']),str(item['abstract']),json.dumps(item['raw'],ensure_ascii=False)))
                    inserted+=cur.rowcount
                    if a.session:
                        fp=canonical_fingerprint(item)
                        if fp:
                            rid='res_'+uuid.uuid4().hex[:20]
                            cur2=con.execute('INSERT OR IGNORE INTO research_results(result_id,session_id,query_id,provider,provider_record_id,canonical_url,doi,title,published_at,record_fingerprint) VALUES(?,?,?,?,?,?,?,?,?,?)',
                             (rid,a.session,a.query_id,provider,item['provider_id'],item['url'],item.get('doi') or '',item['title'],item['year'],fp))
                            research_inserted+=cur2.rowcount
            if skipped:
                status='PARTIAL'
                skip_reason=f'{skipped} malformed or unsafe candidate(s) skipped'
                error=(error+'; ' if error else '')+skip_reason
            if status!='PARTIAL': status='SUCCEEDED'
        except Exception as exc:
            error=type(exc).__name__+': '+_safe_error(exc); status='FAILED'
        with connect(a.db) as con:
            con.execute('UPDATE ingestion_runs SET status=?,fetched_count=?,inserted_count=?,error=?,finished_at=? WHERE run_id=?',(status,fetched,inserted,error,datetime.now(timezone.utc).isoformat(),runid))
        summary.append({'provider':provider,'status':status,'fetched':fetched,'new_candidates':inserted,'new_session_results':research_inserted,'error':error,'skipped':skipped,'pages':completion.get('pages',[]),'next_page':completion.get('next_page'),'next_cursor':completion.get('next_cursor')})
        total_fetched+=fetched; total_new+=research_inserted
        if provider=='openalex' and len(providers)>1: time.sleep(1.2)
    if a.session:
        final_status='FAILED' if all(x['status']=='FAILED' for x in summary) else ('PARTIAL' if any(x['status'] in ('FAILED','PARTIAL') for x in summary) else 'EXECUTED')
        errors='; '.join(x['provider']+': '+x['error'] for x in summary if x['error'])
        with connect(a.db) as con:
            con.execute('UPDATE research_queries SET status=?,result_count=?,new_result_count=?,error=?,executed_at=? WHERE query_id=? AND status="PLANNED"',
             (final_status,total_fetched,total_new,errors,datetime.now(timezone.utc).isoformat(),a.query_id))
    print(json.dumps({'query':a.query,'limit_per_provider':a.limit,'session_id':a.session or None,'query_id':a.query_id or None,'runs':summary,'session_totals':{'fetched':total_fetched,'new_results':total_new}},ensure_ascii=False,indent=2))
    if all(x['status']=='FAILED' for x in summary): raise SystemExit(1)
def list_candidates(a):
    ensure_db(a.db)
    with connect(a.db) as con: rows=con.execute('SELECT candidate_id,provider,doi,title,landing_url,published_at,review_status FROM source_candidates WHERE review_status=? ORDER BY discovered_at DESC LIMIT ?',(a.status,a.limit)).fetchall()
    print(json.dumps([dict(r) for r in rows],ensure_ascii=False,indent=2))

def _provider_status_observation(provider,raw):
    """Classify the current record, respecting the direction of update relationships."""
    if provider=='openalex':
        retracted=raw.get('is_retracted')
        pulled=raw.get('is_pulled')
        if retracted is True: return 'RETRACTED','OpenAlex is_retracted=true'
        if pulled is True: return 'UNKNOWN','OpenAlex is_pulled=true; includes retraction, withdrawal, and removal'
        if retracted is False and pulled is False: return 'ACTIVE','OpenAlex explicitly reports is_retracted=false and is_pulled=false'
        return None,''
    if provider=='crossref':
        updated_by=raw.get('updated-by') or []
        update_to=raw.get('update-to') or []
        types={str(x.get('type','')).lower() for x in updated_by if isinstance(x,dict)}
        relation=raw.get('relation') or {}
        relation_types={str(k).lower() for k in relation} if isinstance(relation,dict) else set()
        if any('retract' in x for x in types) or any('retract' in x for x in relation_types):
            return 'RETRACTED','Crossref updated-by/relation indicates this original record was retracted'
        if any(('correct' in x or 'corrig' in x or 'errat' in x) for x in types) or any(('correct' in x or 'corrig' in x or 'errat' in x) for x in relation_types):
            return 'CORRECTED','Crossref updated-by/relation indicates this original record was corrected'
        if update_to:
            return 'UNKNOWN','This record appears to be an update notice pointing to another DOI; do not classify the notice itself as retracted'
        if updated_by or relation:
            return 'UNKNOWN','Crossref update/relation metadata requires manual interpretation'
    return None,''

def _crossref_relation_type(update_type):
    kind=str(update_type or '').lower()
    if kind=='retraction': return 'RETRACTS'
    if kind in ('correction','corrigendum','erratum'): return 'CORRECTS'
    if kind=='new_version': return 'VERSION_OF'
    return None

def _record_crossref_relations(con,sid,raw):
    """Record notice-to-target relations only when both DOI records are already present."""
    entries=[]
    for item in (raw.get('update-to') or []):
        if isinstance(item,dict): entries.append((sid,item))
    for item in (raw.get('updated-by') or []):
        if isinstance(item,dict): entries.append((None,item))
    for source_id,item in entries:
        target_doi=normalize_doi(item.get('DOI') or item.get('doi'))
        relation_type=_crossref_relation_type(item.get('type'))
        if not target_doi or not relation_type: continue
        target=con.execute('SELECT source_id FROM sources WHERE lower(doi)=lower(?)',(target_doi,)).fetchone()
        if not target: continue
        from_id=source_id or target['source_id']
        to_id=target['source_id'] if source_id else sid
        if from_id==to_id: continue
        con.execute('INSERT OR IGNORE INTO source_relations(relation_id,from_source_id,to_source_id,relation_type,basis,notes) VALUES(?,?,?,?,?,?)',
          ('rel_'+uuid.uuid4().hex[:20],from_id,to_id,relation_type,'CROSSREF_UPDATE_METADATA',
           'Crossref type='+str(item.get('type',''))+'; linked DOI='+target_doi))

def accept_candidate(a):
    ensure_db(a.db)
    with connect(a.db) as con:
        row=con.execute('SELECT * FROM source_candidates WHERE candidate_id=?',(a.candidate_id,)).fetchone()
        if not row: raise SystemExit('candidate not found')
        if row['review_status']!='PENDING': raise SystemExit('only PENDING candidates can be accepted')
        if row['doi']:
            normalized_doi=normalize_doi(row['doi'])
            existing=con.execute('SELECT source_id FROM sources WHERE lower(doi)=lower(?)',(normalized_doi,)).fetchone()
            if existing:
                con.execute("UPDATE source_candidates SET review_status='DUPLICATE' WHERE candidate_id=?",(a.candidate_id,))
                print(json.dumps({'status':'DUPLICATE','existing_source_id':existing['source_id']},ensure_ascii=False)); return
        url=('https://doi.org/'+normalized_doi) if row['doi'] else row['landing_url']
        sid='src_'+hashlib.sha256(url.encode()).hexdigest()[:20]
        con.execute('INSERT INTO sources(source_id,canonical_url,doi,title,authors,publisher,published_at,source_type,abstract_or_summary) VALUES(?,?,?,?,?,?,?,?,?)',
         (sid,url,row['doi'],row['title'],row['authors'],'OpenAlex/Crossref',row['published_at'],'academic_metadata',row['abstract']))
        con.execute("UPDATE source_candidates SET review_status='ACCEPTED' WHERE candidate_id=?",(a.candidate_id,))
        try: raw=json.loads(row['raw_json'])
        except (TypeError,ValueError): raw={}
        observed,details=_provider_status_observation(row['provider'],raw)
        if observed:
            raw_hash=hashlib.sha256(row['raw_json'].encode('utf-8')).hexdigest()
            con.execute('INSERT INTO source_status_checks(check_id,source_id,provider,observed_status,provider_record_id,raw_metadata_hash,details) VALUES(?,?,?,?,?,?,?)',
              ('chk_'+uuid.uuid4().hex[:20],sid,row['provider'],observed,row['provider_id'],raw_hash,details))
        if row['provider']=='crossref':
            _record_crossref_relations(con,sid,raw)
    print(json.dumps({'status':'ACCEPTED','source_id':sid,'canonical_url':url},ensure_ascii=False))
def reject_candidate(a):
    ensure_db(a.db)
    with connect(a.db) as con:
        cur=con.execute("UPDATE source_candidates SET review_status='REJECTED' WHERE candidate_id=? AND review_status='PENDING'",(a.candidate_id,))
        if cur.rowcount!=1: raise SystemExit('candidate not found or not PENDING')
    print(json.dumps({'status':'REJECTED','candidate_id':a.candidate_id},ensure_ascii=False))
def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(required=True)
    q=s.add_parser('discover'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--query',required=True); q.add_argument('--provider',choices=['openalex','crossref','all'],default='all'); q.add_argument('--limit',type=int,default=10); q.add_argument('--max-pages',type=int,default=5); q.add_argument('--timeout',type=int,default=20); q.add_argument('--session'); q.add_argument('--query-id'); q.set_defaults(func=run)
    q=s.add_parser('list'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--status',choices=['PENDING','ACCEPTED','REJECTED','DUPLICATE'],default='PENDING'); q.add_argument('--limit',type=int,default=20); q.set_defaults(func=list_candidates)
    q=s.add_parser('accept'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--candidate-id',required=True); q.set_defaults(func=accept_candidate)
    q=s.add_parser('reject'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--candidate-id',required=True); q.set_defaults(func=reject_candidate)
    a=p.parse_args()
    if hasattr(a,'limit') and not 1<=a.limit<=25: p.error('--limit must be between 1 and 25')
    if hasattr(a,'max_pages') and not 1<=a.max_pages<=100: p.error('--max-pages must be between 1 and 100')
    if hasattr(a,'timeout') and not 3<=a.timeout<=60: p.error('--timeout must be between 3 and 60 seconds')
    a.func(a)
if __name__=='__main__': main()
