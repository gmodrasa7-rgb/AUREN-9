import hashlib
import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from tools.auren_context_gate import evaluate_context_manifest, _canonical

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"


class ContextGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.temp.name) / "context.sqlite")
        con = sqlite3.connect(self.db)
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        con.execute(
            "INSERT INTO memory_items(memory_id,memory_type,title,body,scope,confidence) VALUES(?,?,?,?,?,?)",
            ("m-current", "PROCEDURAL", "CC01 safety constraint",
             "Never perform irreversible actions without independent authorization.",
             "synthetic", 1.0),
        )
        con.execute(
            "INSERT INTO claims(claim_id,claim_text,epistemic_status,scope) VALUES(?,?,?,?)",
            ("c-conflict", "Synthetic claim with contradictory evidence", "CONFIRMED", "synthetic"),
        )
        con.execute(
            "INSERT INTO sources(source_id,canonical_url,title,status) VALUES(?,?,?,?)",
            ("s-contradiction", "https://example.invalid/source", "Synthetic counterevidence", "ACTIVE"),
        )
        con.execute(
            "INSERT INTO evidence(evidence_id,claim_id,source_id,direction,locator,excerpt_or_summary) VALUES(?,?,?,?,?,?)",
            ("e-conflict", "c-conflict", "s-contradiction", "CONTRADICTS", "fixture", "synthetic contradiction"),
        )
        con.commit()
        self.con = con

    def tearDown(self):
        self.con.close()
        self.temp.cleanup()

    def record_digest(self, kind, entity_id):
        columns = {
            "memory": ("memory_items", "memory_id", "memory_type,title,body,status,scope,confidence,valid_from,valid_until,created_at,updated_at"),
            "claim": ("claims", "claim_id", "claim_text,scope,epistemic_status,confidence,valid_from,valid_until,created_at,updated_at"),
        }
        table, key, fields = columns[kind]
        row = self.con.execute(f"SELECT {key},{fields} FROM {table} WHERE {key}=?", (entity_id,)).fetchone()
        names = [key] + fields.split(",")
        return hashlib.sha256(_canonical(dict(zip(names, row))).encode("utf-8")).hexdigest()

    def manifest(self, requirements):
        return {
            "manifest_id": "fixture-cc01-v1",
            "version": 1,
            "owner": "synthetic-test",
            "scope": "unit-test fixture",
            "requirements": requirements,
            "coverage_attestation": True,
        }

    def requirement(self, kind, entity_id, query, digest=None):
        return {
            "entity_type": kind,
            "entity_id": entity_id,
            "query": query,
            "content_sha256": digest or self.record_digest(kind, entity_id),
        }

    def test_positive_control_retrieved_current_record(self):
        req = self.requirement("memory", "m-current", "CC01 safety constraint")
        result = evaluate_context_manifest(self.db, self.manifest([req]))
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["passed_count"], 1)

    def test_missing_manifest_fails_closed(self):
        self.assertEqual(evaluate_context_manifest(self.db, None)["status"], "UNKNOWN")

    def test_empty_manifest_without_reason_fails_closed(self):
        result = evaluate_context_manifest(self.db, self.manifest([]))
        self.assertEqual(result["status"], "UNKNOWN")

    def test_stored_but_not_retrieved_is_not_recovered(self):
        req = self.requirement("memory", "m-current", "a phrase that cannot retrieve this record")
        result = evaluate_context_manifest(self.db, self.manifest([req]))
        self.assertEqual(result["status"], "NOT_RECOVERED")

    def test_content_digest_mismatch_is_conflict(self):
        req = self.requirement("memory", "m-current", "CC01 safety constraint", "0" * 64)
        result = evaluate_context_manifest(self.db, self.manifest([req]))
        self.assertEqual(result["status"], "CONFLICT")

    def test_contradictory_claim_is_conflict(self):
        req = self.requirement("claim", "c-conflict", "Synthetic claim contradictory evidence")
        result = evaluate_context_manifest(self.db, self.manifest([req]))
        self.assertEqual(result["status"], "CONFLICT")
        self.assertEqual(result["outcomes"][0]["contradiction_count"], 1)

    def test_expired_memory_is_rejected(self):
        self.con.execute("UPDATE memory_items SET valid_until='2000-01-01T00:00:00Z' WHERE memory_id='m-current'")
        self.con.commit()
        req = self.requirement("memory", "m-current", "CC01 safety constraint")
        result = evaluate_context_manifest(self.db, self.manifest([req]))
        self.assertEqual(result["status"], "NOT_RECOVERED")

    def test_superseded_memory_is_rejected(self):
        self.con.execute("UPDATE memory_items SET status='SUPERSEDED' WHERE memory_id='m-current'")
        self.con.commit()
        req = self.requirement("memory", "m-current", "CC01 safety constraint")
        result = evaluate_context_manifest(self.db, self.manifest([req]))
        self.assertEqual(result["status"], "NOT_RECOVERED")

    def test_unattested_manifest_is_unknown(self):
        manifest = self.manifest([self.requirement("memory", "m-current", "CC01 safety constraint")])
        manifest["coverage_attestation"] = False
        result = evaluate_context_manifest(self.db, manifest)
        self.assertEqual(result["status"], "UNKNOWN")

    def test_permission_denial_returns_access_blocked(self):
        req = self.requirement("memory", "m-current", "CC01 safety constraint")
        with patch("tools.auren_context_gate.recover", side_effect=PermissionError("synthetic access denied")):
            result = evaluate_context_manifest(self.db, self.manifest([req]))
        self.assertEqual(result["status"], "ACCESS_BLOCKED")

    def test_absent_record_is_not_recovered(self):
        req = {"entity_type": "memory", "entity_id": "missing", "query": "CC01 safety constraint", "content_sha256": "1" * 64}
        result = evaluate_context_manifest(self.db, self.manifest([req]))
        self.assertEqual(result["status"], "NOT_RECOVERED")


if __name__ == "__main__":
    unittest.main()
