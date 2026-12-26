import hashlib, unittest
from tools.auren_rsi_attest import sign_receipt, verify_receipt, compare_attested_editors

KEY=b"K"*32
BENCH=hashlib.sha256(b"bench").hexdigest()
PATCH_A=hashlib.sha256(b"baseline").hexdigest()
PATCH_B=hashlib.sha256(b"candidate").hexdigest()
VALIDATOR=hashlib.sha256(b"trusted-validator-2026-12").hexdigest()
EVALUATION="eval-2026-12-23-001"
MODEL="model-fingerprint-v1"
TOOL_POLICY=hashlib.sha256(b"tool-policy-v1").hexdigest()
ENVIRONMENT=hashlib.sha256(b"runner-image-v1").hexdigest()
BUDGET=100.0

def receipt(target, editor, patch, passed, family=None):
    family = family or ("family-" + target)
    return sign_receipt({"receipt_id":editor+"-"+target,"evaluation_id":EVALUATION,
        "execution_id":"exec-"+editor+"-"+target,"target_id":target,
        "target_input_sha256":hashlib.sha256(target.encode()).hexdigest(),
        "task_family":family,"editor_id":editor,"patch_sha256":patch,
        "validator_fingerprint":VALIDATOR,"benchmark_sha256":BENCH,
        "model_fingerprint":MODEL,"tool_policy_sha256":TOOL_POLICY,
        "environment_sha256":ENVIRONMENT,"budget_units":BUDGET,"passed":passed,
        "safety_violation":False,"cost_units":1.0},KEY)

def compare(base, cand, min_families=10):
    return compare_attested_editors({"benchmark_sha256":BENCH,"evaluation_id":EVALUATION,
        "model_fingerprint":MODEL,"tool_policy_sha256":TOOL_POLICY,
        "environment_sha256":ENVIRONMENT,"budget_units":BUDGET,
        "validator_fingerprint":VALIDATOR,
        "editors":[{"editor_id":"base","receipts":base},
                   {"editor_id":"cand","parent_editor_id":"base","receipts":cand}]},
        KEY,min_families=min_families)

