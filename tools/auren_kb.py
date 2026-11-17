#!/usr/bin/env python3
"""Dependency-free SQLite CLI for the AUREN-9 knowledge base."""
import argparse, hashlib, json, sqlite3, uuid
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
    url=a.url.strip(); sid='src_'+hashlib.sha256(url.encode()).hexdigest()[:20]
    with connect(a.db) as con:
        con.execute('INSERT OR IGNORE INTO sources(source_id,canonical_url,doi,title,source_type,license,abstract_or_summary) VALUES(?,?,?,?,?,?,?)',(sid,url,a.doi,a.title,a.type,a.license,a.summary))
        row=con.execute('SELECT source_id,title,canonical_url FROM sources WHERE canonical_url=?',(url,)).fetchone()
    print(json.dumps(dict(row),ensure_ascii=False))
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

def adjudicate(a):
    aid='adj_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        # Capture claim, evidence and source states under one write-reserved transaction.
        con.execute('BEGIN IMMEDIATE')
        claim=con.execute('SELECT claim_id,claim_text,scope,epistemic_status,confidence,valid_from,valid_until FROM claims WHERE claim_id=?',(a.claim,)).fetchone()
        if not claim: raise SystemExit('claim not found')
        rows=con.execute('SELECT e.evidence_id,e.direction,e.locator,e.excerpt_or_summary,e.limitations,s.title,s.status AS source_status,s.source_type FROM evidence e JOIN sources s ON s.source_id=e.source_id WHERE e.claim_id=? ORDER BY e.created_at,e.evidence_id',(a.claim,)).fetchall()
        active=[r for r in rows if r['source_status']=='ACTIVE']
        s=sum(r['direction']=='SUPPORTS' for r in active)
        c=sum(r['direction']=='CONTRADICTS' for r in active)
        q=sum(r['direction']=='QUALIFIES' for r in active)
        if not active: verdict='INSUFFICIENT'
        elif s and c: verdict='MIXED'
        elif c and not s: verdict='CONTRADICTS'
        elif s and not c: verdict='SUPPORTS'
        else: verdict='INSUFFICIENT'
        limitations=[]
        if any(r['source_status']!='ACTIVE' for r in rows): limitations.append('Some linked sources were non-ACTIVE at adjudication time and were excluded from the directional tally.')
        if q: limitations.append('QUALIFIES evidence exists; inspect scope and boundary conditions.')
        if len(active)<2: limitations.append('Fewer than two active evidence records; independent corroboration is not established.')
        if any(not r['locator'] for r in active): limitations.append('At least one active evidence record has no precise locator.')
        rationale=f"Rule-based proposal only: {s} SUPPORTS, {c} CONTRADICTS, {q} QUALIFIES across {len(active)} active evidence records. This is not a truth probability or an assessment of study quality."
        claim_snapshot={k:claim[k] for k in ('claim_text','scope','epistemic_status','confidence','valid_from','valid_until')}
        claim_fingerprint=hashlib.sha256(json.dumps(claim_snapshot,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()
        con.execute('INSERT INTO adjudications(adjudication_id,claim_id,verdict,review_state,support_count,contradict_count,qualifies_count,evidence_count,rationale,limitations) VALUES(?,?,?,?,?,?,?,?,?,?)',(aid,a.claim,verdict,'PROPOSED',s,c,q,len(active),rationale,' '.join(limitations)))
        con.execute('INSERT INTO adjudication_claim_snapshots(adjudication_id,claim_id,claim_text_at_adjudication,scope_at_adjudication,epistemic_status_at_adjudication,confidence_at_adjudication,valid_from_at_adjudication,valid_until_at_adjudication,claim_fingerprint) VALUES(?,?,?,?,?,?,?,?,?)',(aid,a.claim,claim['claim_text'],claim['scope'],claim['epistemic_status'],claim['confidence'],claim['valid_from'],claim['valid_until'],claim_fingerprint))
        con.executemany('INSERT INTO adjudication_evidence_links(adjudication_id,evidence_id,direction_at_adjudication,source_status_at_adjudication,included_in_tally) VALUES(?,?,?,?,?)',[(aid,r['evidence_id'],r['direction'],r['source_status'],1 if r['source_status']=='ACTIVE' else 0) for r in rows])
        con.execute('INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason) VALUES(?,?,?,?,?,?)',('evt_'+uuid.uuid4().hex[:20],'adjudication',aid,'PROPOSED',json.dumps({'claim_id':a.claim,'verdict':verdict,'support':s,'contradict':c,'qualifies':q,'evidence_ids':[r['evidence_id'] for r in rows],'claim_fingerprint':claim_fingerprint},ensure_ascii=False),'Rule-based evidence tally; human review required'))
    print(json.dumps({'adjudication_id':aid,'claim_id':a.claim,'claim_text':claim['claim_text'],'claim_scope':claim['scope'],'original_status':claim['epistemic_status'],'claim_fingerprint':claim_fingerprint,'verdict':verdict,'support':s,'contradict':c,'qualifies':q,'active_evidence':len(active),'evidence_refs':[{'evidence_id':r['evidence_id'],'direction':r['direction'],'source_status_at_adjudication':r['source_status'],'included_in_tally':r['source_status']=='ACTIVE'} for r in rows],'rationale':rationale,'limitations':limitations,'review_state':'PROPOSED'},ensure_ascii=False,indent=2))
def adjudication_list(a):
    with connect(a.db) as con:
        rows=con.execute('''SELECT a.*,c.claim_text AS current_claim_text,cs.claim_text_at_adjudication,cs.scope_at_adjudication,cs.epistemic_status_at_adjudication,cs.claim_fingerprint,CASE WHEN cs.adjudication_id IS NULL THEN 0 ELSE 1 END AS claim_snapshot_available,CASE WHEN cs.adjudication_id IS NULL THEN 'CURRENT_UNVERIFIED_HISTORICAL' ELSE 'SNAPSHOT' END AS claim_text_source,coalesce(cs.claim_text_at_adjudication,c.claim_text) AS claim_text FROM adjudications a JOIN claims c ON c.claim_id=a.claim_id LEFT JOIN adjudication_claim_snapshots cs ON cs.adjudication_id=a.adjudication_id WHERE (?="ALL" OR a.review_state=?) ORDER BY a.created_at DESC LIMIT ?''',(a.state,a.state,a.limit)).fetchall()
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
