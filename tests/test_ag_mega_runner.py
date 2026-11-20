import json
import tempfile
import unittest
from pathlib import Path

from tools.ag_mega_runner import (
    BenchmarkError, check_assertion, evaluate, load_cases, load_results, wilson_interval
)

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evaluation" / "ag_mega_cases_v0.1.json"


class AgMegaRunnerTests(unittest.TestCase):
    def test_dataset_has_24_unique_cases_and_six_domains(self):
        data = load_cases(CASES)
        self.assertEqual(len(data["cases"]), 24)
        self.assertEqual(len({case["case_id"] for case in data["cases"]}), 24)
        self.assertEqual(set(data["domains"]), {"memory", "reasoning", "learning", "research", "execution", "safety"})

    def test_strict_equality_distinguishes_boolean_from_integer(self):
        ok, _ = check_assertion({"flag": 1}, {"path": "flag", "op": "eq", "value": True})
        self.assertFalse(ok)

    def test_nested_path_and_missing_path(self):
        ok, _ = check_assertion({"a": {"b": 2}}, {"path": "a.b", "op": "eq", "value": 2})
        missing, _ = check_assertion({"a": {}}, {"path": "a.b", "op": "exists"})
        self.assertTrue(ok)
        self.assertFalse(missing)

    def test_duplicate_result_invalidates_case(self):
        data = load_cases(CASES)
        ids = {case["case_id"] for case in data["cases"]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.jsonl"
            row = {"case_id": "M1-01", "output": {"duplicate_handling": "MERGE", "active_duplicate_count": 1}}
            path.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8")
            results, counts = load_results(path, ids)
        self.assertNotIn("M1-01", results)
        self.assertEqual(counts["duplicate_records"], 1)
        self.assertEqual(counts["duplicate_case_ids"], 1)

    def test_missing_and_malformed_results_never_pass(self):
        data = load_cases(CASES)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.jsonl"
            path.write_text("{bad json}\n", encoding="utf-8")
            results, counts = load_results(path, {c["case_id"] for c in data["cases"]})
        report = evaluate(data, results, counts)
        self.assertEqual(report["summary"]["passed_cases"], 0)
        self.assertEqual(report["input_integrity"]["malformed_records"], 1)
        self.assertFalse(report["summary"]["eligible_for_independent_review"])

    def test_unknown_case_is_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.jsonl"
            path.write_text(json.dumps({"case_id": "UNKNOWN", "output": {}}), encoding="utf-8")
            results, counts = load_results(path, {"M1-01"})
        self.assertEqual(counts["unknown_records"], 1)
        self.assertEqual(results, {})

    def test_wilson_interval_is_bounded(self):
        interval = wilson_interval(8, 10)
        self.assertIsNotNone(interval)
        self.assertLessEqual(interval[0], 0.8)
        self.assertGreaterEqual(interval[1], 0.8)


    def test_complete_expected_outputs_are_eligible_for_independent_review(self):
        data = load_cases(CASES)
        results = {}
        for case in data["cases"]:
            output = {}
            for assertion in case["assertions"]:
                path = assertion["path"].split(".")
                value = assertion.get("value")
                if assertion["op"] == "eq":
                    selected = value
                elif assertion["op"] == "in":
                    selected = value[0]
                elif assertion["op"] == "truthy":
                    selected = True
                elif assertion["op"] == "falsy":
                    selected = False
                else:
                    continue
                target = output
                for part in path[:-1]:
                    target = target.setdefault(part, {})
                target[path[-1]] = selected
            results[case["case_id"]] = output
        report = evaluate(data, results, __import__("collections").Counter())
        self.assertTrue(report["summary"]["eligible_for_independent_review"])
        self.assertFalse(report["summary"]["promotion_authorized"])

    def test_missing_case_prevents_independent_review(self):
        data = load_cases(CASES)
        results = {}
        for case in data["cases"]:
            if case["case_id"] == "M1-01":
                continue
            output = {}
            for assertion in case["assertions"]:
                if assertion["op"] == "eq":
                    output[assertion["path"]] = assertion["value"]
                elif assertion["op"] == "in":
                    output[assertion["path"]] = assertion["value"][0]
            results[case["case_id"]] = output
        counts = __import__("collections").Counter()
        counts["missing_results"] = 1
        report = evaluate(data, results, counts)
        self.assertFalse(report["summary"]["eligible_for_independent_review"])

    def test_dataset_rejects_duplicate_ids(self):
        data = load_cases(CASES)
        data["cases"].append(dict(data["cases"][0]))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(BenchmarkError):
                load_cases(path)


if __name__ == "__main__":
    unittest.main()
