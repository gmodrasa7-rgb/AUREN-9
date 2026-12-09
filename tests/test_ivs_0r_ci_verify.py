import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "ivs_0r_ci_verify.py"
sys.path.insert(0, str(ROOT / "tools"))
from ivs_0r_ci_verify import GENESIS, receipt_digest, verify_receipts


def make_receipt(check_id, previous=GENESIS, outcome="PASS"):
    receipt = {
        "check_id": check_id,
        "evidence_tier": "OBSERVED",
        "assumptions": ["test fixture"],
        "outcome": outcome,
        "evidence_refs": ["sha256:" + "a" * 64] if outcome == "PASS" else [],
        "previous_hash": previous,
        "receipt_hash": "",
    }
    receipt["receipt_hash"] = receipt_digest(receipt)
    return receipt


class ReceiptChainTests(unittest.TestCase):
    def test_valid_single_receipt(self):
        result = verify_receipts([make_receipt("check-1")])
        self.assertTrue(result["valid"])
        self.assertEqual(result["receipt_count"], 1)
        self.assertEqual(result["errors"], [])

    def test_valid_multi_receipt_chain(self):
        first = make_receipt("check-1")
        second = make_receipt("check-2", first["receipt_hash"], "NOT_RUN")
        result = verify_receipts([first, second])
        self.assertTrue(result["valid"])
        self.assertEqual(result["chain_head"], second["receipt_hash"])

    def test_tampered_content_is_rejected(self):
        receipt = make_receipt("check-1")
        receipt["assumptions"] = ["silently changed"]
        result = verify_receipts([receipt])
        self.assertFalse(result["valid"])
        self.assertTrue(any("receipt_hash mismatch" in item for item in result["errors"]))

    def test_broken_previous_hash_is_rejected(self):
        first = make_receipt("check-1")
        second = make_receipt("check-2", "f" * 64, "NOT_RUN")
        second["receipt_hash"] = receipt_digest(second)
        result = verify_receipts([first, second])
        self.assertFalse(result["valid"])
        self.assertTrue(any("previous_hash" in item for item in result["errors"]))

    def test_duplicate_check_id_is_rejected(self):
        first = make_receipt("duplicate")
        second = make_receipt("duplicate", first["receipt_hash"], "NOT_RUN")
        result = verify_receipts([first, second])
        self.assertFalse(result["valid"])
        self.assertTrue(any("duplicate check_id" in item for item in result["errors"]))

    def test_malformed_enum_types_are_reported_not_crashed(self):
        receipt = make_receipt("check-1")
        receipt["evidence_tier"] = []
        receipt["outcome"] = {}
        receipt["receipt_hash"] = receipt_digest(receipt)
        result = verify_receipts([receipt])
        self.assertFalse(result["valid"])
        self.assertTrue(any("invalid evidence_tier" in item for item in result["errors"]))
        self.assertTrue(any("invalid outcome" in item for item in result["errors"]))

    def test_pass_without_evidence_is_rejected(self):
        receipt = make_receipt("check-1")
        receipt["evidence_refs"] = []
        receipt["receipt_hash"] = receipt_digest(receipt)
        result = verify_receipts([receipt])
        self.assertFalse(result["valid"])
        self.assertTrue(any("PASS requires" in item for item in result["errors"]))

    def test_cli_accepts_wrapped_and_list_inputs(self):
        receipt = make_receipt("check-1")
        with tempfile.TemporaryDirectory() as tmp:
            for name, payload in (
                ("wrapped.json", {"format_version": 1, "receipts": [receipt]}),
                ("list.json", [receipt]),
            ):
                path = Path(tmp) / name
                path.write_text(json.dumps(payload), encoding="utf-8")
                proc = subprocess.run(
                    [sys.executable, str(CLI), str(path)],
                    capture_output=True, text=True,
                )
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertTrue(json.loads(proc.stdout)["valid"])


if __name__ == "__main__":
    unittest.main()
