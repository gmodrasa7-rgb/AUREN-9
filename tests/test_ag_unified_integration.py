"""Executable offline integration contract for AG community learning.

Each INT case is deterministic and uses temporary SQLite databases plus mocked
provider responses. No credentials, paid APIs, or live network requests are used.
"""
import contextlib
import hashlib
import io
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools.auren_community_discovery import discover as github_discover
from tools.auren_community_discovery import list_candidates as github_candidates
from tools.auren_stackexchange_discovery import discover as stackexchange_discover
from tools.auren_kb import review_candidate, adjudicate

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"
WORKFLOW = ROOT / ".github" / "workflows" / "tests.yml"


class UnifiedIntegrationTests(unittest.TestCase):
    """One executable test for each INT-001..INT-012 contract."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.temp.name) / "integration.sqlite")

    def tearDown(self):
        self.temp.cleanup()

    def connect(self):
        con = sqlite3.connect(self.db)
        con.execute("PRAGMA foreign_keys=ON")
        return con

    def init(self):
        with self.connect() as con:
            con.executescript(SCHEMA.read_text(encoding="utf-8"))

    def github_item(self, number=17, body="Reproducible checkpoint failure"):
        return {
            "number": number,
            "title": "Agent memory checkpoint issue",
            "html_url": f"https://github.com/example/project/issues/{number}",
            "repository_url": "https://api.github.com/repos/example/project",
            "created_at": "2026-11-20T00:00:00Z",
            "updated_at": "2026-11-20T01:00:00Z",
            "state": "open",
            "labels": [{"name": "bug"}],
            "body": body,
            "user": {"login": "maintainer"},
        }

    def stack_item(self, question_id=17, license_value="CC BY-SA 4.0"):
        return {
            "question_id": question_id,
            "title": "How should a checkpoint be recovered?",
            "body": "A reproducible checkpoint recovery problem",
            "link": f"https://stackoverflow.com/questions/{question_id}/checkpoint",
            "content_license": license_value,
            "creation_date": 1795132800,
            "last_activity_date": 1795136400,
            "last_edit_date": 1795135000,
            "score": 12,
            "answer_count": 3,
            "accepted_answer_id": 88,
            "is_answered": True,
            "tags": ["python", "checkpoint"],
            "owner": {
                "display_name": "Example Author",
                "user_id": 123,
                "link": "https://stackoverflow.com/users/123/example-author",
            },
        }

    def add_stack_candidate(self, license_value="CC BY-SA 4.0"):
        item = self.stack_item(license_value=license_value)
        result = stackexchange_discover(
            self.db, "checkpoint", limit=3,
            request_json=lambda url, timeout: {"items": [item]},
        )
        self.assertEqual(result["status"], "SUCCEEDED")
        with self.connect() as con:
            return con.execute(
                "SELECT candidate_id FROM source_candidates"
            ).fetchone()[0]

    def review(self, candidate_id, decision="ACCEPTED"):
        args = SimpleNamespace(
            db=self.db, id=candidate_id, decision=decision,
            reason="Human checked provenance, license and scope.",
        )
        with contextlib.redirect_stdout(io.StringIO()):
            return review_candidate(args)

    def test_INT_001_fresh_database_integrity_and_foreign_keys(self):
        self.init()
        with self.connect() as con:
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(
                [r[0] for r in con.execute("SELECT version FROM schema_migrations ORDER BY version")],
                [1, 2, 3, 4],
            )

    def test_INT_002_v3_upgrade_preserves_existing_rows_and_is_idempotent(self):
        schema = SCHEMA.read_text(encoding="utf-8")
        marker = "\nCREATE TABLE IF NOT EXISTS candidate_promotions"
        self.assertIn(marker, schema)
        with self.connect() as con:
            con.executescript(schema.split(marker, 1)[0])
            con.execute(
                "INSERT INTO sources(source_id,canonical_url,title,status) VALUES(?,?,?,?)",
                ("legacy-source", "https://example.org/legacy", "Legacy source", "ACTIVE"),
            )
            con.execute(
                "INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES(?,?,?)",
                ("legacy-claim", "Legacy claim", "HYPOTHESIS"),
            )
        for _ in range(2):
            with self.connect() as con:
                con.executescript(schema)
        with self.connect() as con:
            self.assertEqual(con.execute("SELECT title FROM sources WHERE source_id='legacy-source'").fetchone()[0], "Legacy source")
            self.assertEqual(con.execute("SELECT claim_text FROM claims WHERE claim_id='legacy-claim'").fetchone()[0], "Legacy claim")
            self.assertEqual(con.execute("SELECT COUNT(*) FROM schema_migrations WHERE version=4").fetchone()[0], 1)
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_INT_003_github_ingestion_is_bounded_deduplicated_and_pending(self):
        fake = lambda url, timeout: {"items": [self.github_item()]}
        first = github_discover(self.db, "agent memory", limit=3, request_json=fake)
        second = github_discover(self.db, "agent memory", limit=3, request_json=fake)
        self.assertEqual(first["status"], "SUCCEEDED")
        self.assertEqual(first["new_candidates"], 1)
        self.assertEqual(second["new_candidates"], 0)
        rows = github_candidates(self.db)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["review_status"], "PENDING")
        self.assertEqual(rows[0]["provider_id"], "example/project#17")
        with self.assertRaises(ValueError):
            github_discover(self.db, "agent memory", limit=11, request_json=fake)

    def test_INT_004_stackexchange_ingestion_preserves_license_and_attribution(self):
        result = stackexchange_discover(
            self.db, "checkpoint", limit=3,
            request_json=lambda url, timeout: {"items": [self.stack_item()]},
        )
        self.assertEqual(result["status"], "SUCCEEDED")
        with self.connect() as con:
            row = con.execute("SELECT authors,review_status,raw_json FROM source_candidates").fetchone()
        raw = json.loads(row[2])
        self.assertEqual(row[0], "Example Author")
        self.assertEqual(row[1], "PENDING")
        self.assertEqual(raw["content_license"], "CC BY-SA 4.0")
        self.assertEqual(raw["author_display_name"], "Example Author")
        self.assertEqual(raw["link"], "https://stackoverflow.com/questions/17/checkpoint")

    def test_INT_005_human_promotion_requires_rationale_and_links_provenance(self):
        self.init()
        candidate_id = self.add_stack_candidate()
        result = self.review(candidate_id)
        self.assertEqual(result["decision"], "ACCEPTED")
        with self.connect() as con:
            promotion = con.execute(
                "SELECT p.source_id,p.rationale,s.license,s.authors FROM candidate_promotions p "
                "JOIN sources s ON s.source_id=p.source_id WHERE p.candidate_id=?",
                (candidate_id,),
            ).fetchone()
        self.assertEqual(promotion[1], "Human checked provenance, license and scope.")
        self.assertEqual(promotion[2], "CC BY-SA 4.0")
        self.assertEqual(promotion[3], "Example Author")

    def test_INT_006_upstream_revision_invalidates_review_and_corrects_source(self):
        version = {"body": "Original issue", "activity": 1795136400}
        def fake(url, timeout):
            item = self.github_item(body=version["body"])
            item["updated_at"] = "2026-11-20T" + ("01:00:00Z" if version["activity"] == 1795136400 else "02:00:00Z")
            return {"items": [item]}
        github_discover(self.db, "agent memory", request_json=fake)
        with self.connect() as con:
            row = con.execute("SELECT candidate_id,landing_url,title,raw_json FROM source_candidates").fetchone()
            raw = json.loads(row[3])
            source_id = "src_revision_test"
            con.execute(
                "INSERT INTO sources(source_id,canonical_url,title,content_hash,status) VALUES(?,?,?,?, 'ACTIVE')",
                (source_id, row[1], row[2], raw["body_sha256"]),
            )
            con.execute(
                "INSERT INTO candidate_promotions(candidate_id,source_id,revision_hash,rationale) VALUES(?,?,?,?)",
                (row[0], source_id, raw["body_sha256"], "accepted original"),
            )
            con.execute("UPDATE source_candidates SET review_status='ACCEPTED'")
        version["body"] = "Corrected upstream issue"
        version["activity"] = 1795140000
        result = github_discover(self.db, "agent memory", request_json=fake)
        self.assertEqual(result["refreshed_candidates"], 1)
        with self.connect() as con:
            status = con.execute("SELECT review_status FROM source_candidates").fetchone()[0]
            source_status = con.execute("SELECT status FROM sources WHERE source_id=?", (source_id,)).fetchone()[0]
        self.assertEqual(status, "PENDING")
        self.assertEqual(source_status, "CORRECTED")

    def test_INT_007_missing_or_unsupported_license_is_rejected_at_ingestion(self):
        self.init()
        result = stackexchange_discover(
            self.db, "checkpoint", limit=3,
            request_json=lambda url, timeout: {
                "items": [self.stack_item(license_value="CC BY-NC-SA 4.0")]
            },
        )
        self.assertEqual(result["status"], "SUCCEEDED")
        self.assertEqual(result["skipped_items"], 1)
        with self.connect() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM source_candidates").fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 0)

    def test_INT_008_repeated_acceptance_is_idempotent(self):
        self.init()
        candidate_id = self.add_stack_candidate()
        first = self.review(candidate_id)
        second = self.review(candidate_id)
        self.assertFalse(first.get("idempotent", False))
        self.assertTrue(second["idempotent"])
        with self.connect() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 1)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM candidate_promotions").fetchone()[0], 1)

    def test_INT_009_adjudication_uses_one_immediate_transaction(self):
        self.init()
        with self.connect() as con:
            con.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Test claim','HYPOTHESIS')")
            con.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s1','https://example.org/s1','S1','ACTIVE')")
            con.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','support')")
        statements = []
        original = sqlite3.connect
        def traced_connect(path):
            con = original(path)
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys=ON")
            con.set_trace_callback(statements.append)
            return con
        with patch("tools.auren_kb.connect", side_effect=traced_connect):
            with contextlib.redirect_stdout(io.StringIO()):
                adjudicate(SimpleNamespace(db=self.db, claim="c1"))
        begin = next(i for i, sql in enumerate(statements) if sql.strip().upper() == "BEGIN IMMEDIATE")
        first_read = next(i for i, sql in enumerate(statements) if sql.lstrip().upper().startswith("SELECT"))
        self.assertLess(begin, first_read)
        self.assertTrue(any("INSERT INTO ADJUDICATIONS" in sql.upper() for sql in statements))

    def test_INT_010_retracted_sources_do_not_contribute_to_adjudication(self):
        self.init()
        with self.connect() as con:
            con.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','Test claim','HYPOTHESIS')")
            con.execute("INSERT INTO sources(source_id,canonical_url,title,status) VALUES('s1','https://example.org/s1','S1','RETRACTED')")
            con.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','p.1','support')")
        with contextlib.redirect_stdout(io.StringIO()) as output:
            adjudicate(SimpleNamespace(db=self.db, claim="c1"))
        result = json.loads(output.getvalue())
        self.assertEqual(result["verdict"], "INSUFFICIENT")
        self.assertEqual(result["active_evidence"], 0)
        self.assertEqual(result["support"], 0)

    def test_INT_011_canonical_ci_workflow_retains_all_required_gates(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        required = (
            "python -m compileall -q tools tests",
            "python -m compileall -q evaluation",
            "python tools/auren_repo_audit.py",
            "python -m unittest discover -s tests -v",
            "python evaluation/run_community_retrieval_benchmark.py",
        )
        for command in required:
            with self.subTest(command=command):
                self.assertIn(command, workflow)

    def test_INT_012_provider_paths_are_offline_deterministic_and_no_credentials_needed(self):
        self.init()
        with patch("tools.auren_community_discovery._request_json") as live_github, \\
             patch("tools.auren_stackexchange_discovery._request_json") as live_stack:
            github = github_discover(
                self.db, "offline", request_json=lambda url, timeout: {"items": [self.github_item()]},
            )
            stack = stackexchange_discover(
                self.db, "offline", request_json=lambda url, timeout: {"items": [self.stack_item()]},
            )
        self.assertEqual(github["status"], "SUCCEEDED")
        self.assertEqual(stack["status"], "SUCCEEDED")
        live_github.assert_not_called()
        live_stack.assert_not_called()
        with self.connect() as con:
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
