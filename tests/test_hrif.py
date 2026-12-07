import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tools.auren_hrif import main, validate_benchmark, validate_claim_axes, validate_document, validate_evidence_ledger, validate_claim_evidence_links, verify_task_set_hash


def base_manifest():
    budget = {
        "wall_time_seconds": 3600,
        "compute_units": 1,
        "token_budget": 100000,
        "monetary_cost": 0,
        "human_review_budget_minutes": 60,
        "currency": "KRW",
        "compute_unit_definition": "normalized-compute-unit-v1",
    }
    return {
        "protocol_version": "0.2",
        "task_set_sha256": "a" * 64,
        "frozen_at": "2026-12-07T10:00:00Z",
        "first_scored_at": "2026-12-07T11:00:00Z",
        "preregistered_at": "2026-12-07T09:00:00Z",
        "randomization": {"task_order_randomized": True, "condition_assignment": "RANDOMIZED"},
        "preregistered": True,
        "task_set_frozen": True,
        "attempts_complete": True,
        "selection_rule": "ALL_ATTEMPTS",
        "selection_rule_preregistered": True,
        "dataset_visibility": "PUBLIC",
        "contamination_controls": ["ISOLATED_SANDBOX"],
        "conditions": ["HUMAN_ONLY", "AI_ONLY", "HUMAN_AI_COLLABORATION"],
        "budgets_comparable": True,
        "comparative_claim_allowed": True,
        "attempts": [
            {"attempt_id": "h1", "condition": "HUMAN_ONLY", "status": "COMPLETED", "started_at": "2026-12-07T11:05:00Z", "actual_human_review_minutes": 25, "outcome": "recorded", "budget": dict(budget)},
            {"attempt_id": "a1", "condition": "AI_ONLY", "status": "COMPLETED", "started_at": "2026-12-07T11:05:00Z", "actual_human_review_minutes": 5, "outcome": "recorded", "budget": dict(budget)},
            {"attempt_id": "c1", "condition": "HUMAN_AI_COLLABORATION", "status": "COMPLETED", "started_at": "2026-12-07T11:05:00Z", "actual_human_review_minutes": 15, "outcome": "recorded", "budget": dict(budget)},
        ],
        "evaluators": [
            {"property": "factuality", "type": "HUMAN", "version": "rubric-1", "calibrated": True, "calibration_set_id": "cal-v1", "blinded": True},
            {"property": "task_preference", "type": "LLM", "version": "judge-1", "calibrated": True, "sole_judge": False},
        ],
    }


def base_claim():
    return {
        "claim_id": "C-001",
        "text": "A bounded claim",
        "axes": {
            "claim_status": "SUPPORTED",
            "artifact_status": "EXECUTED",
            "independence_status": "INDEPENDENT_REVIEWED",
            "empirical_basis": "RANDOMIZED_CONTROLLED",
            "novelty_status": "NOT_ASSESSED",
        },
    }


class HRIFClaimAxisTests(unittest.TestCase):
    def test_orthogonal_axes_pass(self):
        self.assertEqual(validate_claim_axes(base_claim()), [])

    def test_scalar_evidence_level_is_rejected(self):
        claim = base_claim()
        claim["evidence_level"] = "L5"
        self.assertTrue(any("scalar" in e for e in validate_claim_axes(claim)))

    def test_missing_axis_is_rejected(self):
        claim = base_claim()
        del claim["axes"]["independence_status"]
        self.assertTrue(any("independence_status" in e for e in validate_claim_axes(claim)))

    def test_reproduced_requires_independent_review(self):
        claim = base_claim()
        claim["axes"]["artifact_status"] = "REPRODUCED"
        claim["axes"]["independence_status"] = "SAME_LINEAGE"
        self.assertTrue(any("REPRODUCED" in e for e in validate_claim_axes(claim)))

    def test_empirical_basis_does_not_automatically_promote_claim_status(self):
        claim = base_claim()
        claim["axes"]["claim_status"] = "UNRESOLVED"
        claim["axes"]["empirical_basis"] = "FIELD_INTERVENTIONAL"
        self.assertEqual(validate_claim_axes(claim), [])

    def test_novelty_requires_independent_review(self):
        claim = base_claim()
        claim["axes"]["novelty_status"] = "NOVELTY_SUPPORTED_AFTER_REVIEW"
        claim["axes"]["independence_status"] = "SAME_LINEAGE"
        self.assertTrue(any("novelty" in e for e in validate_claim_axes(claim)))

    def test_malformed_axis_type_does_not_crash(self):
        claim = base_claim()
        claim["axes"]["claim_status"] = {"unexpected": "object"}
        self.assertTrue(validate_claim_axes(claim))

    def test_unknown_claim_axis_is_rejected(self):
        claim = base_claim()
        claim["axes"]["confidence_score"] = 5
        self.assertTrue(any("unknown axes" in e for e in validate_claim_axes(claim)))


