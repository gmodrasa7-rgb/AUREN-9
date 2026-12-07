import tempfile
import unittest
from pathlib import Path

from tools.verify_actions_pins import find_unpinned_references


class ActionsPinningTests(unittest.TestCase):
    def test_repository_workflows_are_pinned(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(find_unpinned_references(root), [])

    def test_mutable_action_tag_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workflow = root / ".github" / "workflows" / "ci.yml"
            workflow.parent.mkdir(parents=True)
            workflow.write_text(
                "steps:\\n  - uses: actions/checkout@v4\\n",
                encoding="utf-8",
            )
            problems = find_unpinned_references(root)
            self.assertEqual(len(problems), 1)
            self.assertIn("actions/checkout@v4", problems[0])

    def test_full_sha_and_local_actions_are_allowed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workflow = root / ".github" / "workflows" / "ci.yml"
            workflow.parent.mkdir(parents=True)
            workflow.write_text(
                "steps:\\n  - uses: actions/checkout@"
                + "a" * 40
                + "\\n  - uses: ./local-action\\n  - uses: docker://alpine:3\\n",
                encoding="utf-8",
            )
            self.assertEqual(find_unpinned_references(root), [])


if __name__ == "__main__":
    unittest.main()
