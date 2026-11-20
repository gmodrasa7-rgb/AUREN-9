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
                "python -m unittest discover -s tests -v\n"
                "python -m compileall -q tools tests\n"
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
