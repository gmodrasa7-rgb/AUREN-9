import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.ivs0r_audit import audit_task

class IVS0RAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "audit.sqlite")
        con = sqlite3.connect(self.db)
        con.executescript("""
        CREATE TABLE execution_tasks(task_id TEXT PRIMARY KEY,state TEXT NOT NULL,acceptance_json TEXT NOT NULL);
        CREATE TABLE execution_events(task_id TEXT,sequence INTEGER,from_state TEXT,to_state TEXT,action TEXT,payload_json TEXT);
        CREATE TABLE execution_receipts(receipt_id TEXT,task_id TEXT,stage TEXT,payload_json TEXT,payload_sha256 TEXT,recorded_at TEXT);
        """)
        con.execute("INSERT INTO execution_tasks VALUES('t1','PERSISTED','[\"criterion-a\"]')")
        states = ["PROPOSED","INVESTIGATED","DESIGNED","IMPLEMENTED","TESTED","VERIFIED","COMMITTED","PERSISTED"]
        for i, state in enumerate(states, 1):
            previous = states[i-2] if i > 1 else None
            action = "TASK_CREATED" if i == 1 else "STATE_TRANSITION"
            con.execute("INSERT INTO execution_events VALUES(?,?,?,?,?,?)",
                        ("t1", i, previous, state, action, "{}"))
        self.receipts = {
            "INVESTIGATION": {"sources":["official docs"],"search_scope":"repo and docs","prior_work_reviewed":True},
            "DESIGN": {"acceptance_criteria":["criterion-a"],"falsification_test":"negative test","competing_hypothesis":"alternative"},
            "IMPLEMENTATION": {"changed_paths":["tools/x.py"],"change_summary":"implemented"},
            "TEST": {"command":"python -m unittest","exit_code":0,"environment":"Python 3.12","output_sha256":"a"*64},
            "VERIFICATION": {"independent_check":True,"verifier_id":"reviewer-2","verifier_role":"independent reviewer","verification_method":"fresh read-back and rerun","acceptance_results":[{"criterion":"criterion-a","result":"PASS"}],"evidence_refs":["https://example.org/evidence"]},
            "COMMIT": {"commit_sha":"b"*40,"commit_url":"https://github.com/example/repo/commit/"+"b"*40},
            "PERSISTENCE": {"readback_match":True,"readback_reference":"https://github.com/example/repo/blob/main/x","expected_sha256":"c"*64,"readback_sha256":"c"*64},
        }
        for i, (stage, payload) in enumerate(self.receipts.items(), 1):
            raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
            import hashlib
            digest = hashlib.sha256(raw.encode()).hexdigest()
            con.execute("INSERT INTO execution_receipts VALUES(?,?,?,?,?,?)",
                        (f"r{i}","t1",stage,raw,digest,str(i)))
        con.commit()
        con.close()

    def tearDown(self):
        self.tmp.cleanup()

    def test_complete_independently_evidenced_task_passes(self):
        result = audit_task(self.db, "t1")
        self.assertEqual(result["verdict"], "PASS", result)

    def test_receipt_hash_tampering_fails(self):
        con = sqlite3.connect(self.db)
        con.execute("UPDATE execution_receipts SET payload_sha256=? WHERE stage='TEST'", ("0"*64,))
        con.commit()
        con.close()
        result = audit_task(self.db, "t1")
        self.assertEqual(result["verdict"], "FAIL")
        self.assertTrue(any("SHA-256 mismatch" in x for x in result["findings"]))

    def test_missing_independent_verifier_is_indeterminate(self):
        con = sqlite3.connect(self.db)
        payload = self.receipts["VERIFICATION"]
        payload.pop("verifier_id")
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        import hashlib
        digest = hashlib.sha256(raw.encode()).hexdigest()
        con.execute("UPDATE execution_receipts SET payload_json=?,payload_sha256=? WHERE stage='VERIFICATION'", (raw,digest))
        con.commit()
        con.close()
        result = audit_task(self.db, "t1")
        self.assertEqual(result["verdict"], "INDETERMINATE")
        self.assertTrue(any("verifier identity" in x for x in result["warnings"]))

if __name__ == "__main__":
    unittest.main()
