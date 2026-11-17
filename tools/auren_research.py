#!/usr/bin/env python3
"""Auditable adaptive research-session ledger for AUREN-9."""
import argparse, hashlib, json, sqlite3, uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, unquote_plus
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

def normalize_query(value):
    # Conservative exact-duplicate normalization only; do not collapse semantic variants.
    return ' '.join(value.casefold().split())

def add_query(a):
    ensure(a.db); qid='qry_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        if not con.execute('SELECT 1 FROM research_sessions WHERE session_id=?',(a.session,)).fetchone(): raise SystemExit('session not found')
        key=normalize_query(a.query)
        for old in con.execute('SELECT query_id,query_text,query_role,provider FROM research_queries WHERE session_id=?',(a.session,)):
            if old['query_role']==a.role and old['provider']==a.provider and normalize_query(old['query_text'])==key:
                print(json.dumps({'status':'DUPLICATE','existing_query_id':old['query_id'],'reason':'Exact normalized query already exists for this role and provider.'},ensure_ascii=False)); return
        con.execute('INSERT INTO research_queries(query_id,session_id,query_text,query_role,provider) VALUES(?,?,?,?,?)',(qid,a.session,a.query,a.role,a.provider))
    print(json.dumps({'query_id':qid,'status':'PLANNED'},ensure_ascii=False))

def normalize_url(value):
    # Normalize only components known to be case-insensitive or tracking-only.
    # Preserve path case, query order, duplicate parameters, and port to avoid false deduplication.
    try:
        p=urlsplit(value.strip())
        host=(p.hostname or '').lower()
        if not host: return value.strip()
        port=f':{p.port}' if p.port else ''
        netloc=host+port
        kept=[]
        for part in p.query.split('&') if p.query else []:
            raw_key=part.split('=',1)[0]
            key=unquote_plus(raw_key).lower()
            if key.startswith('utm_') or key in {'fbclid','gclid'}: continue
            kept.append(part)
        return urlunsplit((p.scheme.lower(),netloc,p.path or '/', '&'.join(kept),''))
    except Exception: return value.strip()

def record(a):
    ensure(a.db)
    doi=a.doi.strip().lower().replace('https://doi.org/','').replace('http://doi.org/','')
    canonical='doi:'+doi if doi else normalize_url(a.url) if a.url else ''
    if not canonical: raise SystemExit('provide --doi or --url')
    fp=hashlib.sha256(canonical.encode()).hexdigest()
    rid='res_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        if not con.execute('SELECT 1 FROM research_sessions WHERE session_id=?',(a.session,)).fetchone(): raise SystemExit('session not found')
        if a.query_id:
            query=con.execute('SELECT * FROM research_queries WHERE query_id=? AND session_id=?',(a.query_id,a.session)).fetchone()
            if not query: raise SystemExit('query does not belong to session')
            if query['status']!='PLANNED': raise SystemExit('cannot attach results to a completed query; create a new query or use a separate late-arrival workflow')
            if query['provider']=='all' and a.provider not in ('openalex','crossref','manual'):
                raise SystemExit('unsupported result provider for an all-provider query')
            if query['provider']!='all' and a.provider!=query['provider']:
                raise SystemExit('result provider does not match the query provider')
        old=con.execute('SELECT result_id FROM research_results WHERE session_id=? AND record_fingerprint=?',(a.session,fp)).fetchone()
        if old:
            print(json.dumps({'status':'DUPLICATE','existing_result_id':old['result_id'],'fingerprint':fp},ensure_ascii=False)); return
        con.execute('INSERT INTO research_results(result_id,session_id,query_id,provider,provider_record_id,canonical_url,doi,title,published_at,record_fingerprint,study_key,relevance_status,evidence_role,notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
          (rid,a.session,a.query_id,a.provider,a.provider_id,a.url,doi,a.title,a.year,fp,a.study_key,a.relevance,a.evidence_role,a.notes))
    print(json.dumps({'status':'RECORDED','result_id':rid,'fingerprint':fp},ensure_ascii=False))

def finish_query(a):
    ensure(a.db)
    with connect(a.db) as con:
        cur=con.execute('UPDATE research_queries SET status=?,result_count=?,new_result_count=?,error=?,executed_at=strftime("%Y-%m-%dT%H:%M:%fZ","now") WHERE query_id=? AND status="PLANNED"',
          (a.status,a.results,a.new_results,a.error,a.query_id))
        if cur.rowcount!=1: raise SystemExit('query not found or not PLANNED')
    print(json.dumps({'query_id':a.query_id,'status':a.status},ensure_ascii=False))


