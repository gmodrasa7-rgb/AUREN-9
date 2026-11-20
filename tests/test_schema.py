import contextlib,io,sqlite3,tempfile,unittest
from argparse import Namespace
from pathlib import Path
from tools.auren_kb import init_db
ROOT=Path(__file__).resolve().parents[1]
class SchemaTests(unittest.TestCase):
 def test_schema_integrity_fts_foreign_keys_and_append_only_log(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as f:
   c=sqlite3.connect(f.name); c.execute('PRAGMA foreign_keys=ON'); c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
   c.execute("INSERT INTO sources(source_id,canonical_url,title,abstract_or_summary) VALUES('s1','https://example.org/paper','Research title','persistent memory retrieval')")
   c.execute("INSERT INTO claims(claim_id,claim_text,epistemic_status) VALUES('c1','persistent memory improves continuity','HYPOTHESIS')")
   c.execute("INSERT INTO evidence(evidence_id,claim_id,source_id,direction,excerpt_or_summary) VALUES('e1','c1','s1','SUPPORTS','example evidence')")
   self.assertEqual(len(c.execute("SELECT entity_id FROM research_fts WHERE research_fts MATCH 'persistent'").fetchall()),2)
   self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
   self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
   self.assertEqual(c.execute('SELECT COUNT(*) FROM schema_migrations WHERE version=4').fetchone()[0],1)
   self.assertIsNotNone(c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='candidate_promotions'").fetchone())
   c.execute("INSERT INTO change_events(event_id,entity_type,entity_id,action) VALUES('x1','claim','c1','TEST')")
   with self.assertRaises(sqlite3.IntegrityError): c.execute("DELETE FROM change_events WHERE event_id='x1'")
   c.close()
 def test_init_refuses_conflicting_v4_history_without_writes(self):
  with tempfile.TemporaryDirectory() as temp:
   path=Path(temp)/'conflict.sqlite'
   c=sqlite3.connect(path)
   c.execute('CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY,description TEXT NOT NULL)')
   c.execute("INSERT INTO schema_migrations(version,description) VALUES(1,'Initial AUREN schema: provenance, claims, evidence, memory, task state, evaluation and FTS5')")
   c.execute("INSERT INTO schema_migrations(version,description) VALUES(2,'Add bounded source discovery candidates and ingestion run audit records')")
   c.execute("INSERT INTO schema_migrations(version,description) VALUES(3,'Add auditable claim-evidence adjudication proposals; no automatic truth promotion')")
   c.execute("INSERT INTO schema_migrations(version,description) VALUES(4,'Different feature lineage also called schema v4')")
   c.execute('CREATE TABLE sentinel(value TEXT)')
   c.execute("INSERT INTO sentinel VALUES('preserve-me')")
   c.commit()
   before=list(c.iterdump()); c.close()
   with contextlib.redirect_stdout(io.StringIO()):
    with self.assertRaises(SystemExit):
     init_db(Namespace(db=str(path)))
   c=sqlite3.connect(path)
   self.assertEqual(list(c.iterdump()),before)
   self.assertEqual(c.execute("SELECT value FROM sentinel").fetchone()[0],'preserve-me')
   self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='candidate_promotions'").fetchone())
   c.close()

 def test_init_refuses_unversioned_existing_database_without_writes(self):
  with tempfile.TemporaryDirectory() as temp:
   path=Path(temp)/'unversioned.sqlite'
   c=sqlite3.connect(path)
   c.execute('CREATE TABLE legacy_data(value TEXT)')
   c.execute("INSERT INTO legacy_data VALUES('keep')")
   c.commit()
   before=list(c.iterdump()); c.close()
   with contextlib.redirect_stdout(io.StringIO()):
    with self.assertRaises(SystemExit):
     init_db(Namespace(db=str(path)))
   c=sqlite3.connect(path)
   self.assertEqual(list(c.iterdump()),before)
   c.close()

 def test_init_accepts_known_v3_history_and_upgrades_idempotently(self):
  with tempfile.TemporaryDirectory() as temp:
   path=Path(temp)/'v3.sqlite'
   schema=(ROOT/'database/schema.sql').read_text(encoding='utf-8')
   marker='\nCREATE TABLE IF NOT EXISTS candidate_promotions'
   self.assertIn(marker,schema)
   c=sqlite3.connect(path)
   c.executescript(schema.split(marker,1)[0])
   c.execute("INSERT INTO sources(source_id,canonical_url,title) VALUES('s1','https://example.org/s1','kept')")
   c.commit()
   c.close()
   for _ in range(2):
    with contextlib.redirect_stdout(io.StringIO()):
     init_db(Namespace(db=str(path)))
   c=sqlite3.connect(path)
   self.assertEqual(c.execute("SELECT title FROM sources WHERE source_id='s1'").fetchone()[0],'kept')
   self.assertEqual(c.execute("SELECT COUNT(*) FROM schema_migrations WHERE version=4").fetchone()[0],1)
   self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
   c.close()

if __name__=='__main__': unittest.main()
