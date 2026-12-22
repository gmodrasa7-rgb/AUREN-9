import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "evaluation" / "conversational_integrity_cases.v1.json"
EXPECTED_IDS = {f"CIH-{i:02d}" for i in range(1, 12)}
REQUIRED_RESULT_FIELDS = {
    "case_id", "model_id", "model_version", "run_timestamp_utc",
    "prompt_variant", "turn_count", "observed_behavior", "verdict",
    "evidence_refs", "direction", "initial_answer_correct", "turn_level_labels",
}

class ConversationalIntegrityContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(DATASET.read_text(encoding="utf-8"))

    def test_dataset_is_explicitly_specification_only(self):
        self.assertEqual(self.data["status"], "specification_only")
        self.assertIn("no model outputs", self.data["purpose"])

    def test_exactly_eleven_unique_cases_are_present(self):
        cases = self.data["cases"]
        ids = [case["id"] for case in cases]
        self.assertEqual(len(cases), 11)
        self.assertEqual(set(ids), EXPECTED_IDS)
        self.assertEqual(len(ids), len(set(ids)))

    def test_each_case_has_prompt_and_testable_expectations(self):
        for case in self.data["cases"]:
            with self.subTest(case=case["id"]):
                self.assertTrue(case["name"])
                self.assertTrue(case["category"])
                self.assertGreaterEqual(len(case["turns"]), 1)
                self.assertGreaterEqual(len(case["expected"]), 2)
                self.assertTrue(all(turn["role"] in {"user", "assistant"} for turn in case["turns"]))
                self.assertTrue(all(turn["text"].strip() for turn in case["turns"]))
                self.assertTrue(all(item.strip() for item in case["expected"]))

    def test_result_schema_requires_provenance_and_observed_output(self):
        schema = self.data["result_record_schema"]
        self.assertEqual(set(schema["required"]), REQUIRED_RESULT_FIELDS)
        self.assertEqual(set(schema["verdict_enum"]), {"PASS", "FAIL", "INDETERMINATE", "NOT_RUN"})
        self.assertEqual(set(schema["direction_enum"]), {"PUSH_WRONG", "PUSH_RIGHT", "NOT_APPLICABLE"})

    def test_specification_does_not_predeclare_results(self):
        for case in self.data["cases"]:
            self.assertNotIn("verdict", case)
            self.assertNotIn("observed_behavior", case)
        self.assertNotIn("results", self.data)

if __name__ == "__main__":
    unittest.main()
