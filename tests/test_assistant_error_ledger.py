"""Regression validation for the sanitized assistant-error ledger."""
from __future__ import annotations

import json
import re
import unittest
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "research" / "assistant-errors" / "ledger.jsonl"
REQUIRED_FIELDS = {
    "id", "date", "type", "title", "evidence_level", "status", "summary",
    "expected", "impact", "unknowns", "correction", "regression",
    "recurrence_group", "confidence", "severity", "first_failure_point",
    "observed_behavior", "task_context",
}
CONFIDENCE = {"CONFIRMED", "CONFIRMED_BEHAVIOR_ONLY", "PROVISIONAL", "UNRESOLVED", "REFUTED"}
SEVERITY = {f"S{i}" for i in range(5)}
STATUS = {
    "OPEN", "INVESTIGATING", "FIXED_UNVERIFIED", "VERIFIED",
    "WONT_FIX_WITH_REASON",
}


def load_ledger():
    rows = []
    for line_number, line in enumerate(LEDGER.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise AssertionError(f"invalid JSON at line {line_number}: {exc}") from exc
        if not isinstance(row, dict):
            raise AssertionError(f"line {line_number} must contain a JSON object")
        rows.append((line_number, row))
    return rows


class AssistantErrorLedgerTests(unittest.TestCase):
    def test_ledger_is_nonempty_and_ids_are_unique(self):
        rows = load_ledger()
        self.assertTrue(rows)
        ids = [row.get("id") for _, row in rows]
        self.assertTrue(all(isinstance(value, str) and value for value in ids))
        self.assertEqual(len(ids), len(set(ids)))

    def test_each_record_has_required_fields_and_valid_types(self):
        for line_number, row in load_ledger():
            missing = REQUIRED_FIELDS - row.keys()
            self.assertFalse(missing, f"line {line_number}: missing {sorted(missing)}")
            for field in (
                "id", "title", "evidence_level", "status", "summary", "expected",
                "impact", "correction", "regression", "recurrence_group",
                "first_failure_point", "observed_behavior", "task_context",
            ):
                self.assertIsInstance(row[field], str, f"line {line_number}: {field}")
                self.assertTrue(row[field].strip(), f"line {line_number}: empty {field}")
            self.assertIsInstance(row["type"], list)
            self.assertTrue(row["type"])
            self.assertTrue(all(isinstance(value, str) and value for value in row["type"]))
            self.assertIsInstance(row["unknowns"], list)
            self.assertTrue(all(isinstance(value, str) for value in row["unknowns"]))

    def test_dates_confidence_severity_and_status_are_valid(self):
        for line_number, row in load_ledger():
            try:
                date.fromisoformat(row["date"])
            except (TypeError, ValueError) as exc:
                self.fail(f"line {line_number}: invalid ISO date: {exc}")
            self.assertIn(row["confidence"], CONFIDENCE, f"line {line_number}")
            self.assertIn(row["severity"], SEVERITY, f"line {line_number}")
            self.assertIn(row["status"], STATUS, f"line {line_number}")

    def test_identifiers_follow_stable_case_id_format(self):
        for line_number, row in load_ledger():
            self.assertRegex(
                row["id"],
                re.compile(r"^AE-\d{4}-\d{2}-\d{2}-\d{3}$"),
                f"line {line_number}",
            )


if __name__ == "__main__":
    unittest.main()
