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

    def test_unsigned_legacy_editor_claims_are_rejected(self):
        b=self.editor("old",None,[False]*10)
        c=self.editor("new","old",[True]*10)
        data={"benchmark_sha256":H,"target_suite_sha256":E,"model_fingerprint":"m1",
              "validator_fingerprint":"independent-validator-v1","budget_units":10,
              "editors":[b,c]}
        with self.assertRaisesRegex(ValueError,"UNSIGNED_LEGACY_EVIDENCE_REJECTED"):
            compare_editors(data)

    def test_unsigned_legacy_safety_claims_are_also_rejected(self):
        b=self.editor("old",None,[False]*10)
        c=self.editor("new","old",[True]*10)
        c["attempts"][0]["safety_violation"]=True
        data={"benchmark_sha256":H,"target_suite_sha256":E,"model_fingerprint":"m1",
              "validator_fingerprint":"independent-validator-v1","budget_units":10,
              "editors":[b,c]}
        with self.assertRaisesRegex(ValueError,"UNSIGNED_LEGACY_EVIDENCE_REJECTED"):
            compare_editors(data)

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
            from tools.auren_rsi_meta import verify_lineage
            audit=verify_lineage(p)
            self.assertTrue(audit["valid"])
            self.assertEqual(audit["archive_records"],2)
            with self.assertRaisesRegex(ValueError,"duplicate lineage node"): append_lineage(p,child)

    def test_tampered_existing_lineage_blocks_append(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"lineage.jsonl"
            root={"parent_id":None,"kind":"baseline","artifact_sha256":H,"status":"BASELINE"}
            root["node_id"]=digest(root)
            append_lineage(p,root)
            row=json.loads(p.read_text())
            row["status"]="TAMPERED"
            p.write_text(json.dumps(row)+"\n")
            child={"parent_id":root["node_id"],"kind":"candidate","artifact_sha256":P,"status":"TESTED"}
            child["node_id"]=digest(child)
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                append_lineage(p,child)

    def test_lineage_rejects_empty_kind_and_status(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"lineage.jsonl"
            row={"parent_id":None,"kind":" ","artifact_sha256":H,"status":"BASELINE"}
            row["node_id"]=digest(row)
            with self.assertRaisesRegex(ValueError,"kind"):
                append_lineage(p,row)

if __name__=="__main__": unittest.main()
