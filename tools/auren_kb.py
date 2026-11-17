#!/usr/bin/env python3
"""Dependency-free SQLite CLI for the AUREN-9 knowledge base."""
import argparse, hashlib, json, re, sqlite3, uuid
from urllib.parse import urlparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCHEMA=ROOT/'database'/'schema.sql'
def connect(path):
    con=sqlite3.connect(path); con.row_factory=sqlite3.Row; con.execute('PRAGMA foreign_keys=ON'); return con
def init_db(a):
    Path(a.db).parent.mkdir(parents=True,exist_ok=True)
    with connect(a.db) as con:
        con.executescript(SCHEMA.read_text(encoding='utf-8'))
        integrity=con.execute('PRAGMA integrity_check').fetchone()[0]
        fk=con.execute('PRAGMA foreign_key_check').fetchall()
    print(json.dumps({'database':a.db,'integrity_check':integrity,'foreign_key_violations':len(fk)},ensure_ascii=False))
    if integrity!='ok' or fk: raise SystemExit(1)
def add_source(a):
    url=a.url.strip()
    doi=(a.doi or '').strip() or None
    with connect(a.db) as con:
        if doi:
            existing=con.execute(
                'SELECT source_id,title,canonical_url,doi FROM sources WHERE lower(doi)=lower(?) ORDER BY source_id LIMIT 1',
                (doi,)
            ).fetchone()
            if existing:
                result=dict(existing); result['duplicate']=True
                print(json.dumps(result,ensure_ascii=False))
                return
        sid='src_'+hashlib.sha256(url.encode()).hexdigest()[:20]
        cur=con.execute(
            'INSERT OR IGNORE INTO sources(source_id,canonical_url,doi,title,source_type,license,abstract_or_summary) VALUES(?,?,?,?,?,?,?)',
            (sid,url,doi,a.title,a.type,a.license,a.summary)
        )
        row=con.execute(
            'SELECT source_id,title,canonical_url,doi FROM sources WHERE canonical_url=?',
            (url,)
        ).fetchone()
        if row is None and doi:
            row=con.execute(
                'SELECT source_id,title,canonical_url,doi FROM sources WHERE lower(doi)=lower(?) ORDER BY source_id LIMIT 1',
                (doi,)
            ).fetchone()
        if row is None:
            raise SystemExit('source insert was ignored but no existing canonical URL or DOI record could be resolved')
        result=dict(row); result['duplicate']=(cur.rowcount == 0)
    print(json.dumps(result,ensure_ascii=False))
def add_claim(a):
    cid='clm_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con: con.execute('INSERT INTO claims(claim_id,claim_text,scope,epistemic_status,confidence) VALUES(?,?,?,?,?)',(cid,a.text,a.scope,a.status,a.confidence))
    print(json.dumps({'claim_id':cid,'status':a.status},ensure_ascii=False))
def add_evidence(a):
    eid='evd_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        con.execute('INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary,method,limitations) VALUES(?,?,?,?,?,?,?,?)',(eid,a.claim,a.source,a.direction,a.locator,a.summary,a.method,a.limitations))
    print(json.dumps({'evidence_id':eid},ensure_ascii=False))
def search(a):
    with connect(a.db) as con:
        rows=con.execute("SELECT entity_type,entity_id,title,snippet(research_fts,3,'[',']','…',16) AS snippet FROM research_fts WHERE research_fts MATCH ? ORDER BY rank LIMIT ?",(a.query,a.limit)).fetchall()
    print(json.dumps([dict(r) for r in rows],ensure_ascii=False,indent=2))
def check(a):
    with connect(a.db) as con:
        integrity=con.execute('PRAGMA integrity_check').fetchone()[0]; fk=[dict(r) for r in con.execute('PRAGMA foreign_key_check')]
        tables=['sources','claims','evidence','memory_items','decisions','tasks','evaluations','change_events']
        counts={t:con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in tables}
    print(json.dumps({'integrity_check':integrity,'foreign_key_violations':fk,'counts':counts},ensure_ascii=False,indent=2))
    if integrity!='ok' or fk: raise SystemExit(1)