class HRIFBenchmarkManifestTests(unittest.TestCase):
    def test_valid_preregistered_manifest_passes(self):
        result = validate_benchmark(base_manifest())
        self.assertTrue(result["valid"], result["errors"])
        self.assertTrue(result["budgets_comparable"])

    def test_public_benchmark_requires_contamination_control(self):
        manifest = base_manifest()
        manifest["contamination_controls"] = []
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_held_out_private_benchmark_can_omit_search_contamination_control(self):
        manifest = base_manifest()
        manifest["dataset_visibility"] = "PRIVATE_HELD_OUT"
        manifest["contamination_controls"] = []
        self.assertTrue(validate_benchmark(manifest)["valid"])

    def test_task_hash_must_be_sha256(self):
        manifest = base_manifest()
        manifest["task_set_sha256"] = "not-a-hash"
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_preregistration_is_mandatory(self):
        manifest = base_manifest()
        manifest["preregistered"] = False
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_preregistration_must_precede_scoring(self):
        manifest = base_manifest()
        manifest["preregistered_at"] = "2026-12-07T12:00:00Z"
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_timezone_naive_timestamps_are_rejected(self):
        manifest = base_manifest()
        manifest["frozen_at"] = "2026-12-07T10:00:00"
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_attempt_cannot_start_before_scoring_window(self):
        manifest = base_manifest()
        manifest["attempts"][0]["started_at"] = "2026-12-07T10:30:00Z"
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_frozen_task_set_is_mandatory(self):
        manifest = base_manifest()
        manifest["task_set_frozen"] = False
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_failed_attempts_must_not_be_omitted(self):
        manifest = base_manifest()
        manifest["attempts_complete"] = False
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_failed_attempt_requires_reason(self):
        manifest = base_manifest()
        manifest["attempts"][0]["status"] = "FAILED"
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_unequal_budgets_block_comparative_claim(self):
        manifest = base_manifest()
        manifest["attempts"][1]["budget"]["monetary_cost"] = 3
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_unequal_budgets_are_disclosed_and_claim_is_blocked(self):
        manifest = base_manifest()
        manifest["attempts"][1]["budget"]["monetary_cost"] = 3
        manifest["budgets_comparable"] = False
        manifest["comparative_claim_allowed"] = False
        result = validate_benchmark(manifest)
        self.assertTrue(result["valid"], result["errors"])
        self.assertFalse(result["budgets_comparable"])

    def test_budget_variation_within_condition_blocks_comparison(self):
        manifest = base_manifest()
        budget = dict(manifest["attempts"][0]["budget"])
        budget["wall_time_seconds"] = 7200
        manifest["attempts"].append({
            "attempt_id": "h2",
            "condition": "HUMAN_ONLY",
            "status": "COMPLETED",
            "started_at": "2026-12-07T11:05:00Z",
            "actual_human_review_minutes": 25,
            "outcome": "recorded",
            "budget": budget,
        })
        manifest["budgets_comparable"] = False
        manifest["comparative_claim_allowed"] = False
        result = validate_benchmark(manifest)
        self.assertTrue(result["valid"], result["errors"])
        self.assertFalse(result["budgets_comparable"])

    def test_best_of_n_requires_preregistered_selection_rule(self):
        manifest = base_manifest()
        manifest["selection_rule"] = "BEST_OF_5"
        manifest["selection_rule_preregistered"] = False
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_best_of_n_requires_disclosed_n_attempts_per_condition(self):
        manifest = base_manifest()
        manifest["selection_rule"] = "BEST_OF_2"
        manifest["selection_rule_preregistered"] = True
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_best_of_n_passes_when_all_attempts_are_disclosed(self):
        manifest = base_manifest()
        manifest["selection_rule"] = "BEST_OF_2"
        manifest["selection_rule_preregistered"] = True
        for condition, prefix in (("HUMAN_ONLY", "h"), ("AI_ONLY", "a"), ("HUMAN_AI_COLLABORATION", "c")):
            manifest["attempts"].append({
                "attempt_id": prefix + "2",
                "condition": condition,
                "status": "FAILED",
                "started_at": "2026-12-07T11:05:00Z",
                "actual_human_review_minutes": 25,
                "failure_reason": "controlled retry failure",
                "budget": dict(manifest["attempts"][0]["budget"]),
            })
        result = validate_benchmark(manifest)
        self.assertTrue(result["valid"], result["errors"])

    def test_llm_cannot_be_sole_factuality_judge(self):
        manifest = base_manifest()
        manifest["evaluators"] = [
            {"property": "factuality", "type": "LLM", "version": "judge-1", "calibrated": True, "sole_judge": True}
        ]
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_consequential_evaluator_requires_calibration(self):
        manifest = base_manifest()
        manifest["evaluators"][0]["calibrated"] = False
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_consequential_property_requires_calibrated_human_evaluator(self):
        manifest = base_manifest()
        manifest["evaluators"] = [
            {"property": "factuality", "type": "LLM", "version": "judge-1", "calibrated": True, "sole_judge": False}
        ]
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_nonrandomized_assignment_requires_reason(self):
        manifest = base_manifest()
        manifest["randomization"] = {
            "task_order_randomized": False,
            "condition_assignment": "NOT_RANDOMIZED_WITH_REASON",
        }
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_attempt_ids_must_be_unique(self):
        manifest = base_manifest()
        manifest["attempts"][1]["attempt_id"] = "h1"
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_each_condition_needs_an_attempt(self):
        manifest = base_manifest()
        manifest["attempts"] = manifest["attempts"][:2]
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_malformed_untrusted_json_types_do_not_crash(self):
        manifest = base_manifest()
        manifest["conditions"] = [{"not": "hashable"}]
        manifest["contamination_controls"] = [{"bad": "type"}]
        manifest["dataset_visibility"] = []
        manifest["attempts"][0]["status"] = []
        manifest["attempts"][0]["budget"]["compute_units"] = []
        result = validate_benchmark(manifest)
        self.assertFalse(result["valid"])
        claim = base_claim()
        claim["axes"]["claim_status"] = []
        self.assertTrue(validate_claim_axes(claim))

    def test_malformed_evaluator_property_does_not_crash(self):
        manifest = base_manifest()
        manifest["evaluators"] = [
            {"property": ["not", "hashable"], "type": "LLM", "version": "judge-1", "calibrated": True}
        ]
        result = validate_benchmark(manifest)
        self.assertFalse(result["valid"])

    def test_missing_human_review_budget_is_rejected(self):
        manifest = base_manifest()
        del manifest["attempts"][0]["budget"]["human_review_budget_minutes"]
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_non_object_document_is_rejected(self):
        self.assertFalse(validate_document(["not", "an", "object"])["valid"])

    def test_empty_document_is_rejected(self):
        self.assertFalse(validate_document({})["valid"])

    def test_completed_attempt_requires_outcome_or_artifact(self):
        manifest = base_manifest()
        del manifest["attempts"][0]["outcome"]
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_task_set_hash_matches_frozen_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            task_file = Path(directory) / "tasks.json"
            task_file.write_bytes(b'{"tasks":[1,2,3]}')
            expected = hashlib.sha256(task_file.read_bytes()).hexdigest()
            result = verify_task_set_hash({"task_set_sha256": expected}, task_file)
            self.assertTrue(result["verified"])

    def test_task_set_hash_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            task_file = Path(directory) / "tasks.json"
            task_file.write_bytes(b'{"tasks":[1,2,3]}')
            result = verify_task_set_hash({"task_set_sha256": "0" * 64}, task_file)
            self.assertFalse(result["verified"])
            self.assertEqual(result["error"], "task-set SHA-256 mismatch")

    def test_cli_verifies_exact_task_set_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            task_file = Path(directory) / "tasks.json"
            manifest_file = Path(directory) / "manifest.json"
            task_file.write_bytes(b'{"tasks":[1,2,3]}')
            manifest = {"benchmark": base_manifest()}
            manifest["benchmark"]["task_set_sha256"] = hashlib.sha256(task_file.read_bytes()).hexdigest()
            manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
            with patch("sys.argv", ["auren_hrif.py", "--input", str(manifest_file), "--task-set", str(task_file)]):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(), 0)

    def test_cli_rejects_task_set_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            task_file = Path(directory) / "tasks.json"
            manifest_file = Path(directory) / "manifest.json"
            task_file.write_bytes(b'{"tasks":[1,2,3]}')
            manifest = {"benchmark": base_manifest()}
            manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
            with patch("sys.argv", ["auren_hrif.py", "--input", str(manifest_file), "--task-set", str(task_file)]):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(), 1)

    def test_evidence_ledger_accepts_well_formed_records(self):
        ledger = {
            "version": "1.2.0",
            "status": "EXPERIMENTAL_SPECIFICATION_CANDIDATE",
            "evidence_records": [{
                "id": "S-001", "title": "Example study", "year": 2026,
                "authors": ["A. Researcher"], "url": "https://example.org/paper",
                "publication": "Peer-reviewed proceedings", "design": "systematic review",
                "supports": ["bounded claim"], "limitations": ["scope limitation"],
                "decision": "ADOPT_WITH_SCOPE"
            }]
        }
        self.assertTrue(validate_evidence_ledger(ledger)["valid"])

    def test_evidence_ledger_accepts_doi_when_publication_field_is_absent(self):
        ledger = {
            "version": "1.2.0", "status": "CANDIDATE",
            "evidence_records": [{
                "id": "S-DOI", "title": "Legacy record", "year": 2019,
                "authors": ["A. Researcher"], "doi": "10.1234/example",
                "url": "https://doi.org/10.1234/example", "design": "study",
                "supports": ["bounded claim"], "limitations": ["scope"],
                "decision": "ADOPT_WITH_SCOPE"
            }]
        }
        self.assertTrue(validate_evidence_ledger(ledger)["valid"])

    def test_evidence_ledger_rejects_duplicate_ids_and_invalid_urls(self):
        record = {
            "id": "S-001", "title": "Example", "year": 2026,
            "authors": ["A. Researcher"], "url": "http://example.org/paper",
            "publication": "Proceedings", "design": "review",
            "supports": ["claim"], "limitations": ["limitation"], "decision": "ADOPT"
        }
        ledger = {"version": "1.2.0", "status": "CANDIDATE",
                  "evidence_records": [record, dict(record)]}
        result = validate_evidence_ledger(ledger)
        self.assertFalse(result["valid"])
        self.assertTrue(any("duplicate evidence record id" in e for e in result["errors"]))
        self.assertTrue(any("absolute HTTPS URL" in e for e in result["errors"]))

    def test_evidence_ledger_rejects_boolean_year_and_missing_limitations(self):
        record = {
            "id": "S-002", "title": "Example", "year": True,
            "authors": ["A. Researcher"], "url": "https://example.org/paper",
            "publication": "Proceedings", "design": "review",
            "supports": ["claim"], "limitations": [], "decision": "ADOPT"
        }
        result = validate_evidence_ledger({"version": "1.2", "status": "CANDIDATE",
                                           "evidence_records": [record]})
        self.assertFalse(result["valid"])
        self.assertTrue(any("year must be an integer" in e for e in result["errors"]))
        self.assertTrue(any("limitations must be" in e for e in result["errors"]))

    def test_document_validates_evidence_ledger(self):
        ledger = {
            "version": "1.2.0", "status": "CANDIDATE",
            "evidence_records": [{
                "id": "S-001", "title": "Example", "year": 2026,
                "authors": ["A. Researcher"], "url": "https://example.org/paper",
                "publication": "Proceedings", "design": "review",
                "supports": ["claim"], "limitations": ["limitation"], "decision": "ADOPT"
            }]
        }
        result = validate_document({"evidence_ledger": ledger})
        self.assertTrue(result["valid"], result["errors"])

    def test_document_combines_claim_and_benchmark_validation(self):
        result = validate_document({"claims": [base_claim()], "benchmark": base_manifest()})
        self.assertTrue(result["valid"], result["errors"])


    def test_selection_rule_must_be_preregistered_even_when_all_attempts_are_used(self):
        manifest = base_manifest()
        manifest["selection_rule_preregistered"] = False
        self.assertFalse(validate_benchmark(manifest)["valid"])

    def test_unknown_selection_rule_is_rejected(self):
        manifest = base_manifest()
        manifest["selection_rule"] = "PICK_TOP_THREE_AFTER_SCORING"
        result = validate_benchmark(manifest)
        self.assertFalse(result["valid"])
        self.assertTrue(any("selection_rule must be" in error for error in result["errors"]))


    def test_claim_evidence_links_validate_and_counterevidence_is_disclosed(self):
        ledger = {"evidence_records": [{"id": "S-001"}]}
        claim = base_claim()
        claim["evidence_links"] = [{"evidence_id": "S-001", "relation": "SUPPORTS", "rationale": "Directly addresses the bounded claim"}]
        claim["counter_evidence_review"] = {"status": "SEARCHED", "scope": "Independent database search", "outcome": "No direct contradiction found; limits recorded"}
        self.assertEqual(validate_claim_evidence_links(claim, ledger), [])

    def test_claim_evidence_link_rejects_unknown_id(self):
        ledger = {"evidence_records": [{"id": "S-001"}]}
        claim = base_claim()
        claim["evidence_links"] = [{"evidence_id": "S-999", "relation": "SUPPORTS", "rationale": "Claimed support"}]
        claim["counter_evidence_review"] = {"status": "SEARCHED", "scope": "Database search", "outcome": "No contradiction found"}
        self.assertTrue(any("unknown evidence_id" in e for e in validate_claim_evidence_links(claim, ledger)))

    def test_mixed_claim_requires_support_and_contradiction(self):
        ledger = {"evidence_records": [{"id": "S-001"}, {"id": "S-002"}]}
        claim = base_claim()
        claim["axes"]["claim_status"] = "MIXED"
        claim["evidence_links"] = [
            {"evidence_id": "S-001", "relation": "SUPPORTS", "rationale": "Supports one component"},
            {"evidence_id": "S-002", "relation": "CONTRADICTS", "rationale": "Contradicts another component"},
        ]
        claim["counter_evidence_review"] = {"status": "SEARCHED", "scope": "Independent search", "outcome": "Evidence in both directions"}
        self.assertEqual(validate_claim_evidence_links(claim, ledger), [])

    def test_supported_claim_without_counterevidence_search_is_rejected(self):
        ledger = {"evidence_records": [{"id": "S-001"}]}
        claim = base_claim()
        claim["evidence_links"] = [{"evidence_id": "S-001", "relation": "SUPPORTS", "rationale": "Direct support"}]
        claim["counter_evidence_review"] = {"status": "NOT_SEARCHED", "reason": "Not yet investigated"}
        self.assertTrue(validate_claim_evidence_links(claim, ledger))

    def test_document_validates_claim_evidence_traceability(self):
        ledger = {"version": "1.2.0", "status": "CANDIDATE", "evidence_records": [{
            "id": "S-001", "title": "Example", "year": 2026, "authors": ["A. Researcher"],
            "url": "https://example.org/paper", "publication": "Proceedings", "design": "study",
            "supports": ["bounded claim"], "limitations": ["scope limitation"], "decision": "ADOPT"
        }]}
        claim = base_claim()
        claim["evidence_links"] = [{"evidence_id": "S-001", "relation": "SUPPORTS", "rationale": "Directly relevant"}]
        claim["counter_evidence_review"] = {"status": "SEARCHED", "scope": "Independent source search", "outcome": "No direct counterevidence located"}
        result = validate_document({"claims": [claim], "evidence_ledger": ledger})
        self.assertTrue(result["valid"], result["errors"])

    def test_malformed_evidence_link_values_do_not_crash(self):
        ledger = {"evidence_records": [{"id": "S-001"}]}
        claim = base_claim()
        claim["evidence_links"] = [{"evidence_id": "S-001", "relation": {"bad": "type"}, "rationale": "text"}]
        claim["counter_evidence_review"] = {"status": ["bad"], "reason": "not searched"}
        self.assertTrue(validate_claim_evidence_links(claim, ledger))

    def test_document_rejects_evidence_links_without_ledger(self):
        claim = base_claim()
        claim["evidence_links"] = [{"evidence_id": "S-001", "relation": "SUPPORTS", "rationale": "Direct"}]
        claim["counter_evidence_review"] = {"status": "SEARCHED", "scope": "Search", "outcome": "None found"}
        self.assertFalse(validate_document({"claims": [claim]})["valid"])


if __name__ == "__main__":
    unittest.main()
