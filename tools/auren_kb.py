#!/usr/bin/env python3
"""Dependency-free SQLite CLI for the AUREN-9 knowledge base."""
import argparse, hashlib, json, sqlite3, uuid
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
def connect(path):
    con=sqlite3.connect(path); con.row_factory=sqlite3.Row; con.execute('PRAGMA foreign_keys=ON')
    return con

def authorize_kb_write(con, action, resource, parameters):
    now=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    return authorize_action(con,actor_id=local_principal_id(),action=action,resource=resource,parameters=parameters,now=now)
def init_db(a):
    Path(a.db).parent.mkdir(parents=True,exist_ok=True)
    with connect(a.db) as con:
        con.executescript(SCHEMA.read_text(encoding='utf-8'))
        con.executescript(SYNC_SCHEMA.read_text(encoding='utf-8'))
        integrity=con.execute('PRAGMA integrity_check').fetchone()[0]
        fk=con.execute('PRAGMA foreign_key_check').fetchall()
    print(json.dumps({'database':a.db,'integrity_check':integrity,'foreign_key_violations':len(fk)},ensure_ascii=False))
    if integrity!='ok' or fk: raise SystemExit(1)
def add_source(a):
    url=a.url.strip(); sid='src_'+hashlib.sha256(url.encode()).hexdigest()[:20]
    with connect(a.db) as con:
        authorize_kb_write(con,'kb.source.write',url,{'url':url,'title':a.title,'doi':a.doi})
        cur=con.execute('INSERT OR IGNORE INTO sources(source_id,canonical_url,doi,title,source_type,license,abstract_or_summary) VALUES(?,?,?,?,?,?,?)',(sid,url,a.doi,a.title,a.type,a.license,a.summary))
        row=con.execute('SELECT * FROM sources WHERE canonical_url=?',(url,)).fetchone()
        if cur.rowcount == 1:
            enqueue_domain_event(con,event_type='SOURCE_UPSERT',aggregate_type='source',aggregate_id=row['source_id'],payload=dict(row))
    print(json.dumps({'source_id':row['source_id'],'title':row['title'],'canonical_url':row['canonical_url']},ensure_ascii=False))
def add_claim(a):
    cid='clm_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        authorize_kb_write(con,'kb.claim.write',a.db,{'text':a.text,'scope':a.scope,'status':a.status,'confidence':a.confidence})
        con.execute('INSERT INTO claims(claim_id,claim_text,scope,epistemic_status,confidence) VALUES(?,?,?,?,?)',(cid,a.text,a.scope,a.status,a.confidence))
        row=con.execute('SELECT * FROM claims WHERE claim_id=?',(cid,)).fetchone()
        enqueue_domain_event(con,event_type='CLAIM_UPSERT',aggregate_type='claim',aggregate_id=cid,payload=dict(row))
    print(json.dumps({'claim_id':cid,'status':a.status},ensure_ascii=False))
def add_evidence(a):
    eid='evd_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        authorize_kb_write(con,'kb.evidence.write',a.claim,{'claim':a.claim,'source':a.source,'direction':a.direction,'locator':a.locator})
        con.execute('INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary,method,limitations) VALUES(?,?,?,?,?,?,?,?)',(eid,a.claim,a.source,a.direction,a.locator,a.summary,a.method,a.limitations))
        row=con.execute('SELECT * FROM evidence WHERE evidence_id=?',(eid,)).fetchone()
        enqueue_domain_event(con,event_type='EVIDENCE_UPSERT',aggregate_type='evidence',aggregate_id=eid,payload=dict(row))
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

