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
        integrity=con.execute('PRAGMA integrity_check').fetchone()[0]
        fk=[dict(r) for r in con.execute('PRAGMA foreign_key_check')]
        tables=['sources','claims','evidence','memory_items','decisions','tasks','evaluations','change_events','adjudications','adjudication_claim_snapshots','adjudication_evidence_links','adjudication_source_snapshots','adjudication_seals']
        counts={t:con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in tables}
        seal_errors=[]
        seals=con.execute('SELECT adjudication_id,manifest_version,manifest_json,manifest_sha256 FROM adjudication_seals ORDER BY adjudication_id').fetchall()
        for seal in seals:
            aid=seal['adjudication_id']
            raw=seal['manifest_json']
            digest=hashlib.sha256(raw.encode('utf-8')).hexdigest()
            try: manifest=json.loads(raw)
            except Exception: manifest={}
            links={r['evidence_id']:dict(r) for r in con.execute('SELECT evidence_id,direction_at_adjudication,source_status_at_adjudication,included_in_tally FROM adjudication_evidence_links WHERE adjudication_id=?',(aid,))}
            source_snaps={r['evidence_id']:dict(r) for r in con.execute('SELECT * FROM adjudication_source_snapshots WHERE adjudication_id=?',(aid,))}
            claim=con.execute('SELECT * FROM adjudication_claim_snapshots WHERE adjudication_id=?',(aid,)).fetchone()
            adjudication=con.execute('SELECT * FROM adjudications WHERE adjudication_id=?',(aid,)).fetchone()
            errors=[]
            if digest!=seal['manifest_sha256']: errors.append('manifest_hash')
            if seal['manifest_version']!=1 or manifest.get('manifest_version')!=1 or manifest.get('adjudication_id')!=aid: errors.append('manifest_schema_or_identity')
            if manifest.get('algorithm')!='AUREN-COUNT-TRIAGE-v1': errors.append('unknown_adjudication_algorithm')
            if claim is None or adjudication is None: errors.append('missing_claim_snapshot_or_adjudication')
            else:
                if claim['claim_id']!=adjudication['claim_id']: errors.append('claim_snapshot_identity_mismatch')
                expected_claim={'claim_text':claim['claim_text_at_adjudication'],'scope':claim['scope_at_adjudication'],'epistemic_status':claim['epistemic_status_at_adjudication'],'confidence':claim['confidence_at_adjudication'],'valid_from':claim['valid_from_at_adjudication'],'valid_until':claim['valid_until_at_adjudication']}
                if manifest.get('claim')!=expected_claim: errors.append('claim_snapshot_mismatch')
                fingerprint=hashlib.sha256(json.dumps(expected_claim,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()
                if fingerprint!=claim['claim_fingerprint'] or manifest.get('claim_fingerprint')!=fingerprint: errors.append('claim_fingerprint_mismatch')
                result=manifest.get('result',{})
                for key,column in [('verdict','verdict'),('support_count','support_count'),('contradict_count','contradict_count'),('qualifies_count','qualifies_count'),('active_evidence_count','evidence_count'),('rationale','rationale'),('limitations','limitations')]:
                    actual=adjudication[column]
                    expected=' '.join(result.get(key,[])) if key=='limitations' and isinstance(result.get(key),list) else result.get(key)
                    if actual!=expected: errors.append('adjudication_result_mismatch:'+key)
            inputs=manifest.get('evidence_inputs',[])
            input_ids=[item.get('evidence_id') for item in inputs if isinstance(item,dict)]
            if len(input_ids)!=len(inputs) or len(set(input_ids))!=len(input_ids) or set(input_ids)!=set(links) or set(input_ids)!=set(source_snaps):
                errors.append('evidence_membership_mismatch')
            for item in inputs:
                if not isinstance(item,dict): continue
                eid=item.get('evidence_id')
                link=links.get(eid); snap=source_snaps.get(eid)
                if not link or not snap: continue
                evidence=con.execute('SELECT source_id,direction,locator,excerpt_or_summary,method,limitations FROM evidence WHERE evidence_id=?',(eid,)).fetchone()
                src=item.get('source',{})
                if evidence is None: errors.append('missing_evidence:'+str(eid)); continue
                if (evidence['source_id']!=item.get('source_id') or evidence['direction']!=item.get('direction') or evidence['locator']!=item.get('locator') or evidence['excerpt_or_summary']!=item.get('excerpt_or_summary') or evidence['method']!=item.get('method') or evidence['limitations']!=item.get('limitations')):
                    errors.append('evidence_payload_mismatch:'+str(eid))
                expected_included=src.get('status_at_adjudication')=='ACTIVE'
                if bool(item.get('included_in_tally'))!=expected_included or bool(link['included_in_tally'])!=expected_included:
                    errors.append('tally_inclusion_rule_mismatch:'+str(eid))
                if (link['direction_at_adjudication']!=item.get('direction') or link['source_status_at_adjudication']!=src.get('status_at_adjudication') or bool(link['included_in_tally'])!=bool(item.get('included_in_tally'))):
                    errors.append('evidence_link_mismatch:'+str(eid))
                snap_fields={'source_id':item.get('source_id'),'canonical_url':src.get('canonical_url'),'doi':src.get('doi'),'title':src.get('title'),'publisher':src.get('publisher'),'published_at':src.get('published_at'),'accessed_at':src.get('accessed_at'),'source_type':src.get('source_type'),'version_label':src.get('version_label'),'license':src.get('license'),'content_hash':src.get('content_hash'),'source_status_at_adjudication':src.get('status_at_adjudication')}
                if any(snap.get(k)!=v for k,v in snap_fields.items()): errors.append('source_snapshot_mismatch:'+str(eid))
            # Recompute the rule-based proposal from the frozen inputs. A matching
            # hash alone only proves that the manifest is self-consistent; it does
            # not prove that its tally agrees with the evidence it records.
            valid_inputs=[item for item in inputs if isinstance(item,dict) and isinstance(item.get('source'),dict)]
            active_inputs=[item for item in valid_inputs if item['source'].get('status_at_adjudication')=='ACTIVE']
            support=sum(item.get('direction')=='SUPPORTS' for item in active_inputs)
            contradict=sum(item.get('direction')=='CONTRADICTS' for item in active_inputs)
            qualifies=sum(item.get('direction')=='QUALIFIES' for item in active_inputs)
            if not active_inputs: expected_verdict='INSUFFICIENT'
            elif support and contradict: expected_verdict='MIXED'
            elif contradict and not support: expected_verdict='CONTRADICTS'
            elif support and not contradict: expected_verdict='SUPPORTS'
            else: expected_verdict='INSUFFICIENT'
            expected_tally={'verdict':expected_verdict,'support_count':support,'contradict_count':contradict,'qualifies_count':qualifies,'active_evidence_count':len(active_inputs)}
            result=manifest.get('result',{})
            for key,value in expected_tally.items():
                if result.get(key)!=value: errors.append('manifest_tally_mismatch:'+key)
                if adjudication is not None:
                    column='evidence_count' if key=='active_evidence_count' else key
                    if adjudication[column]!=value: errors.append('stored_tally_mismatch:'+key)
            if errors: seal_errors.append({'adjudication_id':aid,'reasons':sorted(set(errors))})
    report={'integrity_check':integrity,'foreign_key_violations':fk,'seal_integrity':'failed' if seal_errors else 'ok','seal_errors':seal_errors,'unsealed_adjudications':counts['adjudications']-counts['adjudication_seals'],'counts':counts}
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if integrity!='ok' or fk or seal_errors: raise SystemExit(1)

def adjudicate(a):
    aid='adj_'+uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        # A single write-reserved transaction freezes claim, evidence, and source inputs.
        con.execute('BEGIN IMMEDIATE')
        claim=con.execute('SELECT claim_id,claim_text,scope,epistemic_status,confidence,valid_from,valid_until FROM claims WHERE claim_id=?',(a.claim,)).fetchone()
        if not claim: raise SystemExit('claim not found')
        rows=con.execute('''SELECT e.evidence_id,e.source_id,e.direction,e.locator,e.excerpt_or_summary,e.method,e.limitations,
          s.canonical_url,s.doi,s.title AS source_title,s.publisher,s.published_at,s.accessed_at,s.source_type,s.version_label,s.license,s.content_hash,s.status AS source_status
          FROM evidence e JOIN sources s ON s.source_id=e.source_id WHERE e.claim_id=? ORDER BY e.evidence_id''',(a.claim,)).fetchall()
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
        if any(r['source_status']!='ACTIVE' for r in rows): limitations.append('Some linked sources were non-ACTIVE at adjudication time and were excluded from the directional tally.')
        if qualifies: limitations.append('QUALIFIES evidence exists; inspect scope and boundary conditions.')
        if len(active)<2: limitations.append('Fewer than two active evidence records; independent corroboration is not established.')
        if any(not r['locator'] for r in active): limitations.append('At least one active evidence record has no precise locator.')
        rationale=f"Rule-based proposal only: {support} SUPPORTS, {contradict} CONTRADICTS, {qualifies} QUALIFIES across {len(active)} active evidence records. This is not a truth probability or an assessment of study quality."
        claim_data={k:claim[k] for k in ('claim_text','scope','epistemic_status','confidence','valid_from','valid_until')}
        claim_fingerprint=hashlib.sha256(json.dumps(claim_data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()
        con.execute('INSERT INTO adjudications(adjudication_id,claim_id,verdict,review_state,support_count,contradict_count,qualifies_count,evidence_count,rationale,limitations) VALUES(?,?,?,?,?,?,?,?,?,?)',(aid,a.claim,verdict,'PROPOSED',support,contradict,qualifies,len(active),rationale,' '.join(limitations)))
        con.execute('INSERT INTO adjudication_claim_snapshots(adjudication_id,claim_id,claim_text_at_adjudication,scope_at_adjudication,epistemic_status_at_adjudication,confidence_at_adjudication,valid_from_at_adjudication,valid_until_at_adjudication,claim_fingerprint) VALUES(?,?,?,?,?,?,?,?,?)',(aid,a.claim,claim['claim_text'],claim['scope'],claim['epistemic_status'],claim['confidence'],claim['valid_from'],claim['valid_until'],claim_fingerprint))
        con.executemany('INSERT INTO adjudication_evidence_links(adjudication_id,evidence_id,direction_at_adjudication,source_status_at_adjudication,included_in_tally) VALUES(?,?,?,?,?)',[(aid,r['evidence_id'],r['direction'],r['source_status'],1 if r['source_status']=='ACTIVE' else 0) for r in rows])
        con.executemany('INSERT INTO adjudication_source_snapshots(adjudication_id,evidence_id,source_id,canonical_url,doi,title,publisher,published_at,accessed_at,source_type,version_label,license,content_hash,source_status_at_adjudication) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
         [(aid,r['evidence_id'],r['source_id'],r['canonical_url'],r['doi'],r['source_title'],r['publisher'],r['published_at'],r['accessed_at'],r['source_type'],r['version_label'],r['license'],r['content_hash'],r['source_status']) for r in rows])
        evidence_inputs=[{'evidence_id':r['evidence_id'],'source_id':r['source_id'],'direction':r['direction'],'locator':r['locator'],'excerpt_or_summary':r['excerpt_or_summary'],'method':r['method'],'limitations':r['limitations'],'source':{'canonical_url':r['canonical_url'],'doi':r['doi'],'title':r['source_title'],'publisher':r['publisher'],'published_at':r['published_at'],'accessed_at':r['accessed_at'],'source_type':r['source_type'],'version_label':r['version_label'],'license':r['license'],'content_hash':r['content_hash'],'status_at_adjudication':r['source_status']},'included_in_tally':r['source_status']=='ACTIVE'} for r in rows]
        manifest={'manifest_version':1,'adjudication_id':aid,'algorithm':'AUREN-COUNT-TRIAGE-v1','claim':claim_data,'claim_fingerprint':claim_fingerprint,'evidence_inputs':evidence_inputs,'result':{'verdict':verdict,'support_count':support,'contradict_count':contradict,'qualifies_count':qualifies,'active_evidence_count':len(active),'rationale':rationale,'limitations':limitations,'review_state':'PROPOSED'}}
        manifest_json=json.dumps(manifest,ensure_ascii=False,sort_keys=True,separators=(',',':'))
        manifest_sha256=hashlib.sha256(manifest_json.encode('utf-8')).hexdigest()
        con.execute('INSERT INTO adjudication_seals(adjudication_id,manifest_version,manifest_json,manifest_sha256) VALUES(?,?,?,?)',(aid,1,manifest_json,manifest_sha256))
        con.execute('INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason) VALUES(?,?,?,?,?,?)',
         ('evt_'+uuid.uuid4().hex[:20],'adjudication',aid,'PROPOSED',json.dumps({'claim_id':a.claim,'verdict':verdict,'support':support,'contradict':contradict,'qualifies':qualifies,'evidence_ids':[r['evidence_id'] for r in rows],'claim_fingerprint':claim_fingerprint,'manifest_sha256':manifest_sha256},ensure_ascii=False),'Sealed rule-based evidence tally; human review required'))
    print(json.dumps({'adjudication_id':aid,'claim_id':a.claim,'claim_text':claim['claim_text'],'claim_scope':claim['scope'],'original_status':claim['epistemic_status'],'claim_fingerprint':claim_fingerprint,'manifest_sha256':manifest_sha256,'verdict':verdict,'support':support,'contradict':contradict,'qualifies':qualifies,'active_evidence':len(active),'evidence_refs':[{'evidence_id':r['evidence_id'],'direction':r['direction'],'source_status_at_adjudication':r['source_status'],'included_in_tally':r['source_status']=='ACTIVE'} for r in rows],'rationale':rationale,'limitations':limitations,'review_state':'PROPOSED'},ensure_ascii=False,indent=2))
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
