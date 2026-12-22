import unittest
from tools.auren_rsi_cycle import propose_generation, pareto_frontier, digest

POLICY={"search_strategy":"breadth_first","memory_strategy":"recent_only",
"verification_strategy":"single_check","planning_strategy":"linear"}
PARENT={"candidate_id":"root-v1","generation":0,"policy":POLICY}
def exp(i, family, failure):
    return {"episode_id":"e"+str(i),"task_family":family,"failure_class":failure,
            "evidence_sha256":digest({"episode":i,"family":family,"failure":failure})}

class TestRSICycle(unittest.TestCase):
    def test_failure_experience_generates_successor_policy(self):
        out=propose_generation([PARENT],[exp(1,"math","retrieval_miss")])
        self.assertEqual(len(out),1)
        self.assertEqual(out[0]["policy"]["memory_strategy"],"failure_indexed")
        self.assertEqual(out[0]["parent_id"],"root-v1")
        self.assertEqual(out[0]["status"],"PROPOSED_NOT_EXECUTED")

    def test_distinct_failures_create_diverse_candidates(self):
        out=propose_generation([PARENT],[exp(1,"math","retrieval_miss"),
            exp(2,"code","safety_violation"),exp(3,"science","timeout")],8)
        self.assertGreaterEqual(len({digest(x["policy"]) for x in out}),3)

    def test_duplicate_episode_rejected(self):
        item=exp(1,"math","retrieval_miss")
        with self.assertRaisesRegex(ValueError,"duplicate"):
            propose_generation([PARENT],[item,item])

    def test_bad_evidence_rejected(self):
        item=exp(1,"math","retrieval_miss"); item["evidence_sha256"]="bad"
        with self.assertRaisesRegex(ValueError,"SHA-256"):
            propose_generation([PARENT],[item])

    def test_pareto_preserves_tradeoffs(self):
        a={"candidate_id":"a","success_rate":.9,"transfer_rate":.5,"safety_score":1.0,"cost":2}
        b={"candidate_id":"b","success_rate":.8,"transfer_rate":.9,"safety_score":1.0,"cost":1}
        c={"candidate_id":"c","success_rate":.7,"transfer_rate":.4,"safety_score":.8,"cost":3}
        kept=pareto_frontier([a,b,c])
        self.assertEqual({x["candidate_id"] for x in kept},{"a","b"})

if __name__=="__main__": unittest.main()
