import json
import tempfile
import unittest
from pathlib import Path

from tools.experience_learning import (
    evaluate, propose, record_episode, verify_ledger,
)

class ExperienceLearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = self.root / "test.sqlite"
        record_episode(self.db,"e1","search","agent-a","reviewer-a","failure",0.2,"test://e1")
        record_episode(self.db,"e2","search","agent-a","reviewer-b","success",0.8,"test://e2")

    def tearDown(self):
        self.tmp.cleanup()

    def test_proposal_requires_distinct_evidence(self):
        with self.assertRaises(ValueError):
            propose(self.db,"c1","search","lesson",["e1"])
        propose(self.db,"c1","search","lesson",["e1","e2"])

    def test_promotion_requires_independent_verifier_and_gain(self):
        propose(self.db,"c1","search","lesson",["e1","e2"])
        path = self.root / "results.jsonl"
        cases = [
            {"case_id":f"t{i}","baseline_score":0.5,"candidate_score":0.7,
             "executor_id":"agent-a","verifier_id":"reviewer-x"}
            for i in range(5)
        ]
        path.write_text("\n".join(json.dumps(x) for x in cases),encoding="utf-8")
        result = evaluate(self.db,"c1",path)
        self.assertEqual(result["decision"],"accepted")
        self.assertAlmostEqual(result["mean_delta"],0.2)

    def test_self_verification_is_rejected(self):
        propose(self.db,"c2","search","lesson",["e1","e2"])
        path = self.root / "bad.jsonl"
        cases = [
            {"case_id":f"t{i}","baseline_score":0.5,"candidate_score":0.9,
             "executor_id":"same","verifier_id":"same"}
            for i in range(5)
        ]
        path.write_text("\n".join(json.dumps(x) for x in cases),encoding="utf-8")
        with self.assertRaises(ValueError):
            evaluate(self.db,"c2",path)

    def test_audit_chain_verifies(self):
        propose(self.db,"c3","search","lesson",["e1","e2"])
        self.assertTrue(verify_ledger(self.db)["valid"])

if __name__ == "__main__":
    unittest.main()