def _author_tokens(value):
    return {re.sub(r'[^a-z0-9]', '', x.lower()) for x in (value or '').split(',') if len(re.sub(r'[^a-z0-9]', '', x.lower())) >= 5}
def _host(value):
    try: return (urlparse(value).hostname or '').lower().removeprefix('www.')
    except ValueError: return ''
def _independence_audit(rows):
    # Heuristic flags only: shared authors/publisher/host can indicate dependence,
    # but metadata overlap cannot establish that studies are identical.
    pairs=[]
    for i,left in enumerate(rows):
        for right in rows[i+1:]:
            la,ra=_author_tokens(left['authors']),_author_tokens(right['authors'])
            shared=sorted(la & ra)
            reasons=[]
            if shared: reasons.append('shared_author')
            if left['publisher'] and right['publisher'] and left['publisher'].strip().lower()==right['publisher'].strip().lower():
                reasons.append('shared_publisher')
            lh,rh=_host(left['canonical_url']),_host(right['canonical_url'])
            if lh and lh==rh: reasons.append('shared_host')
            if reasons:
                pairs.append({'source_a':left['source_id'],'source_b':right['source_id'],'signals':reasons,'shared_author_tokens':shared})
    return {'active_source_records':len(rows),'pairs_with_overlap_signals':pairs,
            'independence_established':False,
            'note':'Metadata overlap is a review signal, not proof of study dependence or independence. Manually link reports to study identifiers.'}
def adjudicate(a):
    aid='adj_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        claim=con.execute('SELECT claim_id,claim_text,epistemic_status FROM claims WHERE claim_id=?',(a.claim,)).fetchone()
        if not claim: raise SystemExit('claim not found')
        rows=con.execute('SELECT e.direction,e.locator,e.excerpt_or_summary,e.limitations,s.source_id,s.title,s.status AS source_status,s.source_type,s.authors,s.publisher,s.canonical_url FROM evidence e JOIN sources s ON s.source_id=e.source_id WHERE e.claim_id=? ORDER BY e.created_at',(a.claim,)).fetchall()
        # Only active sources contribute to the proposed directional tally. Non-active evidence remains visible as a limitation.
        active=[r for r in rows if r['source_status']=='ACTIVE']
        independence=_independence_audit(active)
        s=sum(r['direction']=='SUPPORTS' for r in active)
        c=sum(r['direction']=='CONTRADICTS' for r in active)
        q=sum(r['direction']=='QUALIFIES' for r in active)
        if not active: verdict='INSUFFICIENT'
        elif s and c: verdict='MIXED'
        elif c and not s: verdict='CONTRADICTS'
        elif s and not c: verdict='SUPPORTS'
        else: verdict='INSUFFICIENT'
        limitations=[]
        if any(r['source_status']!='ACTIVE' for r in rows): limitations.append('Some linked sources are not ACTIVE and were excluded from the directional tally.')
        if q: limitations.append('QUALIFIES evidence exists; inspect scope and boundary conditions.')
        if len(active)<2: limitations.append('Fewer than two active evidence records; independent corroboration is not established.')
        if independence['pairs_with_overlap_signals']: limitations.append('Metadata overlap signals suggest possible source dependence; inspect linked reports/studies manually.')
        if len(active)>=2 and not independence['pairs_with_overlap_signals']: limitations.append('No simple metadata overlap detected; this does NOT establish source independence.')
        if any(not r['locator'] for r in active): limitations.append('At least one active evidence record has no precise locator.')
        rationale=f"Rule-based proposal only: {s} SUPPORTS, {c} CONTRADICTS, {q} QUALIFIES across {len(active)} active evidence records. This is not a truth probability or an assessment of study quality."
        with connect(a.db) as con:
            con.execute('INSERT INTO adjudications(adjudication_id,claim_id,verdict,review_state,support_count,contradict_count,qualifies_count,evidence_count,rationale,limitations) VALUES(?,?,?,?,?,?,?,?,?,?)',
             (aid,a.claim,verdict,'PROPOSED',s,c,q,len(active),rationale,' '.join(limitations)))
            con.execute('INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason) VALUES(?,?,?,?,?,?)',
             ('evt_'+uuid.uuid4().hex[:20],'adjudication',aid,'PROPOSED',json.dumps({'claim_id':a.claim,'verdict':verdict,'support':s,'contradict':c,'qualifies':q},ensure_ascii=False),'Rule-based evidence tally; human review required'))
    print(json.dumps({'adjudication_id':aid,'claim_id':a.claim,'claim_text':claim['claim_text'],'original_status':claim['epistemic_status'],'verdict':verdict,'support':s,'contradict':c,'qualifies':q,'active_evidence':len(active),'rationale':rationale,'limitations':limitations,'review_state':'PROPOSED','independence_audit':independence},ensure_ascii=False,indent=2))
