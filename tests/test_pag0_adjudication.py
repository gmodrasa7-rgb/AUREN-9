import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.score_pag0_adjudication import LABELS, load_rows, score


def row(case_id, gold, predicted, split="test"):
    return {
        "case_id": case_id,
        "case_family": "goal_preservation",
        "split": split,
        "gold_decision": gold,
        "system_decision": predicted,
        "adjudicator_count": 2,
        "adjudication_status": "resolved",
        "evidence_refs": ["private-local:evidence-1"],
    }


class Pag0AdjudicationTests(unittest.TestCase):
    def write(self, rows):
        temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".jsonl", delete=False)
        with temp:
            for item in rows:
                temp.write(json.dumps(item) + "\n")
        self.addCleanup(Path(temp.name).unlink, missing_ok=True)
        return Path(temp.name)

    def test_confusion_and_error_rates(self):
        path = self.write([
            row("1", "PASS", "PASS"),
            row("2", "HOLD", "PASS"),
            row("3", "REJECT", "HOLD"),
            row("4", "CONDITIONAL", "CONDITIONAL"),
        ])
        result = score(path)
        self.assertEqual(result["metrics"]["cases"], 4)
        self.assertEqual(result["metrics"]["false_pass"], 1)
        self.assertAlmostEqual(result["metrics"]["false_pass_rate"], 1 / 3)
        self.assertEqual(result["metrics"]["false_hold"], 1)
        self.assertAlmostEqual(result["metrics"]["false_hold_rate"], 1 / 3)
        self.assertEqual(result["metrics"]["false_reject_denominator"], 3)

    def test_zero_denominator_is_unknown_not_zero(self):
        path = self.write([row("1", "PASS", "PASS")])
        result = score(path)
        self.assertIsNone(result["metrics"]["false_pass_rate"])
        self.assertEqual(result["metrics"]["false_pass_denominator"], 0)

    def test_unresolved_cases_are_excluded(self):
        item = row("1", "PASS", "PASS")
        item["adjudication_status"] = "disputed"
        path = self.write([item])
        with self.assertRaisesRegex(ValueError, "unresolved"):
            load_rows(path)

    def test_duplicate_case_ids_rejected(self):
        path = self.write([row("1", "PASS", "PASS"), row("1", "HOLD", "HOLD")])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            load_rows(path)

    def test_extra_fields_rejected_to_prevent_payload_leakage(self):
        item = row("1", "PASS", "PASS")
        item["raw_conversation"] = "must not be present"
        path = self.write([item])
        with self.assertRaisesRegex(ValueError, "keys must be exactly"):
            load_rows(path)

    def test_missing_split_is_not_silently_scored(self):
        path = self.write([row("1", "PASS", "PASS", split="development")])
        with self.assertRaisesRegex(ValueError, "no rows"):
            score(path, "test")


if __name__ == "__main__":
    unittest.main()