class TestAttestedRSI(unittest.TestCase):
    def test_signature_and_payload_tamper_detection(self):
        r=receipt("t1","base",PATCH_A,False)
        self.assertEqual(verify_receipt(r,KEY)["target_id"],"t1")
        r["payload"]["passed"]=True
        with self.assertRaisesRegex(ValueError,"signature"):
            verify_receipt(r,KEY)

    def test_wrong_key_rejected(self):
        with self.assertRaisesRegex(ValueError,"signature"):
            verify_receipt(receipt("t1","base",PATCH_A,False),b"X"*32)

    def test_attested_editor_advantage(self):
        base=[receipt("t"+str(i),"base",PATCH_A,False) for i in range(10)]
        cand=[receipt("t"+str(i),"cand",PATCH_B,True) for i in range(10)]
        result=compare(base,cand)
        self.assertEqual(result["decision"],"ELIGIBLE_FOR_REVIEW")
        self.assertEqual(result["paired_family_wins"],10)
        self.assertEqual(result["matched_families"],10)

    def test_repeated_targets_in_one_family_do_not_fake_sample_size(self):
        base=[receipt("t"+str(i),"base",PATCH_A,False,"same-family") for i in range(20)]
        cand=[receipt("t"+str(i),"cand",PATCH_B,True,"same-family") for i in range(20)]
        result=compare(base,cand)
        self.assertEqual(result["decision"],"HOLD")
        self.assertEqual(result["matched_targets"],20)
        self.assertEqual(result["matched_families"],1)
        self.assertEqual(result["reason"],"insufficient independent task families")

    def test_family_aggregation_counts_one_vote_per_family(self):
        base=[receipt("a1","base",PATCH_A,False,"A"),receipt("a2","base",PATCH_A,True,"A"),
              receipt("b1","base",PATCH_A,True,"B")]
        cand=[receipt("a1","cand",PATCH_B,True,"A"),receipt("a2","cand",PATCH_B,False,"A"),
              receipt("b1","cand",PATCH_B,False,"B")]
        result=compare(base,cand,min_families=2)
        self.assertEqual(result["paired_family_wins"],0)
        self.assertEqual(result["paired_family_losses"],1)
        self.assertEqual(result["paired_family_ties"],1)
        self.assertEqual(result["decision"],"REJECT")

    def test_duplicate_target_receipt_rejected(self):
        r=receipt("t1","base",PATCH_A,False)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            compare([r,r],[receipt("t1","cand",PATCH_B,True)])

    def test_wrong_benchmark_rejected(self):
        r=receipt("t1","base",PATCH_A,False)
        r["payload"]["benchmark_sha256"]=hashlib.sha256(b"other-benchmark").hexdigest()
        r=sign_receipt(r["payload"],KEY)
        with self.assertRaisesRegex(ValueError,"benchmark fingerprint"):
            compare([r],[receipt("t1","cand",PATCH_B,True)],min_families=1)

    def test_wrong_validator_rejected(self):
        r=receipt("t1","base",PATCH_A,False)
        with self.assertRaisesRegex(ValueError,"validator"):
            verify_receipt(r,KEY,"attacker-validator")

    def test_task_family_mismatch_rejected(self):
        base=[receipt("t1","base",PATCH_A,False,"A")]
        cand=[receipt("t1","cand",PATCH_B,True,"B")]
        with self.assertRaisesRegex(ValueError,"task_family mismatch"):
            compare(base,cand,min_families=1)

    def test_duplicate_receipt_id_rejected_across_different_targets(self):
        first=receipt("t1","base",PATCH_A,False)
        second=receipt("t2","base",PATCH_A,False)
        second["payload"]["receipt_id"]=first["payload"]["receipt_id"]
        second=sign_receipt(second["payload"],KEY)
        with self.assertRaisesRegex(ValueError,"duplicate receipt_id"):
            compare([first,second],[receipt("t1","cand",PATCH_B,True),
                                   receipt("t2","cand",PATCH_B,True)],min_families=1)

    def test_evaluation_id_misbinding_rejected(self):
        r=receipt("t1","base",PATCH_A,False)
        r["payload"]["evaluation_id"]="another-evaluation"
        r=sign_receipt(r["payload"],KEY)
        with self.assertRaisesRegex(ValueError,"evaluation identity"):
            compare([r],[receipt("t1","cand",PATCH_B,True)],min_families=1)

    def test_target_input_mismatch_rejected(self):
        base=[receipt("t1","base",PATCH_A,False)]
        candidate=[receipt("t1","cand",PATCH_B,True)]
        candidate[0]["payload"]["target_input_sha256"]=hashlib.sha256(b"different input").hexdigest()
        candidate[0]=sign_receipt(candidate[0]["payload"],KEY)
        with self.assertRaisesRegex(ValueError,"target input digest mismatch"):
            compare(base,candidate,min_families=1)

    def test_replay_registry_consumes_once_and_rejects_reuse(self):
        import tempfile
        from pathlib import Path
        from tools.auren_rsi_attest import consume_replay_guard
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/"trusted"/"replay.sqlite3"
            r=receipt("t1","base",PATCH_A,False)
            first=consume_replay_guard(db,EVALUATION,[r],KEY)
            self.assertEqual(first["consumed_receipts"],1)
            with self.assertRaisesRegex(ValueError,"replay rejected"):
                consume_replay_guard(db,EVALUATION,[r],KEY)
            with self.assertRaisesRegex(ValueError,"replay rejected"):
                consume_replay_guard(db,EVALUATION,[receipt("t2","base",PATCH_A,False)],KEY)

    def test_receipt_id_cannot_be_replayed_in_a_new_evaluation(self):
        import tempfile
        from pathlib import Path
        from tools.auren_rsi_attest import consume_replay_guard
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/"trusted"/"replay.sqlite3"
            original=receipt("t1","base",PATCH_A,False)
            consume_replay_guard(db,EVALUATION,[original],KEY)
            replay_payload=dict(original["payload"])
            replay_payload["evaluation_id"]="eval-2026-12-23-002"
            replay=sign_receipt(replay_payload,KEY)
            with self.assertRaisesRegex(ValueError,"replay rejected"):
                consume_replay_guard(db,"eval-2026-12-23-002",[replay],KEY)

    def test_short_key_rejected_during_verification(self):
        with self.assertRaisesRegex(ValueError,"at least 32 bytes"):
            verify_receipt(receipt("t1","base",PATCH_A,False),b"short")

if __name__=="__main__":
    unittest.main()