def adjudicate(a):
    aid='adj_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        authorize_kb_write(con,'kb.adjudication.propose',a.claim,{'claim':a.claim})
        claim=con.execute('SELECT claim_id,claim_text,epistemic_status FROM claims WHERE claim_id=?',(a.claim,)).fetchone()
        if not claim: raise SystemExit('claim not found')
        rows=con.execute('SELECT e.direction,e.locator,e.excerpt_or_summary,e.limitations,s.title,s.status AS source_status,s.source_type FROM evidence e JOIN sources s ON s.source_id=e.source_id WHERE e.claim_id=? ORDER BY e.created_at',(a.claim,)).fetchall()
        active=[r for r in rows if r['source_status']=='ACTIVE']
        support=sum(r['direction']=='SUPPORTS' for r in active)
        contradict=sum(r['direction']=='CONTRADICTS' for r in active)
        qualifies=sum(r['direction']=='QUALIFIES' for r in active)
        if not active: verdict='INSUFFICIENT'
        elif support and contradict: verdict='MIXED'
        elif contradict and not support: verdict='CONTRADICTS'
        elif support and not contradict: verdict='SUPPORTS'
        else: verdict='INSUFFICIENT'
        limitations=[]
        if any(r['source_status']!='ACTIVE' for r in rows): limitations.append('Some linked sources are not ACTIVE and were excluded from the directional tally.')
        if qualifies: limitations.append('QUALIFIES evidence exists; inspect scope and boundary conditions.')
        if len(active)<2: limitations.append('Fewer than two active evidence records; independent corroboration is not established.')
        if any(not r['locator'] for r in active): limitations.append('At least one active evidence record has no precise locator.')
        rationale=f"Rule-based proposal only: {support} SUPPORTS, {contradict} CONTRADICTS, {qualifies} QUALIFIES across {len(active)} active evidence records. This is not a truth probability or an assessment of study quality."
        con.execute('INSERT INTO adjudications(adjudication_id,claim_id,verdict,review_state,support_count,contradict_count,qualifies_count,evidence_count,rationale,limitations) VALUES(?,?,?,?,?,?,?,?,?,?)',
         (aid,a.claim,verdict,'PROPOSED',support,contradict,qualifies,len(active),rationale,' '.join(limitations)))
        con.execute('INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason) VALUES(?,?,?,?,?,?)',
         ('evt_'+uuid.uuid4().hex[:20],'adjudication',aid,'PROPOSED',json.dumps({'claim_id':a.claim,'verdict':verdict,'support':support,'contradict':contradict,'qualifies':qualifies},ensure_ascii=False),'Rule-based evidence tally; human review required'))
        adjudication=con.execute('SELECT * FROM adjudications WHERE adjudication_id=?',(aid,)).fetchone()
        enqueue_domain_event(con,event_type='ADJUDICATION_UPSERT',aggregate_type='adjudication',aggregate_id=aid,payload=dict(adjudication))
    print(json.dumps({'adjudication_id':aid,'claim_id':a.claim,'claim_text':claim['claim_text'],'original_status':claim['epistemic_status'],'verdict':verdict,'support':support,'contradict':contradict,'qualifies':qualifies,'active_evidence':len(active),'rationale':rationale,'limitations':limitations,'review_state':'PROPOSED'},ensure_ascii=False,indent=2))
def adjudication_list(a):
    with connect(a.db) as con:
        rows=con.execute('SELECT a.*,c.claim_text FROM adjudications a JOIN claims c ON c.claim_id=a.claim_id WHERE (?="ALL" OR a.review_state=?) ORDER BY a.created_at DESC LIMIT ?',(a.state,a.state,a.limit)).fetchall()
    print(json.dumps([dict(r) for r in rows],ensure_ascii=False,indent=2))
def review_adjudication(a):
    with connect(a.db) as con:
        authorize_kb_write(con,'kb.adjudication.review',a.id,{'id':a.id,'decision':a.decision,'reason':a.reason})
        cur=con.execute('UPDATE adjudications SET review_state=?,reviewed_at=strftime("%Y-%m-%dT%H:%M:%fZ","now") WHERE adjudication_id=? AND review_state="PROPOSED"',(a.decision,a.id))
        if cur.rowcount!=1: raise SystemExit('adjudication not found or not PROPOSED')
        con.execute('INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason) VALUES(?,?,?,?,?,?)',
         ('evt_'+uuid.uuid4().hex[:20],'adjudication',a.id,a.decision,json.dumps({'review_state':a.decision}),a.reason))
        row=con.execute('SELECT * FROM adjudications WHERE adjudication_id=?',(a.id,)).fetchone()
        enqueue_domain_event(con,event_type='ADJUDICATION_UPSERT',aggregate_type='adjudication',aggregate_id=a.id,payload=dict(row))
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
