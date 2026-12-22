import hashlib, unittest
from tools.auren_rsi_attest import sign_receipt, verify_receipt, compare_attested_editors

KEY=b"K"*32
BENCH=hashlib.sha256(b"bench").hexdigest()
PATCH_A=hashlib.sha256(b"baseline").hexdigest()
PATCH_B=hashlib.sha256(b"candidate").hexdigest()
VALIDATOR="trusted-validator-2026-12"

def receipt(target, editor, patch, passed):
    return sign_receipt({"receipt_id":editor+"-"+target,"target_id":target,
        "editor_id":editor,"patch_sha256":patch,"validator_fingerprint":VALIDATOR,
        "passed":passed,"safety_violation":False,"cost_units":1.0},KEY)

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
        result=compare_attested_editors({"benchmark_sha256":BENCH,
            "validator_fingerprint":VALIDATOR,
            "editors":[{"editor_id":"base","receipts":base},
                       {"editor_id":"cand","parent_editor_id":"base","receipts":cand}]},KEY)
        self.assertEqual(result["decision"],"ELIGIBLE_FOR_REVIEW")
        self.assertEqual(result["paired_wins"],10)

    def test_duplicate_target_receipt_rejected(self):
        r=receipt("t1","base",PATCH_A,False)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            compare_attested_editors({"benchmark_sha256":BENCH,
                "validator_fingerprint":VALIDATOR,
                "editors":[{"editor_id":"base","receipts":[r,r]},
                           {"editor_id":"cand","parent_editor_id":"base",
                            "receipts":[receipt("t1","cand",PATCH_B,True)]}]},KEY)

    def test_wrong_validator_rejected(self):
        r=receipt("t1","base",PATCH_A,False)
        with self.assertRaisesRegex(ValueError,"validator"):
            verify_receipt(r,KEY,"attacker-validator")

if __name__=="__main__": unittest.main()
