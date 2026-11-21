import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from auren_repo_audit import audit_repository


class RepositoryAuditTests(unittest.TestCase):
    def make_repo(self, root: Path):
        files = {
            "README.md": "# AUREN\n\n[Core](core/constitution.md)\n\n```bash\npython tools/auren_kb.py init\n```\n",
            "core/constitution.md": "# Constitution\n",
            "core/operating_principles.md": "# Principles\n",
            "database/schema.sql": (
                "INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(1,'initial');\n"
                "INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(2,'next');\n"
            ),
            "database/README.md": "# Database\n",
            "evaluation/README.md": "# Evaluation\n",
            "governance/AG_INITIAL_DEFINITION_v0.1.md": "# AG\n",
            "research/README.md": "# Research\n",
            "research/DISCOVERY.md": "# Discovery\n",
            "research/ADJUDICATION.md": "# Adjudication\n",
            "security/README.md": "# Security\n",
            "tools/auren_kb.py": "print('ok')\n",
            "tools/auren_discovery.py": "print('ok')\n",
            "tests/test_sample.py": "def test():\n    return True\n",
            ".github/workflows/tests.yml": (
                "uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n"
                "uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0\n"
                "python -m compileall -q tools tests\n"
                "python -m compileall -q evaluation\n"
                "python tools/auren_repo_audit.py\n"
                "python -m unittest discover -s tests -v\n"
                "python evaluation/run_community_retrieval_benchmark.py\n"
            ),
        }
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

    def test_clean_repository_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_repo(root)
            result = audit_repository(root)
            self.assertEqual(result["status"], "PASS", result["errors"])

    def test_missing_local_link_and_documented_tool_fail(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_repo(root)
            readme = root / "README.md"
            readme.write_text(
                readme.read_text(encoding="utf-8")
                + "[missing](nope.md)\npython tools/not_real.py\n",
                encoding="utf-8",
            )
            result = audit_repository(root)
            self.assertEqual(result["status"], "FAIL")
            self.assertTrue(any("broken markdown link" in error for error in result["errors"]))
            self.assertTrue(any("documented tool path missing" in error for error in result["errors"]))

    def test_python_syntax_and_ci_drift_fail(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_repo(root)
            (root / "tools/auren_kb.py").write_text("def broken(:\n", encoding="utf-8")
            (root / ".github/workflows/tests.yml").write_text(
                "python -m unittest discover -s tests -v\n",
                encoding="utf-8",
            )
            result = audit_repository(root)
            self.assertEqual(result["status"], "FAIL")
            self.assertTrue(any("python syntax error" in error for error in result["errors"]))
            self.assertTrue(any("CI workflow missing" in error for error in result["errors"]))

    def test_each_required_ci_command_is_individually_enforced(self):
        required = (
            "python -m compileall -q tools tests",
            "python -m compileall -q evaluation",
            "python tools/auren_repo_audit.py",
            "python -m unittest discover -s tests -v",
            "python evaluation/run_community_retrieval_benchmark.py",
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_repo(root)
            workflow = root / ".github/workflows/tests.yml"
            original = workflow.read_text(encoding="utf-8")
            for missing in required:
                with self.subTest(missing=missing):
                    workflow.write_text(
                        "\\n".join(line for line in original.splitlines() if line != missing) + "\\n",
                        encoding="utf-8",
                    )
                    result = audit_repository(root)
                    self.assertEqual(result["status"], "FAIL")
                    ci_check = next(item for item in result["checks"] if item["id"] == "ci_coverage")
                    self.assertIn(missing, ci_check["missing"])
            workflow.write_text(original, encoding="utf-8")

    def test_unpinned_github_action_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_repo(root)
            workflow = root / ".github/workflows/tests.yml"
            content = workflow.read_text(encoding="utf-8").replace(
                "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
                "actions/checkout@v4",
            )
            workflow.write_text(content, encoding="utf-8")
            result = audit_repository(root)
            self.assertEqual(result["status"], "FAIL")
            action_check = next(item for item in result["checks"] if item["id"] == "action_pinning")
            self.assertIn("actions/checkout@v4", action_check["unpinned"])

    def test_non_contiguous_migrations_fail(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_repo(root)
            (root / "database/schema.sql").write_text(
                "INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(1,'a');\n"
                "INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(3,'c');\n",
                encoding="utf-8",
            )
            result = audit_repository(root)
            self.assertEqual(result["status"], "FAIL")
            self.assertTrue(any("schema migration versions" in error for error in result["errors"]))

    def test_missing_heading_anchor_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_repo(root)
            readme = root / "README.md"
            readme.write_text(
                readme.read_text(encoding="utf-8") + "[anchor](core/constitution.md#not-there)\n",
                encoding="utf-8",
            )
            result = audit_repository(root)
            self.assertEqual(result["status"], "FAIL")
            self.assertTrue(any("heading anchor" in error for error in result["errors"]))


if __name__ == "__main__":
    unittest.main()
