import contextlib, importlib.util, io, json, sqlite3, tempfile, unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location("auren_evolution", ROOT/"tools"/"auren_evolution.py")
EV=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EV)

class EvolutionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=str(Path(self.tmp.name)/"test.sqlite")
    def tearDown(self):
        self.tmp.cleanup()
    def call(self, fn, **kwargs):
        args={"db":self.db,"checkpoint":"","next_action":"","reason":"","status":None,"limit":10,"task_id":None,"notes":"","scope":"","conditions":"","sample_size":0,"version":"unversioned","action":"","context":"","result":"","tags":"","procedure":"","relation":"SUPPORTS","decision":"VERIFIED","experience_id":"","strategy_id":"","title":"","lesson":"","outcome":"SUCCESS","metric":"","value":0.0}
        args.update(kwargs)
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            fn(type("Args",(),args)())
        return json.loads(out.getvalue())
    def test_task_experience_strategy_and_reuse(self):
        task=self.call(EV.task_create,title="Test research")["task_id"]
        e1=self.call(EV.experience_record,task_id=task,outcome="SUCCESS",title="Successful retrieval 1",context="search evidence",action="rank exact matches",result="relevant sources found",lesson="Exact phrase search improved source recall",tags="retrieval evidence")["experience_id"]
        task2=self.call(EV.task_create,title="Independent research task")["task_id"]
        e2=self.call(EV.experience_record,task_id=task2,outcome="SUCCESS",title="Successful retrieval 2",context="search evidence",action="rank exact matches",result="second independent task succeeded",lesson="Exact phrase search improved source recall",tags="retrieval evidence")["experience_id"]
        hits=self.call(EV.experience_search,query="retrieval evidence")
        self.assertEqual(len(hits),2)
        sid=self.call(EV.strategy_extract,experience_id=e1,title="Exact phrase first",procedure="Search exact phrases before broad queries",scope="literature retrieval")["strategy_id"]
        with self.assertRaises(SystemExit):
            self.call(EV.strategy_review,strategy_id=sid,decision="VERIFIED",reason="Insufficient evidence")
        self.call(EV.strategy_link,strategy_id=sid,experience_id=e1,relation="SUPPORTS",notes="First successful use")
        self.call(EV.strategy_link,strategy_id=sid,experience_id=e2,relation="SUPPORTS",notes="Independent successful use")
        self.call(EV.strategy_review,strategy_id=sid,decision="VERIFIED",reason="Two distinct successful tasks")
        self.call(EV.strategy_use,task_id=task,strategy_id=sid)
        c=sqlite3.connect(self.db)
        self.assertEqual(c.execute("select count(*) from task_strategy_uses").fetchone()[0],1)
        self.assertEqual(c.execute("pragma foreign_key_check").fetchall(),[])
        self.assertEqual(c.execute("select count(*) from change_events").fetchone()[0],9)
        c.close()
    def test_candidate_cannot_be_applied(self):
        task=self.call(EV.task_create,title="Test")["task_id"]
        exp=self.call(EV.experience_record,outcome="PARTIAL",title="Partial",lesson="Not enough")["experience_id"]
        sid=self.call(EV.strategy_extract,experience_id=exp,title="Candidate",procedure="Try cautiously")["strategy_id"]
        with self.assertRaises(SystemExit):
            self.call(EV.strategy_use,task_id=task,strategy_id=sid)
    def test_evaluation_comparison_is_direction_neutral(self):
        task=self.call(EV.task_create,title="Benchmark")["task_id"]
        self.call(EV.evaluation_record,task_id=task,metric="accuracy",value=0.7,sample_size=20,version="v1",conditions="")
        self.call(EV.evaluation_record,task_id=task,metric="accuracy",value=0.8,sample_size=20,version="v2",conditions="")
        result=self.call(EV.evaluation_compare,task_id=task,metric="accuracy")
        self.assertAlmostEqual(result["absolute_delta"],0.1)
        self.assertEqual(result["status"],"COMPARISON_ONLY")
        self.assertIn("not automatically an improvement",result["warning"])
    def test_task_update_and_invalid_task_reference(self):
        task=self.call(EV.task_create,title="Stateful task")["task_id"]
        updated=self.call(EV.task_update,task_id=task,status="RUNNING",checkpoint="phase 1",next_action="test",reason="test update")
        self.assertEqual(updated["status"],"RUNNING")
        with self.assertRaises(SystemExit):
            self.call(EV.experience_record,task_id="missing",outcome="FAILURE",title="Bad",lesson="No")

    def test_unresolved_contradiction_blocks_verification(self):
        t1=self.call(EV.task_create,title="Support task 1")["task_id"]
        e1=self.call(EV.experience_record,task_id=t1,outcome="SUCCESS",title="Support 1",lesson="Works in context A")["experience_id"]
        t2=self.call(EV.task_create,title="Support task 2")["task_id"]
        e2=self.call(EV.experience_record,task_id=t2,outcome="SUCCESS",title="Support 2",lesson="Works in context A")["experience_id"]
        t3=self.call(EV.task_create,title="Contradiction task")["task_id"]
        e3=self.call(EV.experience_record,task_id=t3,outcome="FAILURE",title="Counterexample",lesson="Fails in context A")["experience_id"]
        sid=self.call(EV.strategy_extract,experience_id=e1,title="Candidate strategy",procedure="Apply procedure",scope="context A")["strategy_id"]
        self.call(EV.strategy_link,strategy_id=sid,experience_id=e1,relation="SUPPORTS")
        self.call(EV.strategy_link,strategy_id=sid,experience_id=e2,relation="SUPPORTS")
        self.call(EV.strategy_link,strategy_id=sid,experience_id=e3,relation="CONTRADICTS")
        with self.assertRaisesRegex(SystemExit,"unresolved CONTRADICTS evidence"):
            self.call(EV.strategy_review,strategy_id=sid,decision="VERIFIED",reason="Must remain pending")
        c=sqlite3.connect(self.db)
        self.assertEqual(c.execute("select status from strategies where strategy_id=?",(sid,)).fetchone()[0],"CANDIDATE")
        c.close()

    def test_non_success_experience_cannot_support_verification(self):
        t1=self.call(EV.task_create,title="Support task 1")["task_id"]
        e1=self.call(EV.experience_record,task_id=t1,outcome="SUCCESS",title="Support 1",lesson="Success")["experience_id"]
        t2=self.call(EV.task_create,title="Support task 2")["task_id"]
        e2=self.call(EV.experience_record,task_id=t2,outcome="SUCCESS",title="Support 2",lesson="Success")["experience_id"]
        e3=self.call(EV.experience_record,task_id=t2,outcome="FAILURE",title="Failure mislabeled support",lesson="Failure")["experience_id"]
        sid=self.call(EV.strategy_extract,experience_id=e1,title="Candidate",procedure="Procedure")["strategy_id"]
        self.call(EV.strategy_link,strategy_id=sid,experience_id=e1,relation="SUPPORTS")
        self.call(EV.strategy_link,strategy_id=sid,experience_id=e2,relation="SUPPORTS")
        self.call(EV.strategy_link,strategy_id=sid,experience_id=e3,relation="SUPPORTS")
        with self.assertRaisesRegex(SystemExit,"SUPPORTS links include FAILURE/PARTIAL"):
            self.call(EV.strategy_review,strategy_id=sid,decision="VERIFIED",reason="Invalid relation")
        c=sqlite3.connect(self.db)
        self.assertEqual(c.execute("select status from strategies where strategy_id=?",(sid,)).fetchone()[0],"CANDIDATE")
        c.close()

if __name__=="__main__": unittest.main()
