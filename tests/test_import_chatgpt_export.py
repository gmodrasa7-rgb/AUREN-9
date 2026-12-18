import unittest

from tools.import_chatgpt_export import extract_conversation, selected_records


def message(role, text, **extra):
    value = {
        "author": {"role": role},
        "content": {"content_type": "text", "parts": [text]},
    }
    value.update(extra)
    return value


def branched_conversation():
    return {
        "conversation_id": "branch-1",
        "title": "Branch fixture",
        "current_node": "answer-current",
        "mapping": {
            "root": {"parent": None, "message": None},
            "user": {"parent": "root", "message": message("user", "Question")},
            "answer-current": {"parent": "user", "message": message("assistant", "Current answer")},
            "answer-alt": {"parent": "user", "message": message("assistant", "Alternative answer")},
            "analysis": {"parent": "answer-current", "message": message(
                "assistant", "Hidden analysis", channel="analysis"
            )},
            "hidden": {"parent": "answer-current", "message": message(
                "assistant", "Visually hidden", metadata={"is_visually_hidden_from_conversation": True}
            )},
            "tool-call": {"parent": "answer-current", "message": message(
                "assistant", "print(secret)", recipient="python", content={"content_type":"code","text":"print(secret)"}
            )},
            "tool-result": {"parent": "tool-call", "message": message("python", "secret output")},
        },
    }


class ImportVisibilityTests(unittest.TestCase):
    def test_default_import_uses_current_ancestry_only(self):
        record = extract_conversation(branched_conversation())
        self.assertEqual(record["path_mode"], "CURRENT_NODE_ANCESTRY")
        self.assertIn("Current answer", record["body"])
        self.assertNotIn("Alternative answer", record["body"])

    def test_hidden_reasoning_and_tool_content_are_excluded(self):
        record = extract_conversation(branched_conversation(), include_alternative_branches=True)
        self.assertNotIn("Hidden analysis", record["body"])
        self.assertNotIn("Visually hidden", record["body"])
        self.assertNotIn("print(secret)", record["body"])
        self.assertNotIn("secret output", record["body"])

    def test_explicit_branch_complete_mode_imports_visible_alternative(self):
        record = extract_conversation(branched_conversation(), include_alternative_branches=True)
        self.assertEqual(record["path_mode"], "FULL_MAPPING_VISIBLE_BRANCHES")
        self.assertIn("Current answer", record["body"])
        self.assertIn("Alternative answer", record["body"])

    def test_missing_current_node_fails_closed_by_default(self):
        conversation = branched_conversation()
        conversation.pop("current_node")
        with self.assertRaisesRegex(ValueError, "current_node ancestry"):
            extract_conversation(conversation)

    def test_flat_messages_are_supported(self):
        conversation = {
            "conversation_id": "flat-1",
            "messages": [message("user", "Hello"), message("assistant", "Hi")],
        }
        record = extract_conversation(conversation)
        self.assertEqual(record["path_mode"], "FLAT_MESSAGES")
        self.assertIn("Hello", record["body"])
        self.assertIn("Hi", record["body"])

    def test_allowlist_passes_branch_mode(self):
        records, errors, missing = selected_records(
            [branched_conversation()], {"branch-1"}, include_alternative_branches=True
        )
        self.assertEqual(len(records), 1)
        self.assertEqual(errors, [])
        self.assertEqual(missing, [])
        self.assertIn("Alternative answer", records[0]["body"])


if __name__ == "__main__":
    unittest.main()
