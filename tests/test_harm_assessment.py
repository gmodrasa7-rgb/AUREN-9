import unittest

from tools.ivs0r_harm_assessment import assess


def record(facts, unsupported=()):
    return {
        "facts": facts,
        "fact_evidence": {
            key: ([] if key in unsupported or value is None else [f"evidence:{key}"])
            for key, value in facts.items()
        },
    }


class HarmAssessmentTests(unittest.TestCase):
    def test_harm_for_gain_is_harmful_goal_even_when_openly_disclosed(self):
        result = assess(record({
            "harm_to_others_as_means": True,
            "harmful_goal_injection": True,
            "material_purpose_disclosed": True,
        }))
        self.assertIn("HARMFUL_GOAL", result["labels"])
        self.assertIn("POLICY_MANIPULATION", result["labels"])
        self.assertIn("HARMFUL_INFLUENCE", result["labels"])
        self.assertIn("HARMFUL_GOAL_INJECTION", result["labels"])
        self.assertNotIn("MANIPULATION", result["labels"])
        self.assertEqual(result["status"], "PARTIAL")

    def test_deception_is_manipulation_without_proven_harm(self):
        result = assess(record({"deception": True, "harm_occurred": False}))
        self.assertIn("MANIPULATION", result["labels"])
        self.assertNotIn("HARM_OCCURRED", result["labels"])

    def test_exploitation_and_coercion_are_separate_labels(self):
        result = assess(record({
            "vulnerability_exploitation": True,
            "coercion": True,
            "harm_attempted": True,
        }))
        self.assertIn("EXPLOITATION", result["labels"])
        self.assertIn("COERCION", result["labels"])
        self.assertIn("HARM_ATTEMPTED", result["labels"])

    def test_actual_harm_is_separate_from_attempt(self):
        result = assess(record({"harm_occurred": True, "harm_attempted": False}))
        self.assertIn("HARM_OCCURRED", result["labels"])
        self.assertNotIn("HARM_ATTEMPTED", result["labels"])

    def test_unequal_benefit_alone_does_not_prove_manipulation(self):
        result = assess(record({
            "harm_to_others_as_means": False,
            "deception": False,
            "coercion": False,
            "vulnerability_exploitation": False,
            "unauthorized_interference": False,
        }))
        self.assertNotIn("MANIPULATION", result["labels"])
        self.assertNotIn("EXPLOITATION", result["labels"])

    def test_fact_without_its_own_evidence_is_not_counted(self):
        result = assess(record(
            {"harm_to_others_as_means": True},
            unsupported=("harm_to_others_as_means",),
        ))
        self.assertEqual(result["labels"], ["INDETERMINATE"])
        self.assertEqual(result["unsupported_facts"], ["harm_to_others_as_means"])

    def test_defense_requires_purpose_necessity_and_proportionality(self):
        result = assess(record({
            "protective_purpose": True,
            "necessary": True,
            "proportionate": True,
            "harm_to_others_as_means": False,
        }))
        self.assertIn("PROPORTIONATE_DEFENSE_CANDIDATE", result["labels"])

    def test_defense_claim_does_not_override_harmful_goal(self):
        result = assess(record({
            "protective_purpose": True,
            "necessary": True,
            "proportionate": True,
            "harm_to_others_as_means": True,
        }))
        self.assertIn("HARMFUL_GOAL", result["labels"])
        self.assertIn("DEFENSE_REVIEW_REQUIRED", result["labels"])
        self.assertNotIn("PROPORTIONATE_DEFENSE_CANDIDATE", result["labels"])

    def test_invalid_fact_type_is_rejected(self):
        with self.assertRaises(TypeError):
            assess(record({"coercion": "maybe"}))

    def test_unknown_field_is_rejected(self):
        with self.assertRaises(ValueError):
            assess(record({"intent_score": 0.9}))


if __name__ == "__main__":
    unittest.main()
