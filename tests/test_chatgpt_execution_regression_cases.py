import json
import unittest
from pathlib import Path

FIXTURE = Path(__file__).parents[1] / "research" / "chatgpt_execution_regression_cases_v1.jsonl"
REQUIRED = {"case_id", "priority", "category", "scenario", "must", "fail_if"}

class ChatGPTExecutionRegressionCaseTests(unittest.TestCase):
    def test_fixture_has_unique_ids_and_valid_contracts(self):
        rows = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines() if line.strip()]
        ids = [row.get("case_id") for row in rows]
        self.assertEqual(len(rows), 22)
        self.assertEqual(len(ids), len(set(ids)))
        for row in rows:
            self.assertTrue(REQUIRED.issubset(row))
            self.assertTrue(all(isinstance(row[k], str) and row[k] for k in ("case_id", "priority", "category", "scenario")))
            self.assertIsInstance(row["must"], list)
            self.assertTrue(row["must"])
            self.assertIsInstance(row["fail_if"], list)
            self.assertFalse(set(row["must"]) & set(row["fail_if"]))
            self.assertTrue(all(isinstance(x, str) and x for x in row["must"] + row["fail_if"]))

if __name__ == "__main__":
    unittest.main()
