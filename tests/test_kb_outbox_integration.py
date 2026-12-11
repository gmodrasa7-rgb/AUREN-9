import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tools import auren_kb


class KnowledgeBaseOutboxIntegrationTests(unittest.TestCase):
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

    def test_kb_mutations_and_outbox_commit_atomically(self):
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

        with sqlite3.connect(self.db) as con:
            rows = con.execute(
                "SELECT aggregate_type,aggregate_id,aggregate_version,event_type "
                "FROM sync_outbox ORDER BY created_at,event_id").fetchall()
            integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
            foreign_keys = con.execute("PRAGMA foreign_key_check").fetchall()

        self.assertEqual(integrity, "ok")
        self.assertEqual(foreign_keys, [])
        self.assertEqual(len(rows), 5)
        by_aggregate = {}
        for aggregate_type, aggregate_id, version, event_type in rows:
            by_aggregate.setdefault((aggregate_type, aggregate_id), []).append((version, event_type))
        self.assertEqual(by_aggregate[("source", source["source_id"])], [(1, "SOURCE_UPSERT")])
        self.assertEqual(by_aggregate[("claim", claim["claim_id"])], [(1, "CLAIM_UPSERT")])
        self.assertEqual(by_aggregate[("evidence", evidence["evidence_id"])], [(1, "EVIDENCE_UPSERT")])
        self.assertEqual(by_aggregate[("adjudication", adjudication["adjudication_id"])],
                         [(1, "ADJUDICATION_UPSERT"), (2, "ADJUDICATION_UPSERT")])

    def test_duplicate_source_does_not_emit_duplicate_event(self):
        self.output(auren_kb.init_db, SimpleNamespace(db=self.db))
        args = SimpleNamespace(db=self.db, url="https://example.org/once",
            doi=None, title="One source", type="web", license=None, summary="")
        self.output(auren_kb.add_source, args)
        self.output(auren_kb.add_source, args)
        with sqlite3.connect(self.db) as con:
            count = con.execute(
                "SELECT COUNT(*) FROM sync_outbox WHERE aggregate_type='source'").fetchone()[0]
        self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
