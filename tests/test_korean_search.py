import sqlite3
import unittest

from tools.auren_search import search_research_fts


class KoreanPrefixSearchTests(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        self.con.row_factory = sqlite3.Row
        self.con.execute("CREATE VIRTUAL TABLE research_fts USING fts5(entity_type UNINDEXED, entity_id UNINDEXED, title, body, tokenize='unicode61')")
        self.con.execute(
            "INSERT INTO research_fts(entity_type,entity_id,title,body) VALUES(?,?,?,?)",
            ("memory", "mem_ko", "동기화가 실패했다", "복구 절차를 기록함"),
        )

    def tearDown(self):
        self.con.close()

    def test_korean_particle_and_ending_fallback(self):
        rows, strategy = search_research_fts(self.con, "동기화 실패", 5)
        self.assertEqual([row["entity_id"] for row in rows], ["mem_ko"])
        self.assertEqual(strategy, "korean_prefix_fallback")

    def test_exact_match_keeps_priority(self):
        rows, strategy = search_research_fts(self.con, "동기화가 실패했다", 5)
        self.assertEqual([row["entity_id"] for row in rows], ["mem_ko"])
        self.assertEqual(strategy, "exact")

    def test_fts_syntax_error_is_not_rewritten(self):
        with self.assertRaises(sqlite3.OperationalError):
            search_research_fts(self.con, "foo AND", 5)

    def test_limit_must_be_positive(self):
        with self.assertRaises(ValueError):
            search_research_fts(self.con, "동기화", 0)


if __name__ == "__main__":
    unittest.main()
