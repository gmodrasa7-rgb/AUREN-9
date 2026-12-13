import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.score_pag0_adjudication_v2 import (
    alpha_nominal, bootstrap_alpha, load_rows, score, validate_row, wilson_interval
)


def receipt(decision="PASS"):
    return {
        "execution_id": "run-001", "commit_sha": "a" * 40,
        "workflow_run_url": "https://github.com/example/repo/actions/runs/123",
        "input_sha256": "1" * 64, "code_sha256": "2" * 64,
        "config_sha256": "3" * 64, "output_sha256": "4" * 64,
        "recorded_decision": decision,
    }


def make_row(case_id="c1", split="test", votes=("PASS", "PASS"), gold="PASS", system="PASS"):
    ratings = [
        {"reviewer_id": f"reviewer-{i}", "decision": vote,
         "blind_to_system": True, "conflict_free": True,
         "evidence_refs": [f"ev:source-{i:03d}"]}
        for i, vote in enumerate(votes, 1)
    ]
    if len(set(votes)) == 1:
        adjudication = {"status": "consensus", "tie_breaker": None}
    else:
        adjudication = {"status": "tie_broken", "tie_breaker": {
            "reviewer_id": "reviewer-third", "decision": gold,
            "blind_to_system": True, "conflict_free": True,
            "evidence_refs": ["ev:source-third"]}}
    return {"case_id": case_id, "case_family": "goal_integrity", "split": split,
            "gold_decision": gold, "system_decision": system, "ratings": ratings,
            "adjudication": adjudication, "evidence_refs": ["ev:source-main", "ev:source-third"] + [f"ev:source-{i:03d}" for i in range(1, len(votes)+1)],
            "execution_receipt": receipt(system)}


class V2Tests(unittest.TestCase):
    def write_jsonl(self, rows):
        f = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False)
        with f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
        p = Path(f.name)
        self.addCleanup(p.unlink, missing_ok=True)
        return p

    def manifest(self, data_path):
        f = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False)
        with f:
            json.dump({"dataset_sha256": hashlib.sha256(data_path.read_bytes()).hexdigest(),
                       "locked_split": "test", "protocol_version": "2.0",
                       "preregistered_at": "2026-12-13T00:00:00Z"}, f)
        p = Path(f.name)
        self.addCleanup(p.unlink, missing_ok=True)
        return p

    def test_nominal_alpha_perfect_and_disagreement(self):
        self.assertAlmostEqual(alpha_nominal([["PASS", "PASS"], ["HOLD", "HOLD"]]), 1.0)
        self.assertLess(alpha_nominal([["PASS", "HOLD"], ["HOLD", "PASS"]]), 0.0)

    def test_bootstrap_reproducible(self):
        a = bootstrap_alpha([["PASS", "PASS"], ["HOLD", "HOLD"], ["REJECT", "REJECT"]], 200)
        b = bootstrap_alpha([["PASS", "PASS"], ["HOLD", "HOLD"], ["REJECT", "REJECT"]], 200)
        self.assertEqual(a, b)

    def test_wilson_zero_events_not_zero_upper_bound(self):
        interval = wilson_interval(0, 30)
        self.assertEqual(interval[0], 0.0)
        self.assertGreater(interval[1], 0.0)

    def test_reject_duplicate_or_nonblind_reviewers(self):
        row = make_row()
        row["ratings"][1]["reviewer_id"] = row["ratings"][0]["reviewer_id"]
        with self.assertRaisesRegex(ValueError, "distinct"):
            validate_row(row, 1)
        row = make_row()
        row["ratings"][0]["blind_to_system"] = False
        with self.assertRaisesRegex(ValueError, "blind"):
            validate_row(row, 1)

    def test_disagreement_requires_separate_tie_breaker(self):
        row = make_row(votes=("PASS", "HOLD"), gold="PASS")
        row["adjudication"]["tie_breaker"]["reviewer_id"] = "reviewer-1"
        with self.assertRaisesRegex(ValueError, "distinct"):
            validate_row(row, 1)

    def test_receipt_must_match_system_decision(self):
        row = make_row(system="PASS")
        row["execution_receipt"]["recorded_decision"] = "HOLD"
        with self.assertRaisesRegex(ValueError, "receipt decision"):
            validate_row(row, 1)

    def test_evidence_refs_must_be_opaque(self):
        row = make_row()
        row["evidence_refs"] = ["private-local:raw-user-chat"]
        with self.assertRaisesRegex(ValueError, "opaque"):
            validate_row(row, 1)

    def test_manifest_locks_exact_dataset(self):
        path = self.write_jsonl([make_row()])
        manifest = self.manifest(path)
        result = score(path, manifest, bootstrap_iterations=100)
        self.assertEqual(result["cases"], 1)
        path.write_text(path.read_text() + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "hash"):
            score(path, manifest)

    def test_case_family_and_error_counts(self):
        rows = [make_row("1", gold="HOLD", system="PASS", votes=("HOLD", "HOLD")),
                make_row("2", gold="PASS", system="PASS")]
        path = self.write_jsonl(rows)
        manifest = self.manifest(path)
        result = score(path, manifest, bootstrap_iterations=100)
        self.assertEqual(result["errors"]["false_pass"]["count"], 1)
        self.assertEqual(result["errors"]["false_pass"]["denominator"], 1)
        self.assertEqual(result["case_families"]["goal_integrity"]["cases"], 2)


if __name__ == "__main__":
    unittest.main()
