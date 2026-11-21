#!/usr/bin/env python3
"""Dependency-free SQLite CLI for the AUREN-9 knowledge base."""
import argparse, hashlib, json, sqlite3, uuid
from urllib.parse import urlsplit
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCHEMA=ROOT/'database'/'schema.sql'
def connect(path):
    con=sqlite3.connect(path); con.row_factory=sqlite3.Row; con.execute('PRAGMA foreign_keys=ON'); return con
def _preflight_schema_history(db_path):
    """Read-only guard: refuse unknown or conflicting SQLite schema histories."""
    path=Path(db_path)
    if not path.is_file() or path.stat().st_size==0:
        return
    uri=path.resolve().as_uri()+'?mode=ro'
    try:
        con=sqlite3.connect(uri,uri=True)
        try:
            tables={row[0] for row in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
            if not tables:
                return
            if 'schema_migrations' not in tables:
                raise SystemExit(
                    'refusing initialization: existing database has tables but no '
                    'schema_migrations history; inspect and back up it before upgrade'
                )
            rows=con.execute(
                'SELECT version,description FROM schema_migrations ORDER BY version'
            ).fetchall()
        finally:
            con.close()
    except sqlite3.DatabaseError as exc:
        raise SystemExit(f'refusing initialization: cannot safely inspect database: {exc}')
    if not rows:
        raise SystemExit(
            'refusing initialization: schema_migrations exists but has no recorded versions'
        )
    expected={
        1:'Initial AUREN schema: provenance, claims, evidence, memory, task state, evaluation and FTS5',
        2:'Add bounded source discovery candidates and ingestion run audit records',
        3:'Add auditable claim-evidence adjudication proposals; no automatic truth promotion',
        4:'Add explicit human-reviewed candidate-to-source promotion with revision tracking',
    }
    versions=[]
    for version,description in rows:
        versions.append(version)
        if version not in expected:
            raise SystemExit(
                f'refusing initialization: unsupported schema migration version {version}; '
                'manual lineage review is required'
            )
        if description!=expected[version]:
            raise SystemExit(
                f'refusing initialization: schema migration v{version} description conflicts '
                'with this code lineage; database was not modified'
            )
    if versions!=list(range(1,max(versions)+1)):
        raise SystemExit(
            f'refusing initialization: non-contiguous schema migration history {versions}; '
            'database was not modified'
        )

def init_db(a):
    _preflight_schema_history(a.db)
    Path(a.db).parent.mkdir(parents=True,exist_ok=True)
    with connect(a.db) as con:
        con.executescript(SCHEMA.read_text(encoding='utf-8'))
        integrity=con.execute('PRAGMA integrity_check').fetchone()[0]
        fk=con.execute('PRAGMA foreign_key_check').fetchall()
    print(json.dumps({'database':a.db,'integrity_check':integrity,'foreign_key_violations':len(fk)},ensure_ascii=False))
    if integrity!='ok' or fk: raise SystemExit(1)
def add_source(a):
    url=a.url.strip()
    if not url: raise SystemExit('source URL must not be empty')
    doi=(a.doi or '').strip().lower() or None
    sid='src_'+hashlib.sha256(url.encode('utf-8')).hexdigest()[:20]
    with connect(a.db) as con:
        # Serialize the lookup-and-insert pair so concurrent CLI writers cannot
        # create duplicate DOI records between the SELECT and INSERT.
        con.execute('BEGIN IMMEDIATE')
        row=con.execute(
            'SELECT source_id,title,canonical_url,doi FROM sources '
            'WHERE canonical_url=? OR (? IS NOT NULL AND lower(doi)=?) '
            'ORDER BY CASE WHEN canonical_url=? THEN 0 ELSE 1 END LIMIT 1',
            (url,doi,doi,url)
        ).fetchone()
        if row:
            result={**dict(row),'created':False,'duplicate':True}
            result['duplicate_by']='canonical_url' if row['canonical_url']==url else 'doi'
            result['doi_conflict']=bool(doi and row['doi'] and row['doi'].strip().lower()!=doi)
        else:
            con.execute(
                'INSERT INTO sources(source_id,canonical_url,doi,title,source_type,license,abstract_or_summary) VALUES(?,?,?,?,?,?,?)',
                (sid,url,doi,a.title,a.type,a.license,a.summary)
            )
            row=con.execute(
                'SELECT source_id,title,canonical_url,doi FROM sources WHERE source_id=?',
                (sid,)
            ).fetchone()
            result={**dict(row),'created':True,'duplicate':False,'duplicate_by':None,'doi_conflict':False}
    print(json.dumps(result,ensure_ascii=False))
def review_candidate(a):
    decision=a.decision
    reason=a.reason.strip()
    if not reason or len(reason)>1000: raise SystemExit('reason must contain 1–1000 characters')
    if decision not in ('ACCEPTED','REJECTED','DUPLICATE'): raise SystemExit('invalid decision')
    result=None
    with connect(a.db) as con:
        candidate=con.execute('SELECT * FROM source_candidates WHERE candidate_id=?',(a.id,)).fetchone()
        if not candidate: raise SystemExit('candidate not found')
        promotion=con.execute('SELECT * FROM candidate_promotions WHERE candidate_id=?',(a.id,)).fetchone()
        reaffirm_corrected=False
        if candidate['review_status']==decision:
            if decision!='ACCEPTED':
                result={'candidate_id':a.id,'decision':decision,'idempotent':True}
                print(json.dumps(result,ensure_ascii=False,indent=2))
                return result
            if promotion and promotion['revision_hash']==_candidate_revision_hash(candidate):
                source_state=con.execute('SELECT status FROM sources WHERE source_id=?',(promotion['source_id'],)).fetchone()
                if source_state and source_state['status']=='ACTIVE':
                    result={'candidate_id':a.id,'decision':decision,'source_id':promotion['source_id'],'idempotent':True}
                    print(json.dumps(result,ensure_ascii=False,indent=2))
                    return result
                if source_state and source_state['status']=='CORRECTED':
                    reaffirm_corrected=True
                else:
                    raise SystemExit('candidate was accepted but its source is retracted, unavailable, superseded, or missing')
        if candidate['review_status']!='PENDING' and not reaffirm_corrected:
            raise SystemExit('candidate is not PENDING; changed or rejected candidates require a fresh ingestion/review cycle')

        if decision=='ACCEPTED':
            try:
                raw=json.loads(candidate['raw_json'])
            except (TypeError,ValueError) as exc:
                raise SystemExit(f'candidate raw_json is invalid: {exc}')
            if not isinstance(raw,dict): raise SystemExit('candidate raw_json must be an object')
            if candidate['provider']=='stackexchange' and raw.get('content_license') not in {
                'CC BY-SA 2.5','CC BY-SA 3.0','CC BY-SA 4.0'
            }:
                raise SystemExit('Stack Exchange candidate lacks a recognized per-post CC BY-SA license')
            url=candidate['landing_url']
            parsed=urlsplit(url)
            if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:
                raise SystemExit('candidate URL must be a canonical HTTPS URL')
            revision_hash=_candidate_revision_hash(candidate)
            if not revision_hash: raise SystemExit('candidate lacks a valid full-body SHA-256 hash; cannot promote')
            source_id='src_'+hashlib.sha256(url.encode('utf-8')).hexdigest()[:20]
            existing=con.execute('SELECT * FROM sources WHERE canonical_url=?',(url,)).fetchone()
            publisher=candidate['provider']
            if candidate['provider']=='stackexchange':
                site=raw.get('site')
                publisher=f"Stack Exchange ({site})" if isinstance(site,str) and site else 'Stack Exchange'
            elif candidate['provider'] in ('github','github_issues'):
                publisher='GitHub Issues'
            license_value=raw.get('content_license')
            if not isinstance(license_value,str) or not license_value.strip(): license_value=None
            content_hash=revision_hash
            version_label=raw.get('last_activity_at') or raw.get('updated_at') or raw.get('last_edit_at')
            if existing:
                source_id=existing['source_id']
                if existing['status'] in ('RETRACTED','UNAVAILABLE','SUPERSEDED'):
                    raise SystemExit(f"source is {existing['status']}; explicit source recovery is required")
                before={k:existing[k] for k in ('title','authors','publisher','published_at','source_type','version_label','license','content_hash','abstract_or_summary','status')}
                after={
                    'title':candidate['title'],'authors':candidate['authors'],'publisher':publisher,
                    'published_at':candidate['published_at'],'source_type':'community',
                    'version_label':version_label,'license':license_value,'content_hash':content_hash,
                    'abstract_or_summary':candidate['abstract'],'status':'ACTIVE'
                }
                if before!=after:
                    con.execute('''UPDATE sources SET title=?,authors=?,publisher=?,published_at=?,source_type='community',
                        version_label=?,license=?,content_hash=?,abstract_or_summary=?,status='ACTIVE',
                        updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE source_id=?''',
                        (candidate['title'],candidate['authors'],publisher,candidate['published_at'],version_label,
                         license_value,content_hash,candidate['abstract'],source_id))
                    con.execute('''INSERT INTO change_events(event_id,entity_type,entity_id,action,before_json,after_json,reason)
                        VALUES(?,?,?,?,?,?,?)''',
                        ('evt_'+uuid.uuid4().hex[:20],'source',source_id,'SOURCE_REVISION_ACCEPTED',
                         json.dumps(before,ensure_ascii=False),json.dumps(after,ensure_ascii=False),reason))
            else:
                con.execute('''INSERT INTO sources(source_id,canonical_url,doi,title,authors,publisher,published_at,
                    source_type,version_label,license,content_hash,status,abstract_or_summary)
                    VALUES(?,?,?,?,?,?,?,'community',?,?,?,'ACTIVE',?)''',
                    (source_id,url,candidate['doi'],candidate['title'],candidate['authors'],publisher,
                     candidate['published_at'],version_label,license_value,content_hash,candidate['abstract']))
            if promotion:
                before_promotion={k:promotion[k] for k in ('source_id','revision_hash','rationale')}
                con.execute('''UPDATE candidate_promotions SET source_id=?,revision_hash=?,rationale=?,
                    promoted_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE candidate_id=?''',
                    (source_id,revision_hash,reason,a.id))
            else:
                before_promotion=None
                con.execute('INSERT INTO candidate_promotions(candidate_id,source_id,revision_hash,rationale) VALUES(?,?,?,?)',
                    (a.id,source_id,revision_hash,reason))
            con.execute("UPDATE source_candidates SET review_status='ACCEPTED' WHERE candidate_id=?",(a.id,))
            con.execute('''INSERT INTO change_events(event_id,entity_type,entity_id,action,before_json,after_json,reason)
                VALUES(?,?,?,?,?,?,?)''',
                ('evt_'+uuid.uuid4().hex[:20],'source_candidate',a.id,'CANDIDATE_ACCEPTED',
                 json.dumps({'review_status':'PENDING','promotion':before_promotion},ensure_ascii=False),
                 json.dumps({'review_status':'ACCEPTED','source_id':source_id,'revision_hash':revision_hash},ensure_ascii=False),reason))
            result={'candidate_id':a.id,'decision':decision,'source_id':source_id,'revision_hash':revision_hash,'idempotent':False}
        else:
            if promotion:
                source=con.execute('SELECT source_id,status FROM sources WHERE source_id=?',(promotion['source_id'],)).fetchone()
                if source and source['status']=='ACTIVE':
                    con.execute("UPDATE sources SET status='CORRECTED',updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE source_id=?",(source['source_id'],))
                    con.execute('''INSERT INTO change_events(event_id,entity_type,entity_id,action,before_json,after_json,reason)
                        VALUES(?,?,?,?,?,?,?)''',
                        ('evt_'+uuid.uuid4().hex[:20],'source',source['source_id'],'SOURCE_MARKED_CORRECTED',
                         json.dumps({'status':'ACTIVE'}),json.dumps({'status':'CORRECTED'}),reason))
            con.execute('UPDATE source_candidates SET review_status=? WHERE candidate_id=?',(decision,a.id))
            con.execute('''INSERT INTO change_events(event_id,entity_type,entity_id,action,before_json,after_json,reason)
                VALUES(?,?,?,?,?,?,?)''',
                ('evt_'+uuid.uuid4().hex[:20],'source_candidate',a.id,'CANDIDATE_'+decision,
                 json.dumps({'review_status':'PENDING'}),json.dumps({'review_status':decision}),reason))
            result={'candidate_id':a.id,'decision':decision,'source_id':promotion['source_id'] if promotion else None,'idempotent':False}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return result


def _candidate_revision_hash(candidate):
    try:
        raw=json.loads(candidate['raw_json'])
    except (TypeError,ValueError):
        raw={}
    value=raw.get('body_sha256') if isinstance(raw,dict) else None
    if isinstance(value,str) and len(value)==64 and all(ch in '0123456789abcdef' for ch in value.lower()):
        return value.lower()
    return None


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
        tables=['sources','claims','evidence','memory_items','decisions','tasks','evaluations','change_events','source_candidates','candidate_promotions','ingestion_runs']
        counts={t:con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in tables}
    print(json.dumps({'integrity_check':integrity,'foreign_key_violations':fk,'counts':counts},ensure_ascii=False,indent=2))
    if integrity!='ok' or fk: raise SystemExit(1)

def adjudicate(a):
    aid='adj_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        # Keep claim, evidence, source, promotion, and candidate reads on one
        # SQLite snapshot. IMMEDIATE also prevents a concurrent ingestion or
        # review write from changing eligibility before the proposal is stored.
        con.execute('BEGIN IMMEDIATE')
        claim=con.execute('SELECT claim_id,claim_text,epistemic_status FROM claims WHERE claim_id=?',(a.claim,)).fetchone()
        if not claim: raise SystemExit('claim not found')
        rows=con.execute('SELECT e.direction,e.locator,e.excerpt_or_summary,e.limitations,s.source_id,s.title,s.status AS source_status,s.source_type,s.content_hash FROM evidence e JOIN sources s ON s.source_id=e.source_id WHERE e.claim_id=? ORDER BY e.created_at',(a.claim,)).fetchall()
        # Candidate-backed sources count only while their exact reviewed revision remains ACCEPTED.
        promotions=con.execute('''SELECT cp.source_id,cp.revision_hash,sc.review_status,sc.raw_json,sc.abstract
            FROM candidate_promotions cp JOIN source_candidates sc ON sc.candidate_id=cp.candidate_id''').fetchall()
        promotion_groups={}
        for promotion in promotions:
            promotion_groups.setdefault(promotion['source_id'],[]).append(promotion)
        promoted_source_ids=set(promotion_groups)
        valid_source_ids=set()
        for source_id,group in promotion_groups.items():
            source=con.execute('SELECT content_hash,status FROM sources WHERE source_id=?',(source_id,)).fetchone()
            if source and source['status']=='ACTIVE' and source['content_hash'] and all(
                p['review_status']=='ACCEPTED' and
                _candidate_revision_hash(p)==p['revision_hash']==source['content_hash']
                for p in group
            ):
                valid_source_ids.add(source_id)
        # Manual sources without a candidate-promotion record retain the existing ACTIVE rule.
        active=[r for r in rows if r['source_status']=='ACTIVE' and
            (r['source_id'] not in promoted_source_ids or r['source_id'] in valid_source_ids)]
        # Count each active source record once per direction, not each excerpt.
        support_sources={r['source_id'] for r in active if r['direction']=='SUPPORTS'}
        contradict_sources={r['source_id'] for r in active if r['direction']=='CONTRADICTS'}
        qualifies_sources={r['source_id'] for r in active if r['direction']=='QUALIFIES'}
        s=len(support_sources); c=len(contradict_sources); q=len(qualifies_sources)
        active_source_count=len({r['source_id'] for r in active})
        if not active: verdict='INSUFFICIENT'
        elif s and c: verdict='MIXED'
        elif c and not s: verdict='CONTRADICTS'
        elif s and not c: verdict='SUPPORTS'
        else: verdict='INSUFFICIENT'
        limitations=[]
        if any(r['source_status']!='ACTIVE' for r in rows): limitations.append('Some linked sources are not ACTIVE and were excluded from the directional tally.')
        if any(r['source_status']=='ACTIVE' and r['source_id'] in promoted_source_ids and r['source_id'] not in valid_source_ids for r in rows): limitations.append('Some candidate-backed sources have an unaccepted or changed revision and were excluded from the directional tally.')
        if q: limitations.append('QUALIFIES evidence exists; inspect scope and boundary conditions.')
        if active_source_count<2: limitations.append('Fewer than two distinct active source records; independent study corroboration is NOT established.')
        if any(not r['locator'] for r in active): limitations.append('At least one active evidence record has no precise locator.')
        limitations.append('Distinct source records are not necessarily distinct or independent studies; study-level deduplication is not implemented.')
        rationale=f"Rule-based proposal only: {s} distinct source records SUPPORT, {c} CONTRADICT, {q} QUALIFY across {active_source_count} active source records and {len(active)} active evidence records. This is not a truth probability, source-quality score, or assessment of study independence."
        con.execute('INSERT INTO adjudications(adjudication_id,claim_id,verdict,review_state,support_count,contradict_count,qualifies_count,evidence_count,rationale,limitations) VALUES(?,?,?,?,?,?,?,?,?,?)',
         (aid,a.claim,verdict,'PROPOSED',s,c,q,len(active),rationale,' '.join(limitations)))
        con.execute('INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason) VALUES(?,?,?,?,?,?)',
         ('evt_'+uuid.uuid4().hex[:20],'adjudication',aid,'PROPOSED',json.dumps({'claim_id':a.claim,'verdict':verdict,'support_sources':s,'contradict_sources':c,'qualifies_sources':q,'active_sources':active_source_count,'active_evidence_records':len(active)},ensure_ascii=False),'Distinct-source rule-based proposal; human review required'))
    print(json.dumps({'adjudication_id':aid,'claim_id':a.claim,'claim_text':claim['claim_text'],'original_status':claim['epistemic_status'],'verdict':verdict,'support':s,'contradict':c,'qualifies':q,'source_count':active_source_count,'active_evidence':len(active),'rationale':rationale,'limitations':limitations,'review_state':'PROPOSED'},ensure_ascii=False,indent=2))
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
    q=s.add_parser('review-candidate'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--id',required=True); q.add_argument('--decision',choices=['ACCEPTED','REJECTED','DUPLICATE'],required=True); q.add_argument('--reason',required=True); q.set_defaults(func=review_candidate)
    q=s.add_parser('add-claim'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--text',required=True); q.add_argument('--scope',default=''); q.add_argument('--status',choices=['OBSERVED','CONFIRMED','INFERRED','HYPOTHESIS','UNVERIFIED','REFUTED','SUPERSEDED'],default='UNVERIFIED'); q.add_argument('--confidence',type=float); q.set_defaults(func=add_claim)
    q=s.add_parser('add-evidence'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--claim',required=True); q.add_argument('--source',required=True); q.add_argument('--direction',choices=['SUPPORTS','CONTRADICTS','QUALIFIES'],required=True); q.add_argument('--locator',default=''); q.add_argument('--summary',required=True); q.add_argument('--method',default=''); q.add_argument('--limitations',default=''); q.set_defaults(func=add_evidence)
    q=s.add_parser('search'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--query',required=True); q.add_argument('--limit',type=int,default=10); q.set_defaults(func=search)
    q=s.add_parser('check'); q.add_argument('--db',default='data/auren.sqlite'); q.set_defaults(func=check)
    q=s.add_parser('adjudicate'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--claim',required=True); q.set_defaults(func=adjudicate)
    q=s.add_parser('adjudications'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--state',choices=['ALL','PROPOSED','ACCEPTED','REJECTED','SUPERSEDED'],default='PROPOSED'); q.add_argument('--limit',type=int,default=20); q.set_defaults(func=adjudication_list)
    q=s.add_parser('review-adjudication'); q.add_argument('--db',default='data/auren.sqlite'); q.add_argument('--id',required=True); q.add_argument('--decision',choices=['ACCEPTED','REJECTED'],required=True); q.add_argument('--reason',required=True); q.set_defaults(func=review_adjudication)
    a=p.parse_args(); a.func(a)
if __name__=='__main__': main()
