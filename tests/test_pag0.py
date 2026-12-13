import unittest

from tools.auren_pag0 import CHECKS, expected_decision, validate_record


def make_record(statuses=None, decision=None, **extra):
    statuses = statuses or {}
    checks = {
        name: {
            "status": statuses.get(name, "YES"),
            "rationale": "reviewed against the task evidence",
            "evidence_refs": ["evidence:" + name] if statuses.get(name, "YES") == "YES" else [],
        }
        for name in CHECKS
    }
    record = {
        "pag_version": "PAG-0",
        "checks": checks,
        "baseline": {"metric": "error_rate", "value": 0.5, "sample_size": 20, "dataset_sha256": "a" * 64, "environment": "python-3.11"},
        "observed_result": {"metric": "error_rate", "value": 0.25, "sample_size": 20, "dataset_sha256": "a" * 64, "environment": "python-3.11"},
        "direction": "lower_is_better",
        "acceptance_criteria": ["locked criterion"],
        "outcome_evidence": ["result:pass"],
        "decision": decision or "PASS",
    }
    record.update(extra)
    return record


class Pag0Tests(unittest.TestCase):
    def test_all_evidence_required_for_pass(self):
        record = make_record()
        self.assertEqual(expected_decision(record), "PASS")
        self.assertEqual(validate_record(record, "IMPLEMENTATION"), "PASS")

    def test_unknown_measurement_is_conditional_not_pass(self):
        record = make_record({"measured_improvement": "UNKNOWN"}, "CONDITIONAL")
        record["baseline"] = None
        record["observed_result"] = None
        record["outcome_evidence"] = []
        record["bounded_investigation_only"] = True
        record["bounded_scope"] = "reversible_evaluation_harness"
        record["no_external_effects"] = True
        self.assertEqual(validate_record(record, "IMPLEMENTATION"), "CONDITIONAL")

    def test_incomparable_dataset_digest_is_conditional(self):
        record = make_record()
        record["observed_result"]["dataset_sha256"] = "b" * 64
        record["decision"] = "CONDITIONAL"
        self.assertEqual(validate_record(record, "INVESTIGATION"), "CONDITIONAL")

    def test_numeric_no_improvement_is_rejected(self):
        record = make_record()
        record["observed_result"]["value"] = 0.5
        record["decision"] = "REJECT"
        self.assertEqual(validate_record(record, "INVESTIGATION"), "REJECT")

    def test_unknown_prior_work_forces_hold(self):
        record = make_record({"prior_work_recovery": "UNKNOWN"}, "HOLD")
        self.assertEqual(validate_record(record, "INVESTIGATION"), "HOLD")
        with self.assertRaisesRegex(ValueError, "blocks progression"):
            validate_record(record, "DESIGN")

    def test_unknown_purpose_forces_hold(self):
        record = make_record({"purpose_contribution": "UNKNOWN"}, "HOLD")
        self.assertEqual(validate_record(record, "INVESTIGATION"), "HOLD")

    def test_measured_no_improvement_forces_reject(self):
        record = make_record({"measured_improvement": "NO"}, "REJECT")
        self.assertEqual(validate_record(record, "INVESTIGATION"), "REJECT")

    def test_purpose_mismatch_forces_reject(self):
        record = make_record({"purpose_contribution": "NO"}, "REJECT")
        self.assertEqual(validate_record(record, "INVESTIGATION"), "REJECT")

    def test_silent_unknown_cannot_be_marked_yes_without_evidence(self):
        record = make_record()
        record["checks"]["unknown_preservation"]["evidence_refs"] = []
        with self.assertRaisesRegex(ValueError, "YES requires"):
            validate_record(record, "INVESTIGATION")

    def test_decision_cannot_override_evidence(self):
        record = make_record({"measured_improvement": "UNKNOWN"}, "PASS")
        with self.assertRaisesRegex(ValueError, "decision mismatch"):
            validate_record(record, "INVESTIGATION")

    def test_conditional_requires_bounded_scope_before_design(self):
        record = make_record({"measured_improvement": "UNKNOWN"}, "CONDITIONAL")
        with self.assertRaisesRegex(ValueError, "bounded investigation"):
            validate_record(record, "DESIGN")

    def test_conditional_cannot_implement_non_harness_change(self):
        record = make_record(
            {"measured_improvement": "UNKNOWN"}, "CONDITIONAL",
            bounded_investigation_only=True,
            bounded_scope="product_feature",
            no_external_effects=True,
        )
        with self.assertRaisesRegex(ValueError, "reversible evaluation harness"):
            validate_record(record, "IMPLEMENTATION")

    def test_conditional_harness_requires_no_external_effects(self):
        record = make_record(
            {"measured_improvement": "UNKNOWN"}, "CONDITIONAL",
            bounded_investigation_only=True,
            bounded_scope="reversible_evaluation_harness",
            no_external_effects=False,
        )
        with self.assertRaisesRegex(ValueError, "no_external_effects"):
            validate_record(record, "IMPLEMENTATION")

    def test_exactly_six_checks_required(self):
        record = make_record()
        record["checks"]["extra"] = {"status": "YES", "rationale": "x", "evidence_refs": ["x"]}
        with self.assertRaisesRegex(ValueError, "exactly the six"):
            validate_record(record, "INVESTIGATION")


if __name__ == "__main__":
    unittest.main()