def resolve_query(a):
    ensure(a.db)
    with connect(a.db) as con:
        query=con.execute('SELECT * FROM research_queries WHERE query_id=?',(a.query_id,)).fetchone()
        if not query: raise SystemExit('query not found')
        if query['status'] not in ('FAILED','PARTIAL','SKIPPED'):
            raise SystemExit('only FAILED, PARTIAL, or SKIPPED queries can be resolved')
        if not a.reason.strip(): raise SystemExit('a non-empty reason is required')
        if con.execute('SELECT 1 FROM research_query_resolutions WHERE query_id=?',(a.query_id,)).fetchone():
            raise SystemExit('query already has a resolution record; preserve it and create a new query attempt')
        replacement=None
        if a.replacement_query_id:
            replacement=con.execute('SELECT * FROM research_queries WHERE query_id=?',(a.replacement_query_id,)).fetchone()
            if not replacement or replacement['session_id']!=query['session_id']:
                raise SystemExit('replacement query must belong to the same session')
        if a.resolution=='RETRIED':
            if not replacement or replacement['status']!='EXECUTED':
                raise SystemExit('RETRIED requires a replacement query in the same session with EXECUTED status')
            if replacement['query_role']!=query['query_role'] or replacement['provider']!=query['provider']:
                raise SystemExit('RETRIED requires the same query role and provider; use SUPERSEDED for a changed search strategy')
        elif a.resolution=='NOT_APPLICABLE':
            if query['status']!='SKIPPED':
                raise SystemExit('NOT_APPLICABLE can resolve only a SKIPPED query')
            if not a.reason.strip(): raise SystemExit('a non-empty reason is required')
        elif a.resolution=='SUPERSEDED':
            if not a.reason.strip(): raise SystemExit('a non-empty reason is required')
        rid='qres_'+uuid.uuid4().hex[:20]
        con.execute('INSERT INTO research_query_resolutions(resolution_id,query_id,resolution_type,replacement_query_id,reason) VALUES(?,?,?,?,?)',
          (rid,a.query_id,a.resolution,a.replacement_query_id,a.reason.strip()))
    print(json.dumps({'resolution_id':rid,'query_id':a.query_id,'resolution':a.resolution,'status':'RECORDED'},ensure_ascii=False))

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
        q=con.execute("""SELECT COUNT(*) total,
          SUM(status='PLANNED') planned,
          SUM(status='EXECUTED') executed,
          SUM(status IN ('FAILED','PARTIAL') AND NOT EXISTS (SELECT 1 FROM research_query_resolutions x WHERE x.query_id=research_queries.query_id)) failed_or_partial,
          SUM(status='SKIPPED' AND NOT EXISTS (SELECT 1 FROM research_query_resolutions x WHERE x.query_id=research_queries.query_id)) skipped,
          SUM(EXISTS (SELECT 1 FROM research_query_resolutions x WHERE x.query_id=research_queries.query_id)) resolved,
          SUM(new_result_count) new_results,
          SUM(result_count) reported_results
          FROM research_queries WHERE session_id=?""",(a.session,)).fetchone()
        r=con.execute("""SELECT COUNT(*) total,
          SUM(relevance_status='RELEVANT') relevant,
          SUM(relevance_status='IRRELEVANT') irrelevant,
          SUM(relevance_status='UNREVIEWED') unreviewed,
          SUM(relevance_status='UNCERTAIN') uncertain,
          SUM(evidence_role='SUPPORTS') supports,
          SUM(evidence_role='CONTRADICTS') contradicts,
          SUM(evidence_role='QUALIFIES') qualifies,
          SUM(evidence_role='UNASSESSED') unassessed,
          COUNT(DISTINCT NULLIF(study_key,'')) study_keys
          FROM research_results WHERE session_id=?""",(a.session,)).fetchone()
        role_rows=con.execute('SELECT query_role,status,COUNT(*) n FROM research_queries WHERE session_id=? GROUP BY query_role,status',(a.session,)).fetchall()
        recent=con.execute("""SELECT query_id,query_role,status,new_result_count,executed_at
          FROM research_queries WHERE session_id=? AND status='EXECUTED' AND executed_at IS NOT NULL
          ORDER BY executed_at DESC,rowid DESC LIMIT 2""",(a.session,)).fetchall()
        links=con.execute('SELECT relation,COUNT(*) n FROM research_citation_links WHERE session_id=? GROUP BY relation',(a.session,)).fetchall()
    qd={k:(v or 0) for k,v in dict(q).items()}
    rd={k:(v or 0) for k,v in dict(r).items()}
    role_counts={}
    for row in role_rows:
        role_counts.setdefault(row['query_role'],{})[row['status']]=row['n']
    executed_roles={role for role,states in role_counts.items() if states.get('EXECUTED',0)>0}
    missing_roles=[]
    for role in ('DISCOVERY','COUNTER_EVIDENCE','VALIDATION'):
        if role not in executed_roles: missing_roles.append(role)
    if not (('BACKWARD_CITATION' in executed_roles) or ('FORWARD_CITATION' in executed_roles)):
        missing_roles.append('BACKWARD_CITATION or FORWARD_CITATION')
    recent_rows=[dict(x) for x in recent]
    recent_zero_yield=(len(recent_rows)==2 and all(x['status']=='EXECUTED' and x['new_result_count']==0 for x in recent_rows))
    reasons=[]
    if qd['total']==0: reasons.append('No research queries have been recorded.')
    if qd['planned']: reasons.append('Planned queries remain unexecuted.')
    if qd['failed_or_partial']: reasons.append('Failed or partial provider/query attempts remain unresolved.')
    if qd['skipped']: reasons.append('Skipped queries require an explicit applicability or recovery decision.')
    if missing_roles: reasons.append('Required search coverage is missing: '+', '.join(missing_roles)+'.')
    if rd['total']==0 or rd['relevant']==0: reasons.append('No reviewed relevant source is recorded.')
    if rd['unreviewed'] or rd['uncertain']: reasons.append('Unreviewed or uncertain results remain.')
    if len(recent_rows)<2: reasons.append('At least two completed query records are needed to inspect recent marginal yield.')
    elif not recent_zero_yield: reasons.append('The two latest query records are not both successful zero-new-record searches.')
    recommendation='REVIEW_FOR_STOPPING' if not reasons else 'CONTINUE_SEARCH'
    reported=qd['reported_results']; new=qd['new_results']
    print(json.dumps({'session':dict(s),'queries':qd,'query_role_status_counts':role_counts,
      'results':rd,'citation_links':[dict(x) for x in links],
      'metrics':{'executed_queries':qd['executed'],'resolved_query_attempts':qd['resolved'],'new_records_reported_by_ingestion':'not independently recomputed',
        'new_records':new,'reported_records':reported,
        'new_record_share_of_reported_hits':(new/reported if reported else None),
        'latest_two_queries_zero_yield':recent_zero_yield},
      'recent_queries':recent_rows,'recommendation':recommendation,'reasons':reasons,
      'warning':'REVIEW_FOR_STOPPING is only a human-review prompt. Query counts are ingestion/caller-reported; this ledger cannot prove search coverage, literature saturation, source truth, study independence, or evidence sufficiency.'},ensure_ascii=False,indent=2))
