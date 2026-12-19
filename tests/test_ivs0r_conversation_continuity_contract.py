"""Regression checks for the conversation-level IVS-0R contract.

These tests verify that the repository's mandatory operating contract retains
its required clauses. They do not claim to measure or prove model behaviour.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "AGENTS.md"


class ConversationContinuityContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = CONTRACT.read_text(encoding="utf-8")

    def test_gate_is_present_and_scoped(self):
        self.assertIn("Conversation-level IVS-0R continuity gate", self.text)
        self.assertIn("does not replace the user's project-specific canon", self.text)

    def test_pre_answer_requires_prior_state_recovery(self):
        required = (
            "prior conversations",
            "canonical sources",
            "recorded failures",
            "incomplete work",
            "Do not treat the latest turn as the whole task",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.text)

    def test_project_intersection_purpose_is_not_replaced_by_safety(self):
        required = (
            "voluntary coexistence, cooperation, mutual support, development and shared prosperity",
            "treat safety as a condition, not a substitute objective",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.text)

    def test_evidence_states_and_counterevidence_are_preserved(self):
        required = (
            "OBSERVED",
            "CONFIRMED",
            "INFERRED",
            "HYPOTHESIS",
            "UNVERIFIED",
            "REFUTED",
            "SUPERSEDED",
            "Counterevidence",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.text)

    def test_execution_requires_readback_and_does_not_overclaim(self):
        required = (
            "independent read-back",
            "A tool success response is not external verification",
            "If any check fails, report the failed check as OPEN",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.text)

    def test_no_duplicate_framework_or_unmeasured_improvement_claim(self):
        required = (
            "Do not create a new framework, document, benchmark, or repository artifact",
            "held-out set of real, privately labelled conversations",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.text)


if __name__ == "__main__":
    unittest.main()
