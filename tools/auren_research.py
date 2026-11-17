#!/usr/bin/env python3
"""Auditable adaptive research-session ledger for AUREN-9."""
import argparse, hashlib, json, sqlite3, uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
ROOT=Path(__file__).resolve().parents[1]
SCHEMA=ROOT/'database'/'schema.sql'

def connect(path):
    con=sqlite3.connect(path); con.row_factory=sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON'); return con

def ensure(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    with connect(path) as con: con.executescript(SCHEMA.read_text(encoding='utf-8'))

def ident(prefix, value):
    return prefix+'_'+hashlib.sha256(value.encode()).hexdigest()[:20]

def create(a):
    ensure(a.db); sid='rsh_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        con.execute('INSERT INTO research_sessions(session_id,research_question,scope,research_type) VALUES(?,?,?,?)',(sid,a.question,a.scope,a.type))
    print(json.dumps({'session_id':sid,'status':'ACTIVE'},ensure_ascii=False))

def add_query(a):
    ensure(a.db); qid='qry_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        if not con.execute('SELECT 1 FROM research_sessions WHERE session_id=?',(a.session,)).fetchone(): raise SystemExit('session not found')
        con.execute('INSERT INTO research_queries(query_id,session_id,query_text,query_role,provider) VALUES(?,?,?,?,?)',(qid,a.session,a.query,a.role,a.provider))
    print(json.dumps({'query_id':qid,'status':'PLANNED'},ensure_ascii=False))

def normalize_url(value):
    try:
        p=urlsplit(value.strip())
        host=(p.hostname or '').lower().removeprefix('www.')
        path=p.path.rstrip('/') or '/'
        query=sorted((k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in {'fbclid','gclid'})
        return urlunsplit((p.scheme.lower() or 'https',host,path,urlencode(query),'')) if host else value.strip().lower()
    except Exception: return value.strip().lower()

def record(a):
    ensure(a.db)
    doi=a.doi.strip().lower().replace('https://doi.org/','').replace('http://doi.org/','')
    canonical='doi:'+doi if doi else normalize_url(a.url) if a.url else ''
    if not canonical: raise SystemExit('provide --doi or --url')
    fp=hashlib.sha256(canonical.encode()).hexdigest()
    rid='res_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        if not con.execute('SELECT 1 FROM research_sessions WHERE session_id=?',(a.session,)).fetchone(): raise SystemExit('session not found')
        if a.query_id and not con.execute('SELECT 1 FROM research_queries WHERE query_id=? AND session_id=?',(a.query_id,a.session)).fetchone(): raise SystemExit('query does not belong to session')
        old=con.execute('SELECT result_id FROM research_results WHERE session_id=? AND record_fingerprint=?',(a.session,fp)).fetchone()
        if old:
            print(json.dumps({'status':'DUPLICATE','existing_result_id':old['result_id'],'fingerprint':fp},ensure_ascii=False)); return
        con.execute('INSERT INTO research_results(result_id,session_id,query_id,provider,provider_record_id,canonical_url,doi,title,published_at,record_fingerprint,study_key,relevance_status,evidence_role,notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
          (rid,a.session,a.query_id,a.provider,a.provider_id,a.url,doi,a.title,a.year,fp,a.study_key,a.relevance,a.evidence_role,a.notes))
        if a.query_id:
            con.execute('UPDATE research_queries SET result_count=result_count+1,new_result_count=new_result_count+1 WHERE query_id=?',(a.query_id,))
    print(json.dumps({'status':'RECORDED','result_id':rid,'fingerprint':fp},ensure_ascii=False))

def finish_query(a):
    ensure(a.db)
    with connect(a.db) as con:
        cur=con.execute('UPDATE research_queries SET status=?,result_count=?,new_result_count=?,error=?,executed_at=strftime("%Y-%m-%dT%H:%M:%fZ","now") WHERE query_id=? AND status="PLANNED"',
          (a.status,a.results,a.new_results,a.error,a.query_id))
        if cur.rowcount!=1: raise SystemExit('query not found or not PLANNED')
    print(json.dumps({'query_id':a.query_id,'status':a.status},ensure_ascii=False))

def link(a):
    ensure(a.db); lid='lnk_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        ids=con.execute('SELECT COUNT(*) FROM research_results WHERE session_id=? AND result_id IN (?,?)',(a.session,a.source,a.target)).fetchone()[0]
        if ids!=2: raise SystemExit('both results must belong to this session')
        con.execute('INSERT OR IGNORE INTO research_citation_links(link_id,session_id,from_result_id,to_result_id,relation,notes) VALUES(?,?,?,?,?,?)',(lid,a.session,a.source,a.target,a.relation,a.notes))
    print(json.dumps({'link_id':lid,'relation':a.relation},ensure_ascii=False))

def report(a):
    ensure(a.db)
    with connect(a.db) as con:
        s=con.execute('SELECT * FROM research_sessions WHERE session_id=?',(a.session,)).fetchone()
        if not s: raise SystemExit('session not found')
        q=con.execute("SELECT COUNT(*) total,SUM(status='PLANNED') planned,SUM(status='EXECUTED') executed,SUM(status='FAILED') failed,SUM(status='PARTIAL') partial,SUM(query_role='COUNTER_EVIDENCE' AND status='EXECUTED') counter_executed,SUM(new_result_count) new_results,SUM(result_count) reported_results FROM research_queries WHERE session_id=?",(a.session,)).fetchone()
        r=con.execute("SELECT COUNT(*) total,SUM(relevance_status='RELEVANT') relevant,SUM(relevance_status='IRRELEVANT') irrelevant,SUM(evidence_role='SUPPORTS') supports,SUM(evidence_role='CONTRADICTS') contradicts,SUM(evidence_role='QUALIFIES') qualifies,COUNT(DISTINCT NULLIF(study_key,'')) study_keys FROM research_results WHERE session_id=?",(a.session,)).fetchone()
        links=con.execute('SELECT relation,COUNT(*) n FROM research_citation_links WHERE session_id=? GROUP BY relation',(a.session,)).fetchall()
    qd=dict(q); rd=dict(r)
    planned=qd['planned'] or 0; executed=qd['executed'] or 0; new=qd['new_results'] or 0; reported=qd['reported_results'] or 0
    recommendation='CONTINUE_SEARCH'
    reasons=[]
    if planned: reasons.append('Planned queries remain unexecuted.')
    if not qd['counter_executed']: reasons.append('No executed counter-evidence query is recorded.')
    if rd['total'] and not rd['relevant']: reasons.append('No result has yet been marked RELEVANT.')
    if executed and new==0: reasons.append('Executed queries produced no new records; inspect query novelty and coverage before stopping.')
    if not reasons: recommendation='REVIEW_FOR_STOPPING'
    print(json.dumps({'session':dict(s),'queries':qd,'results':rd,'citation_links':[dict(x) for x in links],
      'metrics':{'executed_queries':executed,'new_records':new,'reported_records':reported,'new_record_ratio':(new/reported if reported else None)},
      'recommendation':recommendation,'reasons':reasons,
      'warning':'This is a workflow diagnostic, not proof of literature saturation, evidence sufficiency, or study independence.'},ensure_ascii=False,indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(required=True)
    x=sub.add_parser('create'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--question',required=True); x.add_argument('--scope',default=''); x.add_argument('--type',default='GENERAL'); x.set_defaults(func=create)
    x=sub.add_parser('add-query'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--session',required=True); x.add_argument('--query',required=True); x.add_argument('--provider',required=True); x.add_argument('--role',choices=['DISCOVERY','SYNONYM','BACKWARD_CITATION','FORWARD_CITATION','COUNTER_EVIDENCE','ALTERNATIVE_HYPOTHESIS','VALIDATION'],default='DISCOVERY'); x.set_defaults(func=add_query)
    x=sub.add_parser('finish-query'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--query-id',required=True); x.add_argument('--status',choices=['EXECUTED','PARTIAL','FAILED','SKIPPED'],required=True); x.add_argument('--results',type=int,default=0); x.add_argument('--new-results',type=int,default=0); x.add_argument('--error',default=''); x.set_defaults(func=finish_query)
    x=sub.add_parser('record-result'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--session',required=True); x.add_argument('--query-id'); x.add_argument('--provider',required=True); x.add_argument('--provider-id',default=''); x.add_argument('--url',default=''); x.add_argument('--doi',default=''); x.add_argument('--title',required=True); x.add_argument('--year',default=''); x.add_argument('--study-key',default=''); x.add_argument('--relevance',choices=['UNREVIEWED','RELEVANT','IRRELEVANT','UNCERTAIN'],default='UNREVIEWED'); x.add_argument('--evidence-role',choices=['UNASSESSED','SUPPORTS','CONTRADICTS','QUALIFIES','BACKGROUND'],default='UNASSESSED'); x.add_argument('--notes',default=''); x.set_defaults(func=record)
    x=sub.add_parser('link'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--session',required=True); x.add_argument('--source',required=True); x.add_argument('--target',required=True); x.add_argument('--relation',choices=['CITES','CITED_BY','CO_CITED','BIBLIOGRAPHIC_COUPLING','SAME_STUDY_REPORT'],required=True); x.add_argument('--notes',default=''); x.set_defaults(func=link)
    x=sub.add_parser('report'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--session',required=True); x.set_defaults(func=report)
    a=p.parse_args()
    if hasattr(a,'results') and (a.results<0 or a.new_results<0): p.error('result counts must be non-negative')
    a.func(a)
if __name__=='__main__': main()
