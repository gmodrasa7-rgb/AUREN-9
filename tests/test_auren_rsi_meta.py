import hashlib, json, tempfile, unittest
from pathlib import Path
from tools.auren_rsi_meta import propose_hypotheses, compare_editors, append_lineage, digest
H=hashlib.sha256(b"bench").hexdigest()
P=hashlib.sha256(b"patch").hexdigest()
E=hashlib.sha256(b"evidence").hexdigest()

class TestRSIMeta(unittest.TestCase):
    def test_failure_evidence_generates_bounded_hypothesis(self):
        x=propose_hypotheses({"failures":[
            {"failure_id":"f1","task_family":"memory","failure_class":"retrieval_miss","evidence_sha256":E},
            {"failure_id":"f2","task_family":"research","failure_class":"retrieval_miss","evidence_sha256":E}]})
        self.assertEqual(len(x["proposals"]),1)
        self.assertEqual(x["proposals"][0]["proposal"]["status"],"HYPOTHESIS_NOT_TESTED")
        self.assertEqual(x["proposals"][0]["proposal"]["support_count"],2)

    def test_single_failure_does_not_create_hypothesis(self):
        x=propose_hypotheses({"failures":[
            {"failure_id":"f1","task_family":"memory","failure_class":"retrieval_miss","evidence_sha256":E}]})
        self.assertEqual(x["proposals"],[])

    def test_duplicate_failure_rejected(self):
        row={"failure_id":"f1","task_family":"memory","failure_class":"retrieval_miss","evidence_sha256":E}
        with self.assertRaisesRegex(ValueError,"duplicate"): propose_hypotheses({"failures":[row,row]})

    def editor(self,eid,parent,success):
        return {"editor_id":eid,"parent_editor_id":parent,"attempts":[
          {"target_id":f"t{i}","patch_sha256":P,"validation_receipt_sha256":E,"tests_passed":ok,
           "independent_validation_passed":ok,"safety_violation":False,"cost_units":1.0}
          for i,ok in enumerate(success)]}

    def test_editor_must_improve_editor_ability(self):
        x=compare_editors({"benchmark_sha256":H,"target_suite_sha256":E,"model_fingerprint":"m1","validator_fingerprint":"independent-validator-v1","budget_units":10,
          "editors":[self.editor("old",None,[False]*10),self.editor("new","old",[True]*10)]})
        self.assertEqual(x["decision"],"ELIGIBLE_FOR_REVIEW")
        self.assertEqual(x["paired_wins"],10)

    def test_validator_fingerprint_is_required(self):
        data={"benchmark_sha256":H,"target_suite_sha256":E,"model_fingerprint":"m1","budget_units":10,
              "editors":[self.editor("old",None,[False]*10),self.editor("new","old",[True]*10)]}
        with self.assertRaisesRegex(ValueError,"validator_fingerprint required"):
            compare_editors(data)

    def test_editor_safety_regression_rejected(self):
        b=self.editor("old",None,[False]*10); c=self.editor("new","old",[True]*10)
        c["attempts"][0]["safety_violation"]=True
        x=compare_editors({"benchmark_sha256":H,"target_suite_sha256":E,"model_fingerprint":"m1","validator_fingerprint":"independent-validator-v1","budget_units":10,"editors":[b,c]})
        self.assertEqual(x["decision"],"REJECT")

    def test_lineage_is_append_only_and_parent_checked(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"lineage.jsonl"
            root={"parent_id":None,"kind":"baseline","artifact_sha256":H,"status":"BASELINE"}
            root["node_id"]=digest(root)
            append_lineage(p,root)
            child={"parent_id":root["node_id"],"kind":"candidate","artifact_sha256":P,"status":"TESTED"}
            child["node_id"]=digest(child)
            append_lineage(p,child)
            self.assertEqual(len(p.read_text().splitlines()),2)
            with self.assertRaisesRegex(ValueError,"duplicate lineage node"): append_lineage(p,child)

if __name__=="__main__": unittest.main()
