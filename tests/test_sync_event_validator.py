import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from validate_sync_event import load_json, validate

SCHEMA = load_json(ROOT / "schemas" / "sync_event.schema.json")
FIXTURE = load_json(ROOT / "tests" / "fixtures" / "sync_event.valid.json")


class SyncEventValidatorTests(unittest.TestCase):
    def errors(self, event):
        return validate(event, SCHEMA)

    def test_committed_valid_fixture_passes(self):
        self.assertEqual(self.errors(FIXTURE), [])

    def test_missing_required_field_fails(self):
        event = copy.deepcopy(FIXTURE)
        del event["event_id"]
        self.assertTrue(any("event_id" in e for e in self.errors(event)))

    def test_unknown_top_level_property_fails(self):
        event = copy.deepcopy(FIXTURE)
        event["unreviewed_field"] = "x"
        self.assertTrue(any("additional property" in e for e in self.errors(event)))

    def test_invalid_uuid_fails(self):
        event = copy.deepcopy(FIXTURE)
        event["event_id"] = "not-a-uuid"
        self.assertTrue(any("UUID" in e for e in self.errors(event)))

    def test_timezone_naive_datetime_fails(self):
        event = copy.deepcopy(FIXTURE)
        event["occurred_at"] = "2026-11-17T10:00:00"
        self.assertTrue(any("timezone" in e for e in self.errors(event)))

    def test_invalid_commit_sha_fails(self):
        event = copy.deepcopy(FIXTURE)
        event["commit_sha"] = "abc"
        self.assertTrue(any("pattern" in e for e in self.errors(event)))

    def test_verified_without_validation_fails(self):
        event = copy.deepcopy(FIXTURE)
        del event["validation"]
        self.assertTrue(any("validation" in e for e in self.errors(event)))

    def test_verified_with_failed_validation_fails(self):
        event = copy.deepcopy(FIXTURE)
        event["validation"]["status"] = "FAIL"
        self.assertTrue(any("PASS" in e for e in self.errors(event)))

    def test_duplicate_dependency_reference_fails(self):
        event = copy.deepcopy(FIXTURE)
        event["dependency_refs"] = ["same", "same"]
        self.assertTrue(any("unique" in e for e in self.errors(event)))

    def test_nested_unknown_property_fails(self):
        event = copy.deepcopy(FIXTURE)
        event["actor"]["unexpected"] = True
        self.assertTrue(any("actor.unexpected" in e for e in self.errors(event)))

    def test_boolean_is_not_accepted_as_integer(self):
        self.assertFalse(validate(True, {"type": "integer"}))

    def test_invalid_nested_source_reference_fails(self):
        event = copy.deepcopy(FIXTURE)
        event["source_ref"] = [{"kind": "UNKNOWN", "uri_or_id": "x"}]
        self.assertTrue(self.errors(event))


if __name__ == "__main__":
    unittest.main()
