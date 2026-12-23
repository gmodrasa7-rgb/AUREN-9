import hashlib, unittest
from tools.auren_rsi_attest import sign_receipt, verify_receipt, compare_attested_editors

KEY=b"K"*32
BENCH=hashlib.sha256(b"bench").hexdigest()
PATCH_A=hashlib.sha256(b"baseline").hexdigest()
PATCH_B=hashlib.sha256(b"candidate").hexdigest()
VALIDATOR="trusted-validator-2026-12"

def receipt(target, editor, patch, passed, family=None):
    family = family or ("family-" + target)
    return sign_receipt({"receipt_id":editor+"-"+target,"target_id":target,
        "task_family":family,"editor_id":editor,"patch_sha256":patch,
        "validator_fingerprint":VALIDATOR,"benchmark_sha256":BENCH,"passed":passed,
        "safety_violation":False,"cost_units":1.0},KEY)

def compare(base, cand, min_families=10):
    return compare_attested_editors({"benchmark_sha256":BENCH,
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

    def test_short_key_rejected_during_verification(self):
        with self.assertRaisesRegex(ValueError,"at least 32 bytes"):
            verify_receipt(receipt("t1","base",PATCH_A,False),b"short")

if __name__=="__main__":
    unittest.main()
