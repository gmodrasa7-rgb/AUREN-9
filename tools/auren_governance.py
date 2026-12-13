#!/usr/bin/env python3
"""Append-only AUREN goal, failure, and contribution governance ledger."""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, sys, uuid
from datetime import datetime, timezone

def now(): return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")
def canon(v): return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def sha(v): return hashlib.sha256(v.encode("utf-8")).hexdigest()
def db(path):
 c=sqlite3.connect(path,timeout=30); c.row_factory=sqlite3.Row
 c.execute("PRAGMA foreign_keys=ON"); c.execute("PRAGMA busy_timeout=30000"); return c
def goal_event(c,gid,kind,payload):
 row=c.execute("SELECT event_hash FROM goal_events WHERE goal_id=? ORDER BY rowid DESC LIMIT 1",(gid,)).fetchone()
 previous=row[0] if row else ""; stamp=now()
 digest=sha(canon({"goal_id":gid,"event_type":kind,"payload":payload,"previous_event_hash":previous,"created_at":stamp}))
 c.execute("INSERT INTO goal_events VALUES(?,?,?,?,?,?,?)",("gev_"+uuid.uuid4().hex,gid,kind,canon(payload),previous,digest,stamp))
def goal_create(a):
 with db(a.db) as c:
  c.execute("BEGIN IMMEDIATE")
  if a.parent and not c.execute("SELECT 1 FROM goals WHERE goal_id=? AND status='ACTIVE'",(a.parent,)).fetchone(): raise ValueError("parent goal must exist and be ACTIVE")
  if a.supersedes and not c.execute("SELECT 1 FROM goals WHERE goal_id=?",(a.supersedes,)).fetchone(): raise ValueError("superseded goal not found")
  stamp=now()
  c.execute("INSERT INTO goals(goal_id,parent_goal_id,supersedes_goal_id,title,statement,scope,owner_id,priority,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(a.goal,a.parent,a.supersedes,a.title,a.statement,a.scope,a.owner,a.priority,"ACTIVE",stamp,stamp))
  goal_event(c,a.goal,"GOAL_CREATED",{"title":a.title,"statement":a.statement,"scope":a.scope,"owner_id":a.owner,"priority":a.priority,"parent_goal_id":a.parent,"supersedes_goal_id":a.supersedes})
 return {"goal_id":a.goal,"status":"CREATED"}
def goal_link(a):
 with db(a.db) as c:
  c.execute("BEGIN IMMEDIATE")
  if not c.execute("SELECT 1 FROM execution_tasks WHERE task_id=?",(a.task,)).fetchone(): raise ValueError("task not found")
  if not c.execute("SELECT 1 FROM goals WHERE goal_id=? AND status='ACTIVE'",(a.goal,)).fetchone(): raise ValueError("task can only link to an ACTIVE goal")
  lid="tgl_"+uuid.uuid4().hex
  c.execute("INSERT INTO execution_task_goals VALUES(?,?,?,?,?,?,?)",(lid,a.task,a.goal,a.relation,a.rationale,a.actor,now()))
  goal_event(c,a.goal,"TASK_LINKED",{"task_id":a.task,"link_id":lid,"relation":a.relation,"rationale":a.rationale,"actor_id":a.actor})
 return {"link_id":lid,"task_id":a.task,"goal_id":a.goal,"status":"LINKED"}
def failure_add(a):
 with db(a.db) as c:
  c.execute("BEGIN IMMEDIATE")
  if a.task and not c.execute("SELECT 1 FROM execution_tasks WHERE task_id=?",(a.task,)).fetchone(): raise ValueError("task not found")
  if a.goal and not c.execute("SELECT 1 FROM goals WHERE goal_id=?",(a.goal,)).fetchone(): raise ValueError("goal not found")
  c.execute("INSERT INTO failure_episodes(failure_id,task_id,goal_id,stage,category,summary,impact,evidence_ref,status,detected_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(a.failure,a.task,a.goal,a.stage,a.category,a.summary,a.impact,a.evidence,"OPEN",now()))
 return {"failure_id":a.failure,"status":"RECORDED"}
def contribution_add(a):
 with db(a.db) as c:
  c.execute("BEGIN IMMEDIATE")
  if a.task and not c.execute("SELECT 1 FROM execution_tasks WHERE task_id=?",(a.task,)).fetchone(): raise ValueError("task not found")
  if a.goal and not c.execute("SELECT 1 FROM goals WHERE goal_id=?",(a.goal,)).fetchone(): raise ValueError("goal not found")
  c.execute("INSERT INTO contributions VALUES(?,?,?,?,?,?,?,?)",(a.contribution,a.task,a.goal,a.contributor,a.kind,a.description,a.evidence,now()))
 return {"contribution_id":a.contribution,"status":"RECORDED"}
def rights_add(a):
 with db(a.db) as c:
  c.execute("INSERT INTO contribution_rights VALUES(?,?,?,?,?,?,?)",("rgt_"+uuid.uuid4().hex,a.contribution,a.holder,a.permission,a.consent,a.restrictions,now()))
 return {"contribution_id":a.contribution,"rights_status":"RECORDED"}
def return_add(a):
 with db(a.db) as c:
  c.execute("INSERT INTO contribution_returns VALUES(?,?,?,?,?,?,?,?,?)",("ret_"+uuid.uuid4().hex,a.contribution,a.recipient,a.kind,a.measure,a.basis,a.status,a.evidence,now()))
 return {"contribution_id":a.contribution,"return_status":a.status}
def audit_db(a):
 with db(a.db) as c:
  integrity=[r[0] for r in c.execute("PRAGMA integrity_check").fetchall()]
  fk=[dict(r) for r in c.execute("PRAGMA foreign_key_check").fetchall()]
  tasks=[dict(r) for r in c.execute("SELECT t.task_id,t.state FROM execution_tasks t LEFT JOIN execution_task_goals l ON l.task_id=t.task_id WHERE l.task_id IS NULL ORDER BY t.created_at,t.task_id").fetchall()]
  goals=[dict(r) for r in c.execute("SELECT g.goal_id,g.status FROM goals g LEFT JOIN execution_task_goals l ON l.goal_id=g.goal_id WHERE g.status='ACTIVE' AND l.goal_id IS NULL ORDER BY g.priority,g.goal_id").fetchall()]
  chain_errors=[]
  for goal in c.execute("SELECT goal_id FROM goals ORDER BY goal_id").fetchall():
   gid=goal["goal_id"]; previous=""
   events=c.execute("SELECT event_type,payload_json,previous_event_hash,event_hash,created_at,rowid FROM goal_events WHERE goal_id=? ORDER BY rowid",(gid,)).fetchall()
   if not events:
    chain_errors.append({"goal_id":gid,"rowid":None,"reason":"GOAL_HAS_NO_CREATION_EVENT"})
   for event in events:
    try:
     payload=json.loads(event["payload_json"])
     expected=sha(canon({"goal_id":gid,"event_type":event["event_type"],"payload":payload,"previous_event_hash":previous,"created_at":event["created_at"]}))
     if event["previous_event_hash"]!=previous or event["event_hash"]!=expected:
      chain_errors.append({"goal_id":gid,"rowid":event["rowid"],"reason":"PREVIOUS_HASH_OR_EVENT_HASH_MISMATCH"})
     previous=event["event_hash"]
    except Exception as exc:
     chain_errors.append({"goal_id":gid,"rowid":event["rowid"],"reason":"INVALID_EVENT_PAYLOAD","detail":str(exc)})
  missing_failure_evidence=[r[0] for r in c.execute("SELECT failure_id FROM failure_episodes WHERE trim(evidence_ref)='' ORDER BY failure_id").fetchall()]
  missing_contribution_evidence=[r[0] for r in c.execute("SELECT contribution_id FROM contributions WHERE trim(evidence_ref)='' ORDER BY contribution_id").fetchall()]
 result={
  "database_integrity":"PASS" if integrity==["ok"] else "FAIL",
  "integrity_messages":integrity,
  "foreign_key_violations":fk,
  "goal_event_chain":"PASS" if not chain_errors else "FAIL",
  "goal_event_chain_errors":chain_errors,
  "orphan_tasks_without_goal_links":tasks,
  "active_goals_without_task_links":goals,
  "failures_without_evidence":missing_failure_evidence,
  "contributions_without_evidence":missing_contribution_evidence
 }
 result["structural_integrity"]="PASS" if result["database_integrity"]=="PASS" and not fk and not chain_errors else "FAIL"
 result["coverage"]="COMPLETE" if not tasks and not goals else "GAPS"
 return result

def main():
 p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest="cmd",required=True)
 def common(q): q.add_argument("--db",required=True)
 q=s.add_parser("goal-create"); common(q); q.add_argument("--goal",required=True); q.add_argument("--title",required=True); q.add_argument("--statement",required=True); q.add_argument("--owner",required=True); q.add_argument("--scope",default=""); q.add_argument("--priority",type=int,default=100); q.add_argument("--parent"); q.add_argument("--supersedes")
 q=s.add_parser("goal-link"); common(q); q.add_argument("--task",required=True); q.add_argument("--goal",required=True); q.add_argument("--relation",choices=["SUPPORTS","MEASURES","CONSTRAINS","DEPENDS_ON"],required=True); q.add_argument("--rationale",required=True); q.add_argument("--actor",required=True)
 q=s.add_parser("failure-add"); common(q); q.add_argument("--failure",required=True); q.add_argument("--task"); q.add_argument("--goal"); q.add_argument("--stage",required=True); q.add_argument("--category",required=True); q.add_argument("--summary",required=True); q.add_argument("--impact",required=True); q.add_argument("--evidence",required=True)
 q=s.add_parser("contribution-add"); common(q); q.add_argument("--contribution",required=True); q.add_argument("--task"); q.add_argument("--goal"); q.add_argument("--contributor",required=True); q.add_argument("--kind",required=True); q.add_argument("--description",required=True); q.add_argument("--evidence",required=True)
 q=s.add_parser("rights-add"); common(q); q.add_argument("--contribution",required=True); q.add_argument("--holder",required=True); q.add_argument("--permission",required=True); q.add_argument("--consent",required=True); q.add_argument("--restrictions",default="")
 q=s.add_parser("return-add"); common(q); q.add_argument("--contribution",required=True); q.add_argument("--recipient",required=True); q.add_argument("--kind",required=True); q.add_argument("--measure",required=True); q.add_argument("--basis",required=True); q.add_argument("--status",choices=["PROPOSED","APPROVED","DELIVERED","DISPUTED","NOT_APPLICABLE"],required=True); q.add_argument("--evidence",required=True)
 q=s.add_parser("audit"); common(q)
 a=p.parse_args(); fn={"goal-create":goal_create,"goal-link":goal_link,"failure-add":failure_add,"contribution-add":contribution_add,"rights-add":rights_add,"return-add":return_add,"audit":audit_db}[a.cmd]
 print(json.dumps(fn(a),ensure_ascii=False,indent=2))
if __name__=="__main__":
 try: main()
 except Exception as e:
  print(json.dumps({"status":"ERROR","error_type":type(e).__name__,"error":str(e)},ensure_ascii=False),file=sys.stderr); raise SystemExit(1)
