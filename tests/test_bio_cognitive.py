import sqlite3
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import auren_bio


class BioCognitiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.temp.name) / "auren.sqlite")
        # Existing AUREN schema-v5 fixture; no private database is used.
        with sqlite3.connect(self.db) as con:
            con.execute("CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY, description TEXT NOT NULL)")
            con.executemany("INSERT INTO schema_migrations(version,description) VALUES(?,?)",
                            [(i, f"baseline v{i}") for i in range(1, 6)])
            con.execute("CREATE TABLE sources(source_id TEXT PRIMARY KEY, status TEXT NOT NULL)")
            con.execute("CREATE TABLE claims(claim_id TEXT PRIMARY KEY, epistemic_status TEXT NOT NULL)")
            con.execute("CREATE TABLE evidence(evidence_id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES claims(claim_id), source_id TEXT NOT NULL REFERENCES sources(source_id), direction TEXT NOT NULL)")
            con.execute("INSERT INTO claims VALUES('claim-1','CONFIRMED')")
            con.executemany("INSERT INTO sources VALUES(?, 'ACTIVE')", [('source-1',), ('source-2',)])
            con.executemany("INSERT INTO evidence VALUES(?,?,?,'SUPPORTS')", [('evidence-1','claim-1','source-1'), ('evidence-2','claim-1','source-2')])
        result = auren_bio.init_db(self.db)
        self.assertEqual(result["schema_version"], 6)
        self.a = auren_bio.add_node(self.db, "CONCEPT", "synaptic plasticity")
        self.b = auren_bio.add_node(self.db, "CONCEPT", "memory consolidation")
        self.edge = auren_bio.add_edge(self.db, self.a, self.b, "MAY_SUPPORT", polarity="SUPPORTIVE", weight=0.4, claim_id="claim-1")

    def tearDown(self):
        self.temp.cleanup()

    def test_unverified_or_non_independent_evidence_holds_weight(self):
        with auren_bio.connect(self.db) as con:
            con.execute("UPDATE claims SET epistemic_status='HYPOTHESIS' WHERE claim_id='claim-1'")
        unverified = auren_bio.apply_plasticity(self.db, self.edge, ["evidence-1", "evidence-2"], 0.2, "unverified claim")
        with auren_bio.connect(self.db) as con:
            con.execute("UPDATE claims SET epistemic_status='CONFIRMED' WHERE claim_id='claim-1'")
        duplicate = auren_bio.apply_plasticity(self.db, self.edge, ["evidence-1", "evidence-1"], 0.2, "duplicate refs")
        self.assertEqual(unverified["status"], "HOLD")
        self.assertEqual(duplicate["status"], "HOLD")
        self.assertEqual(auren_bio.get_edge(self.db, self.edge)["weight"], 0.4)

    def test_independent_confirmed_evidence_updates_and_records_event(self):
        result = auren_bio.apply_plasticity(self.db, self.edge, ["evidence-1", "evidence-2"], 0.2, "two source records")
        self.assertEqual(result["status"], "POTENTIATION")
        self.assertAlmostEqual(auren_bio.get_edge(self.db, self.edge)["weight"], 0.6)
        with auren_bio.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM plasticity_events WHERE edge_id=?", (self.edge,)).fetchone()[0], 1)

    def test_weight_delta_is_bounded(self):
        with self.assertRaises(ValueError):
            auren_bio.apply_plasticity(self.db, self.edge, ["evidence-1", "evidence-2"], 0.3, "too large")

    def test_migration_is_idempotent(self):
        result = auren_bio.init_db(self.db)
        self.assertEqual(result["schema_version"], 6)
        with auren_bio.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM schema_migrations WHERE version=6").fetchone()[0], 1)

    def test_plasticity_event_is_append_only(self):
        auren_bio.apply_plasticity(self.db, self.edge, ["evidence-1", "evidence-2"], 0.1, "test")
        with auren_bio.connect(self.db) as con:
            event_id = con.execute("SELECT event_id FROM plasticity_events").fetchone()[0]
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("DELETE FROM plasticity_events WHERE event_id=?", (event_id,))

    def test_resource_allocation_bounds(self):
        with self.assertRaises(ValueError):
            auren_bio.record_resource_state(self.db, "cpu-1", "CPU", 4, 5, "cores")
        auren_bio.record_resource_state(self.db, "cpu-1", "CPU", 4, 2, "cores")
        with auren_bio.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT allocated FROM resource_states WHERE resource_id='cpu-1'").fetchone()[0], 2)

    def test_fresh_database_bootstrap_and_biological_node_types(self):
        with tempfile.TemporaryDirectory() as temp:
            fresh_db = str(Path(temp) / "fresh.sqlite")
            result = auren_bio.init_db(fresh_db)
            self.assertEqual(result["schema_version"], 6)
            mitochondrion = auren_bio.add_node(fresh_db, "MITOCHONDRION", "mitochondrion")
            astrocyte = auren_bio.add_node(fresh_db, "ASTROCYTE", "astrocyte")
            with auren_bio.connect(fresh_db) as con:
                types = {row[0] for row in con.execute(
                    "SELECT node_type FROM cognitive_nodes WHERE node_id IN (?,?)",
                    (mitochondrion, astrocyte),
                )}
            self.assertEqual(types, {"MITOCHONDRION", "ASTROCYTE"})

    def test_foreign_key_and_database_integrity(self):
        with auren_bio.connect(self.db) as con:
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
