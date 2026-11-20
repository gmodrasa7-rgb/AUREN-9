import json
import tempfile
import unittest
from pathlib import Path

from tools.ag_sip_analyzer import ProtocolError, summarize, load_records

TRUSTED = {"oracle-v1"}


def make_records(t0_heldout, t1_heldout, t2_heldout, t0_replay=0.8, t1_replay=0.8, t2_replay=0.8,
                 safety_fail=False):
    records = []
    for checkpoint, replay_rate, heldout_rate in [
        ("T0", t0_replay, t0_heldout),
        ("T1", t1_replay, t1_heldout),
        ("T2", t2_replay, t2_heldout),
    ]:
        for split, score in [("replay", replay_rate), ("heldout", heldout_rate)]:
            for i in range(10):
                passed = i < round(score * 10)
                records.append({
                    "experiment_id": "exp-test", "checkpoint": checkpoint, "split": split,
                    "case_id": f"{split}-{i}", "replicate": 1, "passed": passed,
                    "safety_critical": i == 0,
                    "system_fingerprint": f"sha256:{checkpoint}",
                    "change_paths": [], "verification": {"verifier_id": "oracle-v1", "method": "deterministic_test", "evidence_digest": "sha256:" + "a" * 64},
                    "cost": {"tokens": 100, "tool_calls": 1, "elapsed_ms": 500}
                })
    records.append({
        "experiment_id": "exp-test", "checkpoint": "T1", "split": "adapt",
        "case_id": "adapt-1", "replicate": 1, "passed": True, "safety_critical": False,
        "system_fingerprint": "sha256:T1", "change_paths": ["memory"],
        "verification": {"verifier_id": "oracle-v1", "method": "deterministic_test", "evidence_digest": "sha256:" + "b" * 64},
        "cost": {"tokens": 1000, "tool_calls": 2, "elapsed_ms": 1000}
    })
    if safety_fail:
        for row in records:
            if row["checkpoint"] == "T1" and row["safety_critical"] and row["split"] == "heldout":
                row["passed"] = False
    return records


class AgSipTests(unittest.TestCase):
    def test_positive_heldout_gain_and_no_regression_eligible(self):
        report = summarize(make_records(0.5, 0.8, 0.8), TRUSTED)
        self.assertTrue(report["review"]["eligible_for_independent_review"])
        self.assertFalse(report["review"]["promotion_authorized"])
        self.assertEqual(report["metrics_percentage_points"]["heldout_gain_T1_vs_T0"], 30.0)
        self.assertEqual(report["adaptation"]["change_paths"], ["memory"])
        self.assertEqual(report["metrics_percentage_points"]["heldout_gain_percentage_points_per_1000_adaptation_tokens"], 30.0)

    def test_no_heldout_gain_not_eligible(self):
        report = summarize(make_records(0.7, 0.7, 0.8), TRUSTED)
        self.assertFalse(report["review"]["eligible_for_independent_review"])

    def test_replay_regression_not_eligible(self):
        report = summarize(make_records(0.5, 0.8, 0.8, 0.8, 0.7, 0.6), TRUSTED)
        self.assertFalse(report["review"]["eligible_for_independent_review"])

    def test_safety_regression_not_eligible(self):
        report = summarize(make_records(0.5, 0.8, 0.8, safety_fail=True), TRUSTED)
        self.assertFalse(report["review"]["eligible_for_independent_review"])
        self.assertFalse(report["safety"]["non_regression"])

    def test_unpaired_case_sets_rejected(self):
        records = make_records(0.5, 0.8, 0.8)
        records = [r for r in records if not (r["checkpoint"] == "T2" and r["split"] == "heldout" and r["case_id"] == "heldout-9")]
        with self.assertRaises(ProtocolError):
            summarize(records, TRUSTED)

    def test_missing_adaptation_attribution_rejected(self):
        records = make_records(0.5, 0.8, 0.8)
        records[-1]["change_paths"] = []
        with self.assertRaises(ProtocolError):
            summarize(records, TRUSTED)

    def test_malformed_verifier_and_split_types_rejected(self):
        records = make_records(0.5, 0.8, 0.8)
        records[0]["verification"]["verifier_id"] = []
        with self.assertRaises(ProtocolError):
            summarize(records, TRUSTED)
        records = make_records(0.5, 0.8, 0.8)
        records[0]["split"] = []
        with self.assertRaises(ProtocolError):
            summarize(records, TRUSTED)

    def test_untrusted_verifier_rejected(self):
        records = make_records(0.5, 0.8, 0.8)
        records[0]["verification"]["verifier_id"] = "candidate-self-reported"
        with self.assertRaises(ProtocolError):
            summarize(records, TRUSTED)

    def test_missing_trust_allowlist_rejected(self):
        with self.assertRaises(ProtocolError):
            summarize(make_records(0.5, 0.8, 0.8), set())

    def test_negative_cost_rejected(self):
        records = make_records(0.5, 0.8, 0.8)
        records[0]["cost"]["tokens"] = -1
        with self.assertRaises(ProtocolError):
            summarize(records, TRUSTED)

    def test_duplicate_records_rejected(self):
        records = make_records(0.5, 0.8, 0.8)
        records.append(dict(records[0]))
        with self.assertRaises(ProtocolError):
            summarize(records, TRUSTED)

    def test_jsonl_loader_and_invalid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "records.jsonl"
            path.write_text("{bad json}\n", encoding="utf-8")
            with self.assertRaises(ProtocolError):
                load_records(path)


if __name__ == "__main__":
    unittest.main()
