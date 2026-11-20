import sqlite3,tempfile,unittest
from pathlib import Path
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
if __name__=='__main__': unittest.main()