def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(required=True)
    x=sub.add_parser('create'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--question',required=True); x.add_argument('--scope',default=''); x.add_argument('--type',default='GENERAL'); x.set_defaults(func=create)
    x=sub.add_parser('add-query'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--session',required=True); x.add_argument('--query',required=True); x.add_argument('--provider',required=True); x.add_argument('--role',choices=['DISCOVERY','SYNONYM','BACKWARD_CITATION','FORWARD_CITATION','COUNTER_EVIDENCE','ALTERNATIVE_HYPOTHESIS','VALIDATION'],default='DISCOVERY'); x.set_defaults(func=add_query)
    x=sub.add_parser('finish-query'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--query-id',required=True); x.add_argument('--status',choices=['EXECUTED','PARTIAL','FAILED','SKIPPED'],required=True); x.add_argument('--results',type=int,default=0); x.add_argument('--new-results',type=int,default=0); x.add_argument('--error',default=''); x.set_defaults(func=finish_query)
    x=sub.add_parser('resolve-query'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--query-id',required=True); x.add_argument('--resolution',choices=['RETRIED','SUPERSEDED','NOT_APPLICABLE'],required=True); x.add_argument('--replacement-query-id'); x.add_argument('--reason',required=True); x.set_defaults(func=resolve_query)
    x=sub.add_parser('record-result'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--session',required=True); x.add_argument('--query-id'); x.add_argument('--provider',required=True); x.add_argument('--provider-id',default=''); x.add_argument('--url',default=''); x.add_argument('--doi',default=''); x.add_argument('--title',required=True); x.add_argument('--year',default=''); x.add_argument('--study-key',default=''); x.add_argument('--relevance',choices=['UNREVIEWED','RELEVANT','IRRELEVANT','UNCERTAIN'],default='UNREVIEWED'); x.add_argument('--evidence-role',choices=['UNASSESSED','SUPPORTS','CONTRADICTS','QUALIFIES','BACKGROUND'],default='UNASSESSED'); x.add_argument('--notes',default=''); x.set_defaults(func=record)
    x=sub.add_parser('link'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--session',required=True); x.add_argument('--source',required=True); x.add_argument('--target',required=True); x.add_argument('--relation',choices=['CITES','CITED_BY','CO_CITED','BIBLIOGRAPHIC_COUPLING','SAME_STUDY_REPORT'],required=True); x.add_argument('--notes',default=''); x.set_defaults(func=link)
    x=sub.add_parser('report'); x.add_argument('--db',default='data/auren.sqlite'); x.add_argument('--session',required=True); x.set_defaults(func=report)
    a=p.parse_args()
    if hasattr(a,'results') and (a.results<0 or a.new_results<0): p.error('result counts must be non-negative')
    if hasattr(a,'results') and a.new_results>a.results: p.error('--new-results cannot exceed --results')
    a.func(a)
if __name__=='__main__': main()
