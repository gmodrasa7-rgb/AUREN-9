import tempfile
import unittest
from pathlib import Path

from tools.auren_contract_audit import audit_repository, audit_text


AGENTS = """# AUREN
## Mandatory execution loop
Recover prior failures. Inspect the live repository. Search primary literature.
Run falsification. Independently read back changed objects. Preserve failed attempts.
Keep private data private. Verify SHA-256. Mark unavailable metrics UNKNOWN.
## Communication constraints
## Evidence and memory
## Completion criteria
## Required outcome metrics
"""
WORKFLOW = """name: tests
permissions:
  contents: read
jobs:
  test:
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
      - run: python -m unittest discover -s tests -v
      - run: python -m py_compile tools/a.py
"""


class ContractAuditTests(unittest.TestCase):
    def test_accepts_complete_contract_and_hardened_workflow(self):
        self.assertEqual(audit_text(AGENTS, WORKFLOW), [])

    def test_rejects_missing_readback_requirement(self):
        findings = audit_text(AGENTS.replace("Independently read back", "Eventually inspect"), WORKFLOW)
        self.assertTrue(any("independently read back" in item for item in findings))

    def test_rejects_unpinned_action(self):
        findings = audit_text(AGENTS, WORKFLOW.replace("actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683", "actions/checkout@v4"))
        self.assertTrue(any("40-character commit SHA" in item for item in findings))

    def test_rejects_missing_test_command(self):
        findings = audit_text(AGENTS, WORKFLOW.replace("python -m unittest discover -s tests -v", "pytest"))
        self.assertTrue(any("unittest discover" in item for item in findings))

    def test_rejects_non_contents_write_scope(self):
        workflow = WORKFLOW.replace("  contents: read", "  contents: read\n  issues: write")
        findings = audit_text(AGENTS, workflow)
        self.assertTrue(any("permissions scope grants write access" in item for item in findings))

    def test_rejects_job_level_write_scope(self):
        workflow = WORKFLOW.replace(
            "    steps:",
            "    permissions:\n      pull-requests: write\n    steps:",
        )
        findings = audit_text(AGENTS, workflow)
        self.assertTrue(any("permissions scope grants write access" in item for item in findings))

    def test_rejects_write_all_shorthand(self):
        workflow = WORKFLOW.replace(
            "permissions:\n  contents: read",
            "permissions: write-all",
        )
        findings = audit_text(AGENTS, workflow)
        self.assertTrue(any("grants write access" in item for item in findings))

    def test_repository_audit_fails_closed_when_file_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = audit_repository(Path(tmp))
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(len(result["findings"]), 2)


if __name__ == "__main__":
    unittest.main()
