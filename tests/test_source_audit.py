import sqlite3, tempfile, unittest, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class SourceAuditTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.NamedTemporaryFile(suffix='.sqlite'); self.db=sqlite3.connect(self.tmp.name)
  self.db.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
  self.db.execute("INSERT INTO sources(source_id,canonical_url,title) VALUES('s1','https://example.org/1','Source 1')")
  self.db.execute("INSERT INTO sources(source_id,canonical_url,title) VALUES('s2','https://example.org/2','Source 2')")
  self.db.commit()
 def tearDown(self):
  self.db.close(); self.tmp.close()
 def test_source_lineage_and_snapshot_tables_exist(self):
  names={r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
  self.assertTrue({'source_relations','source_snapshots','source_status_checks'} <= names)
 def test_append_only_relation_and_snapshot(self):
  self.db.execute("INSERT INTO source_relations(relation_id,from_source_id,to_source_id,relation_type) VALUES('r1','s1','s2','SAME_STUDY_REPORT')")
  digest=hashlib.sha256(b'paper metadata').hexdigest()
  self.db.execute("INSERT INTO source_snapshots(snapshot_id,source_id,snapshot_kind,content_hash,content_length) VALUES('p1','s1','METADATA',?,14)",(digest,))
  self.db.commit()
  with self.assertRaises(sqlite3.IntegrityError): self.db.execute("DELETE FROM source_relations WHERE relation_id='r1'")
  with self.assertRaises(sqlite3.IntegrityError): self.db.execute("UPDATE source_snapshots SET notes='changed' WHERE snapshot_id='p1'")
 def test_status_observation_does_not_mutate_source(self):
  self.db.execute("INSERT INTO source_status_checks(check_id,source_id,provider,observed_status) VALUES('c1','s1','manual','RETRACTED')")
  self.db.commit()
  self.assertEqual(self.db.execute("SELECT status FROM sources WHERE source_id='s1'").fetchone()[0],'ACTIVE')
  self.assertEqual(self.db.execute("SELECT reviewer_decision FROM source_status_checks WHERE check_id='c1'").fetchone()[0],'PENDING')
  with self.assertRaises(sqlite3.IntegrityError): self.db.execute("UPDATE source_status_checks SET observed_status='ACTIVE' WHERE check_id='c1'")
  with self.assertRaises(sqlite3.IntegrityError): self.db.execute("UPDATE source_status_checks SET check_id='c2' WHERE check_id='c1'")
  self.db.execute("UPDATE source_status_checks SET reviewer_decision='REJECTED',reviewed_at='2026-12-03T00:00:00Z' WHERE check_id='c1'")
  self.assertEqual(self.db.execute("SELECT reviewer_decision FROM source_status_checks WHERE check_id='c1'").fetchone()[0],'REJECTED')
  with self.assertRaises(sqlite3.IntegrityError):
   self.db.execute("UPDATE source_status_checks SET reviewer_decision='ACCEPTED',reviewed_at='2026-12-03T00:01:00Z' WHERE check_id='c1'")
if __name__=='__main__': unittest.main()
