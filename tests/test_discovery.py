import sqlite3,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class DiscoverySchemaTests(unittest.TestCase):
 def test_candidate_queue_deduplicates_and_keeps_review_pending(self):
  with tempfile.NamedTemporaryFile(suffix='.sqlite') as f:
   c=sqlite3.connect(f.name); c.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
   row=('cand1','openalex','https://openalex.org/W1','10.1234/example','A paper','https://doi.org/10.1234/example','2026','','abstract','{}')
   c.execute('INSERT OR IGNORE INTO source_candidates(candidate_id,provider,provider_id,doi,title,landing_url,published_at,authors,abstract,raw_json) VALUES(?,?,?,?,?,?,?,?,?,?)',row)
   c.execute('INSERT OR IGNORE INTO source_candidates(candidate_id,provider,provider_id,doi,title,landing_url,published_at,authors,abstract,raw_json) VALUES(?,?,?,?,?,?,?,?,?,?)',('cand2',)+row[1:])
   self.assertEqual(c.execute('SELECT COUNT(*) FROM source_candidates').fetchone()[0],1)
   self.assertEqual(c.execute('SELECT review_status FROM source_candidates').fetchone()[0],'PENDING')
   c.execute("INSERT INTO ingestion_runs(run_id,provider,query,status,requested_limit) VALUES('r1','openalex','test','SUCCEEDED',5)")
   self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
   c.close()
if __name__=='__main__': unittest.main()
