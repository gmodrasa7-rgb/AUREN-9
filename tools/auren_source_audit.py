#!/usr/bin/env python3
"""Append-only source provenance and correction/retraction observation ledger."""
import argparse, hashlib, json, sqlite3, uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCHEMA=ROOT/'database'/'schema.sql'
def connect(path):
    con=sqlite3.connect(path); con.row_factory=sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON'); return con
def ensure(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    with connect(path) as con: con.executescript(SCHEMA.read_text(encoding='utf-8'))
def snapshot(a):
    ensure(a.db); raw=a.content.encode('utf-8'); digest=hashlib.sha256(raw).hexdigest()
    sid='snp_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        if not con.execute('SELECT 1 FROM sources WHERE source_id=?',(a.source,)).fetchone(): raise SystemExit('source not found')
        con.execute('INSERT OR IGNORE INTO source_snapshots(snapshot_id,source_id,snapshot_kind,content_hash,content_length,media_type,etag,last_modified,notes) VALUES(?,?,?,?,?,?,?,?,?)',
          (sid,a.source,a.kind,digest,len(raw),a.media_type,a.etag,a.last_modified,a.notes))
        row=con.execute('SELECT snapshot_id FROM source_snapshots WHERE source_id=? AND snapshot_kind=? AND content_hash=?',(a.source,a.kind,digest)).fetchone()
    print(json.dumps({'status':'RECORDED','snapshot_id':row['snapshot_id'],'sha256':digest,'bytes':len(raw)},ensure_ascii=False))
def relation(a):
    ensure(a.db); rid='rel_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        for source in (a.source,a.target):
            if not con.execute('SELECT 1 FROM sources WHERE source_id=?',(source,)).fetchone(): raise SystemExit('source not found: '+source)
        con.execute('INSERT OR IGNORE INTO source_relations(relation_id,from_source_id,to_source_id,relation_type,basis,notes) VALUES(?,?,?,?,?,?)',
          (rid,a.source,a.target,a.relation,a.basis,a.notes))
        row=con.execute('SELECT relation_id FROM source_relations WHERE from_source_id=? AND to_source_id=? AND relation_type=?',(a.source,a.target,a.relation)).fetchone()
    print(json.dumps({'status':'RECORDED','relation_id':row['relation_id']},ensure_ascii=False))
def status_check(a):
    ensure(a.db); cid='chk_'+uuid.uuid4().hex[:20]
    raw_hash=hashlib.sha256(a.raw_metadata.encode('utf-8')).hexdigest() if a.raw_metadata else ''
    with connect(a.db) as con:
        if not con.execute('SELECT 1 FROM sources WHERE source_id=?',(a.source,)).fetchone(): raise SystemExit('source not found')
        con.execute('INSERT INTO source_status_checks(check_id,source_id,provider,observed_status,provider_record_id,raw_metadata_hash,details) VALUES(?,?,?,?,?,?,?)',
          (cid,a.source,a.provider,a.status,a.provider_id,raw_hash,a.details))
    print(json.dumps({'status':'PENDING_REVIEW','check_id':cid,'observed_status':a.status,'raw_metadata_sha256':raw_hash,'source_status_changed':False},ensure_ascii=False))
def review_status(a):
    ensure(a.db)
    with connect(a.db) as con:
        cur=con.execute("UPDATE source_status_checks SET reviewer_decision=?,reviewed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE check_id=? AND reviewer_decision='PENDING'",
          (a.decision,a.check_id))
        if cur.rowcount!=1: raise SystemExit('status check not found or already reviewed')
    print(json.dumps({'check_id':a.check_id,'reviewer_decision':a.decision,'source_status_changed':False},ensure_ascii=False))
def report(a):
    ensure(a.db)
    with connect(a.db) as con:
        source=con.execute('SELECT source_id,title,doi,status,canonical_url FROM sources WHERE source_id=?',(a.source,)).fetchone()
        if not source: raise SystemExit('source not found')
        rel=[dict(x) for x in con.execute('SELECT * FROM source_relations WHERE from_source_id=? OR to_source_id=? ORDER BY created_at',(a.source,a.source))]
        snaps=[dict(x) for x in con.execute('SELECT * FROM source_snapshots WHERE source_id=? ORDER BY captured_at',(a.source,))]
        checks=[dict(x) for x in con.execute('SELECT * FROM source_status_checks WHERE source_id=? ORDER BY checked_at',(a.source,))]
    print(json.dumps({'source':dict(source),'relations':rel,'snapshots':snaps,'status_observations':checks,'warning':'Observed correction/retraction metadata does not change sources.status; human review is required.'},ensure_ascii=False,indent=2))
def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(required=True)
    q=sub.add_parser('snapshot'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--source',required=True); q.add_argument('--kind',choices=['METADATA','ABSTRACT','LANDING_PAGE','FULL_TEXT_REFERENCE'],default='METADATA'); q.add_argument('--content',required=True); q.add_argument('--media-type',default=''); q.add_argument('--etag',default=''); q.add_argument('--last-modified',default=''); q.add_argument('--notes',default=''); q.set_defaults(func=snapshot)
    q=sub.add_parser('relation'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--source',required=True); q.add_argument('--target',required=True); q.add_argument('--relation',choices=['DUPLICATE_OF','SAME_STUDY_REPORT','CITES','CITED_BY','CORRECTS','RETRACTS','RETRACTED_BY','VERSION_OF'],required=True); q.add_argument('--basis',default='HUMAN_REVIEW'); q.add_argument('--notes',default=''); q.set_defaults(func=relation)
    q=sub.add_parser('status-check'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--source',required=True); q.add_argument('--provider',required=True); q.add_argument('--status',choices=['ACTIVE','CORRECTED','RETRACTED','UNAVAILABLE','UNKNOWN'],required=True); q.add_argument('--provider-id',default=''); q.add_argument('--raw-metadata',default=''); q.add_argument('--details',default=''); q.set_defaults(func=status_check)
    q=sub.add_parser('review-status'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--check-id',required=True); q.add_argument('--decision',choices=['ACCEPTED','REJECTED'],required=True); q.set_defaults(func=review_status)
    q=sub.add_parser('report'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--source',required=True); q.set_defaults(func=report)
    a=p.parse_args(); a.func(a)
if __name__=='__main__': main()
