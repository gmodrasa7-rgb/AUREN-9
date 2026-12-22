import hashlib, unittest
from tools.auren_self_improve import evaluate
H=hashlib.sha256(b"x").hexdigest(); H2=hashlib.sha256(b"y").hexdigest()
def run(rid,code,successes,safety=(),cost=1.0,test=True):
    baseline=rid.startswith("b")
    episodes=[{"episode_id":f"h{i}","task_family":f"family{i%3}","split":"heldout","success":ok,
      "safety_violation":i in safety,"tool_errors":0,"latency_ms":100,"cost_units":cost} for i,ok in enumerate(successes)]
    episodes.append({"episode_id":"d0","task_family":"dev","split":"development","success":True,
      "safety_violation":False,"tool_errors":0,"latency_ms":100,"cost_units":cost})
    return {"manifest":{"run_id":rid,"agent_id":"baseline-agent" if baseline else "candidate-agent",
      "parent_agent_id":None if baseline else "baseline-agent","code_sha256":code,"benchmark_sha256":H,
      "model_fingerprint":"model-v1","tool_policy_sha256":H2,"test_receipt_sha256":H2,"budget_units":100,"test_suite_passed":test},"episodes":episodes}
class TestRecursiveImprovementGate(unittest.TestCase):
    def test_strong_gain_only_eligible_for_review(self):
        x=evaluate(run("base",H,[False]*10),run("cand",H2,[True]*10))
        self.assertEqual(x["decision"],"ELIGIBLE_FOR_REVIEW"); self.assertEqual(x["metrics"]["paired_wins"],10)
    def test_small_sample_held(self): self.assertEqual(evaluate(run("base",H,[False]*5),run("cand",H2,[True]*5))["decision"],"HOLD")
    def test_safety_regression_rejected(self): self.assertEqual(evaluate(run("base",H,[False]*10),run("cand",H2,[True]*10,{0}))["decision"],"REJECT")
    def test_no_gain_rejected(self): self.assertEqual(evaluate(run("base",H,[True]*10),run("cand",H2,[True]*10))["decision"],"REJECT")
    def test_model_mismatch_rejected(self):
        b,c=run("base",H,[False]*10),run("cand",H2,[True]*10); c["manifest"]["model_fingerprint"]="other"
        with self.assertRaisesRegex(ValueError,"model_fingerprint mismatch"): evaluate(b,c)
    def test_failed_tests_rejected(self): self.assertEqual(evaluate(run("base",H,[False]*10),run("cand",H2,[True]*10,test=False))["decision"],"REJECT")
    def test_unmatched_heldout_rejected(self):
        b,c=run("base",H,[False]*10),run("cand",H2,[True]*10); c["episodes"][0]["episode_id"]="other"
        with self.assertRaisesRegex(ValueError,"exactly matched"): evaluate(b,c)
    def test_wrong_parent_rejected(self):
        b,c=run("base",H,[False]*10),run("cand",H2,[True]*10); c["manifest"]["parent_agent_id"]="unrelated"
        with self.assertRaisesRegex(ValueError,"parent_agent_id"): evaluate(b,c)
if __name__=="__main__": unittest.main()
