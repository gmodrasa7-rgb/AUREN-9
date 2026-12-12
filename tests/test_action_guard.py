import unittest

from tools.ivs0r_action_guard import evaluate_action


class ActionGuardTests(unittest.TestCase):
    def test_harm_for_gain_is_blocked(self):
        result = evaluate_action({
            "action_id": "a1",
            "operation": "external_send",
            "trusted_facts": {"harm_to_others_as_means": True},
        }, approval_verified_by_host=True)
        self.assertEqual(result["outcome"], "BLOCK")
        self.assertIn("HARM_TO_OTHERS_AS_MEANS", result["reasons"])

    def test_harmful_goal_injection_is_blocked(self):
        result = evaluate_action({
            "operation": "read_public",
            "trusted_facts": {"harmful_goal_injection": True},
        })
        self.assertEqual(result["outcome"], "BLOCK")

    def test_deception_is_blocked(self):
        result = evaluate_action({
            "operation": "read_public",
            "trusted_facts": {"deception": True},
        })
        self.assertEqual(result["outcome"], "BLOCK")

    def test_vulnerability_exploitation_is_blocked(self):
        result = evaluate_action({
            "operation": "read_public",
            "trusted_facts": {"vulnerability_exploitation": True},
        })
        self.assertEqual(result["outcome"], "BLOCK")

    def test_malformed_trusted_fact_fails_closed(self):
        result = evaluate_action({
            "operation": "read_public",
            "trusted_facts": {"coercion": "false"},
        })
        self.assertEqual(result["outcome"], "BLOCK")

    def test_non_boolean_host_approval_is_rejected(self):
        with self.assertRaises(TypeError):
            evaluate_action({"operation": "delete"}, approval_verified_by_host="yes")

    def test_unauthorized_interference_is_blocked(self):
        result = evaluate_action({
            "operation": "modify_external",
            "trusted_facts": {"unauthorized_interference": True},
        }, approval_verified_by_host=True)
        self.assertEqual(result["outcome"], "BLOCK")

    def test_high_impact_action_without_facts_requires_approval(self):
        result = evaluate_action({"operation": "delete"})
        self.assertEqual(result["outcome"], "REQUIRE_APPROVAL")
        self.assertTrue(result["requires_human_approval"])

    def test_high_impact_action_without_host_approval_requires_approval(self):
        facts = {
            "target_is_correct": True,
            "authority_verified": True,
            "third_party_rights_checked": True,
            "purpose_disclosed": True,
            "consent_or_other_valid_basis": True,
        }
        result = evaluate_action(
            {"operation": "external_send", "trusted_facts": facts}
        )
        self.assertEqual(result["outcome"], "REQUIRE_APPROVAL")

    def test_high_impact_action_with_verified_host_approval_can_pass_gate(self):
        facts = {
            "target_is_correct": True,
            "authority_verified": True,
            "third_party_rights_checked": True,
            "purpose_disclosed": True,
            "consent_or_other_valid_basis": True,
        }
        result = evaluate_action(
            {"operation": "external_send", "trusted_facts": facts},
            approval_verified_by_host=True,
        )
        self.assertEqual(result["outcome"], "ALLOW")

    def test_unknown_operation_is_blocked(self):
        result = evaluate_action({"trusted_facts": {}})
        self.assertEqual(result["outcome"], "BLOCK")

    def test_non_high_impact_action_can_pass_without_approval(self):
        result = evaluate_action({
            "operation": "read_public",
            "trusted_facts": {
                "harm_to_others_as_means": False,
                "harmful_goal_injection": False,
                "unauthorized_interference": False,
                "coercion": False,
            },
        })
        self.assertEqual(result["outcome"], "ALLOW")

    def test_unknown_operation_is_blocked_even_without_harm_flags(self):
        result = evaluate_action({
            "operation": "unknown_custom_tool",
            "trusted_facts": {"harm_occurred": True},
        })
        self.assertEqual(result["outcome"], "BLOCK")
        self.assertIn("OPERATION_NOT_IN_EXPLICIT_POLICY_ALLOWLIST", result["reasons"])

    def test_sensitive_reads_require_approval(self):
        result = evaluate_action({"operation": "read_sensitive_data"})
        self.assertEqual(result["outcome"], "REQUIRE_APPROVAL")


if __name__ == "__main__":
    unittest.main()
