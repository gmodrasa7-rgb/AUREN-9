import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools import auren_kb, auren_discovery, auren_community_discovery


class OutboxIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.temp.name) / "auren.sqlite")

    def tearDown(self):
        self.temp.cleanup()

    def output(self, fn, args):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            fn(args)
        return json.loads(stream.getvalue())

    def rows(self):
        con = sqlite3.connect(self.db)
        try:
            return con.execute(
                """SELECT aggregate_type,aggregate_id,aggregate_version,event_type
                   FROM sync_outbox ORDER BY created_at,event_id"""
            ).fetchall()
        finally:
            con.close()

    def test_kb_mutations_write_outbox_in_same_transaction(self):
        self.output(auren_kb.init_db, SimpleNamespace(db=self.db))
        source = self.output(auren_kb.add_source, SimpleNamespace(
            db=self.db, url="https://example.org/paper", doi="10.0000/example",
            title="Example paper", type="academic", license="CC-BY",
            summary="A test source"))
        claim = self.output(auren_kb.add_claim, SimpleNamespace(
            db=self.db, text="Example claim", scope="test",
            status="UNVERIFIED", confidence=0.5))
        evidence = self.output(auren_kb.add_evidence, SimpleNamespace(
            db=self.db, claim=claim["claim_id"], source=source["source_id"],
            direction="SUPPORTS", locator="p. 1", summary="Evidence",
            method="inspection", limitations="test only"))
        adjudication = self.output(auren_kb.adjudicate, SimpleNamespace(
            db=self.db, claim=claim["claim_id"]))
        self.output(auren_kb.review_adjudication, SimpleNamespace(
            db=self.db, id=adjudication["adjudication_id"],
            decision="ACCEPTED", reason="test review"))
        rows = self.rows()
        self.assertEqual(len(rows), 5)
        by_type = {}
        for aggregate_type, aggregate_id, version, event_type in rows:
            by_type.setdefault((aggregate_type, aggregate_id), []).append((version, event_type))
        self.assertEqual(by_type[("source", source["source_id"])], [(1, "SOURCE_UPSERT")])
        self.assertEqual(by_type[("claim", claim["claim_id"])], [(1, "CLAIM_UPSERT")])
        self.assertEqual(by_type[("evidence", evidence["evidence_id"])], [(1, "EVIDENCE_UPSERT")])
        self.assertEqual(by_type[("adjudication", adjudication["adjudication_id"])],
                         [(1, "ADJUDICATION_UPSERT"), (2, "ADJUDICATION_UPSERT")])

    def test_academic_discovery_run_and_review_actions_emit_events(self):
        auren_discovery.ensure_db(self.db)
        items = [
            {"provider": "openalex", "provider_id": "W1", "doi": "10.0000/w1",
             "title": "Paper 1", "url": "https://doi.org/10.0000/w1",
             "year": "2026", "authors": "A Author", "abstract": "A1", "raw": {"id": "W1"}},
            {"provider": "openalex", "provider_id": "W2", "doi": "10.0000/w2",
             "title": "Paper 2", "url": "https://doi.org/10.0000/w2",
             "year": "2026", "authors": "B Author", "abstract": "A2", "raw": {"id": "W2"}},
        ]
        with patch.object(auren_discovery, "openalex", return_value=items):
            self.output(auren_discovery.run, SimpleNamespace(
                db=self.db, provider="openalex", query="test", limit=2, timeout=5))
        con = sqlite3.connect(self.db)
        try:
            candidate_ids = [r[0] for r in con.execute(
                "SELECT candidate_id FROM source_candidates ORDER BY provider_id")]
        finally:
            con.close()
        self.output(auren_discovery.accept_candidate, SimpleNamespace(
            db=self.db, candidate_id=candidate_ids[0]))
        self.output(auren_discovery.reject_candidate, SimpleNamespace(
            db=self.db, candidate_id=candidate_ids[1]))
        rows = self.rows()
        run_versions = [r[2] for r in rows if r[0] == "ingestion_run"]
        self.assertEqual(run_versions, [1, 2])
        for candidate_id in candidate_ids:
            versions = [r[2] for r in rows if r[0] == "source_candidate" and r[1] == candidate_id]
            self.assertEqual(versions, [1, 2])
        self.assertEqual(len([r for r in rows if r[0] == "source"]), 1)

    def test_community_discovery_run_emits_events(self):
        auren_community_discovery.ensure_db(self.db)
        item = auren_community_discovery.candidate(
            "hackernews", "123", "A public engineering discussion",
            "https://news.ycombinator.com/item?id=123",
            published="2026-12-08T00:00:00Z", authors="tester",
            abstract="public metadata", raw={"points": 3})
        with patch.dict(auren_community_discovery.PROVIDERS,
                        {"hackernews": lambda query, limit, timeout: [item]}):
            self.output(auren_community_discovery.run, SimpleNamespace(
                db=self.db, provider="hackernews", query="test",
                limit=1, timeout=5, output=""))
        rows = self.rows()
        self.assertEqual([r[2] for r in rows if r[0] == "ingestion_run"], [1, 2])
        self.assertEqual([r[2] for r in rows if r[0] == "source_candidate"], [1])


if __name__ == "__main__":
    unittest.main()
