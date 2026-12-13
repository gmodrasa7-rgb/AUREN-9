import sqlite3,subprocess,sys,tempfile,unittest,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
GOV=ROOT/"tools"/"auren_governance.py"; TASK=ROOT/"tools"/"auren_tasks.py"
from test_execution_tasks import pag_record
from tools import auren_tasks as task_module
class GoalGovernanceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.db=str(Path(self.tmp.name)/"g.sqlite")
  subprocess.run([sys.executable,str(TASK),"init","--db",self.db],check=True,capture_output=True)
 def tearDown(self): self.tmp.cleanup()
 def run_g(self,*args,ok=True):
  p=subprocess.run([sys.executable,str(GOV),*args,"--db",self.db],capture_output=True,text=True)
  if ok and p.returncode: self.fail(p.stderr)
  if not ok: self.assertNotEqual(p.returncode,0); return
  return p.stdout
 def create_task(self):
  return json.loads(subprocess.run([sys.executable,str(TASK),"create","--db",self.db,"--objective","task","--implementer-id","builder","--idempotency-key","k","--acceptance-json",'["x"]'],capture_output=True,text=True,check=True).stdout)["task_id"]
 def test_goal_creation_and_append_only_event_hash_chain(self):
  self.run_g("goal-create","--goal","g.root","--title","Root","--statement","Sustain research","--owner","user")
  self.run_g("goal-create","--goal","g.child","--title","Child","--statement","Improve evidence quality","--owner","user","--parent","g.root")
  with sqlite3.connect(self.db) as c:
   row=c.execute("SELECT previous_event_hash,event_hash FROM goal_events WHERE goal_id='g.root'").fetchone()
   self.assertEqual(row[0],""); self.assertEqual(len(row[1]),64)
   with self.assertRaises(sqlite3.IntegrityError): c.execute("DELETE FROM goal_events WHERE goal_id='g.root'")
   self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(),[])
 def test_goal_link_failure_contribution_rights_and_return(self):
  self.run_g("goal-create","--goal","g1","--title","Goal","--statement","Improve reliability","--owner","user"); t=self.create_task()
  self.run_g("goal-link","--task",t,"--goal","g1","--relation","SUPPORTS","--rationale","Direct test of goal","--actor","user")
  self.run_g("failure-add","--failure","f1","--task",t,"--goal","g1","--stage","TEST","--category","REGRESSION","--summary","test failed","--impact","blocks release","--evidence","ci:run")
  self.run_g("contribution-add","--contribution","c1","--task",t,"--goal","g1","--contributor","user","--kind","RESEARCH","--description","Independent test design","--evidence","git:commit")
  self.run_g("rights-add","--contribution","c1","--holder","user","--permission","non-exclusive use","--consent","consent:1")
  self.run_g("return-add","--contribution","c1","--recipient","user","--kind","CREDIT","--measure","attribution recorded","--basis","verified evidence","--status","PROPOSED","--evidence","ledger:1")
  with sqlite3.connect(self.db) as c:
   for table in ("execution_task_goals","failure_episodes","contributions","contribution_rights","contribution_returns"):
    self.assertEqual(c.execute("SELECT COUNT(*) FROM "+table).fetchone()[0],1)
 def test_duplicate_task_goal_link_rejected(self):
  self.run_g("goal-create","--goal","g1","--title","Goal","--statement","Improve reliability","--owner","user"); t=self.create_task()
  args=("goal-link","--task",t,"--goal","g1","--relation","SUPPORTS","--rationale","relevant","--actor","user")
  self.run_g(*args); self.run_g(*args,ok=False)

 def test_investigation_is_blocked_without_active_goal_link(self):
  task=self.create_task()
  evidence={"sources":["fixture source"],"search_scope":"fixture","prior_work_reviewed":True,"pag0":pag_record()}
  p=subprocess.run([sys.executable,str(TASK),"transition","--db",self.db,"--task",task,"--to-state","INVESTIGATED","--evidence-json",json.dumps(evidence)],capture_output=True,text=True)
  self.assertNotEqual(p.returncode,0)
  self.assertIn("must link to at least one ACTIVE stable goal",p.stderr)
  with sqlite3.connect(self.db) as c:
   self.assertEqual(c.execute("SELECT state FROM execution_tasks WHERE task_id=?",(task,)).fetchone()[0],"PROPOSED")
 def test_audit_reports_orphan_coverage_and_detects_hash_chain_tampering(self):
  self.run_g("goal-create","--goal","g.orphan","--title","Unlinked goal","--statement","Needs task mapping","--owner","user")
  self.create_task()
  report=json.loads(self.run_g("audit"))
  self.assertEqual(report["database_integrity"],"PASS")
  self.assertEqual(report["goal_event_chain"],"PASS")
  self.assertEqual(report["coverage"],"GAPS")
  self.assertEqual([x["goal_id"] for x in report["active_goals_without_task_links"]],["g.orphan"])
  self.assertEqual(len(report["orphan_tasks_without_goal_links"]),1)
  with sqlite3.connect(self.db) as c:
   c.execute("INSERT INTO goal_events(event_id,goal_id,event_type,payload_json,previous_event_hash,event_hash,created_at) VALUES(?,?,?,?,?,?,?)",
    ("forged","g.orphan","FORGED","{}","wrong","f"*64,"2099-01-01T00:00:00.000Z"))
  report=json.loads(self.run_g("audit"))
  self.assertEqual(report["goal_event_chain"],"FAIL")
  self.assertEqual(report["structural_integrity"],"FAIL")

 def test_v5_to_v6_migration_backup_and_restore_preserves_existing_task(self):
  schema=(ROOT/"database"/"schema.sql").read_text(encoding="utf-8")
  marker="-- AUREN goal, failure, and contribution provenance ledger v6."
  self.assertIn(marker,schema)
  legacy_schema=schema.split(marker,1)[0]
  legacy=str(Path(self.tmp.name)/"legacy-v5.sqlite")
  backup=str(Path(self.tmp.name)/"pre-migration-backup.sqlite")
  restored=str(Path(self.tmp.name)/"restored-post-migration.sqlite")
  with sqlite3.connect(legacy) as c:
   c.executescript(legacy_schema)
   c.execute("INSERT INTO execution_tasks(task_id,idempotency_key,request_hash,objective,implementer_id,canonical_repo,base_ref,base_sha,acceptance_json,state,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
    ("legacy-task","legacy-key","a"*64,"legacy objective","legacy-user","","main","b"*40,'["legacy criterion"]',"PROPOSED","2026-01-01T00:00:00Z","2026-01-01T00:00:00Z"))
   c.commit()
  with sqlite3.connect(legacy) as source, sqlite3.connect(backup) as target:
   source.backup(target)
  migrated=subprocess.run([sys.executable,str(TASK),"init","--db",legacy],capture_output=True,text=True)
  self.assertEqual(migrated.returncode,0,migrated.stderr)
  with sqlite3.connect(legacy) as c:
   self.assertEqual(c.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0],6)
   self.assertEqual(c.execute("SELECT objective FROM execution_tasks WHERE task_id='legacy-task'").fetchone()[0],"legacy objective")
   self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0],"ok")
   self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(),[])
   target=sqlite3.connect(restored)
   try: c.backup(target)
   finally: target.close()
  with sqlite3.connect(restored) as c:
   self.assertEqual(c.execute("SELECT objective FROM execution_tasks WHERE task_id='legacy-task'").fetchone()[0],"legacy objective")
   self.assertEqual(c.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0],6)
   self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0],"ok")
   self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(),[])
  with sqlite3.connect(backup) as c:
   self.assertEqual(c.execute("SELECT objective FROM execution_tasks WHERE task_id='legacy-task'").fetchone()[0],"legacy objective")
   self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='goals'").fetchone())

 def test_schema_initialization_rolls_back_partial_ddl_on_error(self):
  broken=Path(self.tmp.name)/"broken-schema.sql"
  broken.write_text("CREATE TABLE rollback_probe(id INTEGER);" + chr(10) + "THIS IS INVALID SQL;" + chr(10),encoding="utf-8")
  target=str(Path(self.tmp.name)/"atomic-init.sqlite")
  original=task_module.SCHEMA
  task_module.SCHEMA=broken
  try:
   with self.assertRaises(sqlite3.OperationalError):
    task_module.initialize(target)
  finally:
   task_module.SCHEMA=original
  with sqlite3.connect(target) as c:
   self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='rollback_probe'").fetchone())
