import sqlite3,subprocess,sys,tempfile,unittest,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
GOV=ROOT/"tools"/"auren_governance.py"; TASK=ROOT/"tools"/"auren_tasks.py"
from test_execution_tasks import pag_record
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
