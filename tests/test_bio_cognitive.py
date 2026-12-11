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
        result = auren_bio.init_db(self.db)
        self.assertEqual(result["schema_version"], 6)
        self.a = auren_bio.add_node(self.db, "CONCEPT", "synaptic plasticity")
        self.b = auren_bio.add_node(self.db, "CONCEPT", "memory consolidation")
        self.edge = auren_bio.add_edge(self.db, self.a, self.b, "MAY_SUPPORT", weight=0.4)

    def tearDown(self):
        self.temp.cleanup()

    def test_unverified_or_non_independent_evidence_holds_weight(self):
        unverified = auren_bio.apply_plasticity(self.db, self.edge, ["paper-a", "paper-b"], "UNVERIFIED", 2, 0.2, "unverified sources")
        duplicate = auren_bio.apply_plasticity(self.db, self.edge, ["paper-a", "paper-a"], "CONFIRMED", 2, 0.2, "duplicate refs")
        self.assertEqual(unverified["status"], "HOLD")
        self.assertEqual(duplicate["status"], "HOLD")
        self.assertEqual(auren_bio.get_edge(self.db, self.edge)["weight"], 0.4)

    def test_independent_confirmed_evidence_updates_and_records_event(self):
        result = auren_bio.apply_plasticity(self.db, self.edge, ["study-a", "study-b"], "CONFIRMED", 2, 0.2, "independent corroboration")
        self.assertEqual(result["status"], "POTENTIATION")
        self.assertAlmostEqual(auren_bio.get_edge(self.db, self.edge)["weight"], 0.6)
        with auren_bio.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM plasticity_events WHERE edge_id=?", (self.edge,)).fetchone()[0], 1)

    def test_weight_delta_is_bounded(self):
        with self.assertRaises(ValueError):
            auren_bio.apply_plasticity(self.db, self.edge, ["s1", "s2"], "CONFIRMED", 2, 0.3, "too large")

    def test_migration_is_idempotent(self):
        result = auren_bio.init_db(self.db)
        self.assertEqual(result["schema_version"], 6)
        with auren_bio.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM schema_migrations WHERE version=6").fetchone()[0], 1)

    def test_plasticity_event_is_append_only(self):
        auren_bio.apply_plasticity(self.db, self.edge, ["s1", "s2"], "CONFIRMED", 2, 0.1, "test")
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

    def test_foreign_key_and_database_integrity(self):
        with auren_bio.connect(self.db) as con:
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
