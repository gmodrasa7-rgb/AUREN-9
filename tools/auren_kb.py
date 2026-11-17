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
def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(required=True)
    q=s.add_parser('init'); q.add_argument('--db',default='data/auren.sqlite'); q.set_defaults(func=init_db)
    q=s.add_parser('add-source'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--url',required=True); q.add_argument('--title',required=True); q.add_argument('--doi'); q.add_argument('--type',default='web'); q.add_argument('--license'); q.add_argument('--summary',default=''); q.set_defaults(func=add_source)
    q=s.add_parser('add-claim'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--text',required=True); q.add_argument('--scope',default=''); q.add_argument('--status',choices=['OBSERVED','CONFIRMED','INFERRED','HYPOTHESIS','UNVERIFIED','REFUTED','SUPERSEDED'],default='UNVERIFIED'); q.add_argument('--confidence',type=float); q.set_defaults(func=add_claim)
    q=s.add_parser('add-evidence'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--claim',required=True); q.add_argument('--source',required=True); q.add_argument('--direction',choices=['SUPPORTS','CONTRADICTS','QUALIFIES'],required=True); q.add_argument('--locator',default=''); q.add_argument('--summary',required=True); q.add_argument('--method',default=''); q.add_argument('--limitations',default=''); q.set_defaults(func=add_evidence)
    q=s.add_parser('search'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--query',required=True); q.add_argument('--limit',type=int,default=10); q.set_defaults(func=search)
    q=s.add_parser('check'); q.add_argument('--db',default='data/auren.sqlite'); q.set_defaults(func=check)
    a=p.parse_args(); a.func(a)
if __name__=='__main__': main()
