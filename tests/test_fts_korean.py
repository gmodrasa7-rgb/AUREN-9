"""Behavioral baseline for Korean FTS5 tokenizers.

These tests characterize SQLite tokenizer behavior; they do not claim that
either tokenizer is a complete Korean morphological search solution.
"""
import sqlite3
import unittest


class KoreanFTSBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        try:
            self.con.execute(
                "CREATE VIRTUAL TABLE unicode_docs USING fts5(body, tokenize='unicode61')"
            )
            self.con.execute(
                "CREATE VIRTUAL TABLE trigram_docs USING fts5(body, tokenize='trigram')"
            )
        except sqlite3.OperationalError as exc:
            self.con.close()
            self.skipTest(f"SQLite FTS5 tokenizer unavailable: {exc}")

        self.text = "인공지능 지능체의 자발적 공존 연구"
        self.con.execute("INSERT INTO unicode_docs(body) VALUES(?)", (self.text,))
        self.con.execute("INSERT INTO trigram_docs(body) VALUES(?)", (self.text,))

    def tearDown(self):
        if self.con:
            self.con.close()

    def count(self, table, query):
        return self.con.execute(
            f"SELECT count(*) FROM {table} WHERE {table} MATCH ?", (query,)
        ).fetchone()[0]

    def test_unicode61_matches_whole_tokens_not_arbitrary_substrings(self):
        self.assertEqual(self.count("unicode_docs", "인공지능"), 1)
        self.assertEqual(self.count("unicode_docs", "공존"), 1)
        self.assertEqual(self.count("unicode_docs", "지능체"), 0)

    def test_trigram_matches_three_character_substrings(self):
        self.assertEqual(self.count("trigram_docs", "지능체"), 1)
        self.assertEqual(self.count("trigram_docs", "자발적"), 1)

    def test_trigram_does_not_match_two_character_query(self):
        self.assertEqual(self.count("trigram_docs", "공존"), 0)
        self.assertEqual(self.count("trigram_docs", "지능"), 0)

    def test_both_tokenizers_retrieve_exact_full_term(self):
        self.assertEqual(self.count("unicode_docs", "인공지능"), 1)
        self.assertEqual(self.count("trigram_docs", "인공지능"), 1)


if __name__ == "__main__":
    unittest.main()