def adjudication_list(a):
    with connect(a.db) as con:
        rows=con.execute('SELECT a.*,c.claim_text FROM adjudications a JOIN claims c ON c.claim_id=a.claim_id WHERE (?="ALL" OR a.review_state=?) ORDER BY a.created_at DESC LIMIT ?',(a.state,a.state,a.limit)).fetchall()
    print(json.dumps([dict(r) for r in rows],ensure_ascii=False,indent=2))
def review_adjudication(a):
    with connect(a.db) as con:
        cur=con.execute('UPDATE adjudications SET review_state=?,reviewed_at=strftime("%Y-%m-%dT%H:%M:%fZ","now") WHERE adjudication_id=? AND review_state="PROPOSED"',(a.decision,a.id))
        if cur.rowcount!=1: raise SystemExit('adjudication not found or not PROPOSED')
        con.execute('INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason) VALUES(?,?,?,?,?,?)',
         ('evt_'+uuid.uuid4().hex[:20],'adjudication',a.id,a.decision,json.dumps({'review_state':a.decision}),a.reason))
    print(json.dumps({'adjudication_id':a.id,'review_state':a.decision},ensure_ascii=False))

def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(required=True)
    q=s.add_parser('init'); q.add_argument('--db',default='data/auren.sqlite'); q.set_defaults(func=init_db)
    q=s.add_parser('add-source'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--url',required=True); q.add_argument('--title',required=True); q.add_argument('--doi'); q.add_argument('--type',default='web'); q.add_argument('--license'); q.add_argument('--summary',default=''); q.set_defaults(func=add_source)
    q=s.add_parser('add-claim'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--text',required=True); q.add_argument('--scope',default=''); q.add_argument('--status',choices=['OBSERVED','CONFIRMED','INFERRED','HYPOTHESIS','UNVERIFIED','REFUTED','SUPERSEDED'],default='UNVERIFIED'); q.add_argument('--confidence',type=float); q.set_defaults(func=add_claim)
    q=s.add_parser('add-evidence'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--claim',required=True); q.add_argument('--source',required=True); q.add_argument('--direction',choices=['SUPPORTS','CONTRADICTS','QUALIFIES'],required=True); q.add_argument('--locator',default=''); q.add_argument('--summary',required=True); q.add_argument('--method',default=''); q.add_argument('--limitations',default=''); q.set_defaults(func=add_evidence)
    q=s.add_parser('search'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--query',required=True); q.add_argument('--limit',type=int,default=10); q.set_defaults(func=search)
    q=s.add_parser('check'); q.add_argument('--db',default='data/auren.sqlite'); q.set_defaults(func=check)
    q=s.add_parser('adjudicate'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--claim',required=True); q.set_defaults(func=adjudicate)
    q=s.add_parser('adjudications'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--state',choices=['ALL','PROPOSED','ACCEPTED','REJECTED','SUPERSEDED'],default='PROPOSED'); q.add_argument('--limit',type=int,default=20); q.set_defaults(func=adjudication_list)
    q=s.add_parser('review-adjudication'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--id',required=True); q.add_argument('--decision',choices=['ACCEPTED','REJECTED'],required=True); q.add_argument('--reason',required=True); q.set_defaults(func=review_adjudication)
    a=p.parse_args(); a.func(a)
if __name__=='__main__': main()
