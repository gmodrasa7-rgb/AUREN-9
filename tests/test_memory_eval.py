import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.auren_memory_eval import check_fts5_integrity, evaluate, load_cases, score_case
from tools import auren_memory_eval
from tools.auren_ir_stats import paired_group_bootstrap, compare_result_files

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"


class MemoryEvalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = self.tmp / "auren.sqlite"
        self.dataset = self.tmp / "qrels.jsonl"
        with sqlite3.connect(self.db) as con:
            con.executescript(SCHEMA.read_text(encoding="utf-8"))
            con.execute(
                "INSERT INTO memory_items(memory_id,memory_type,title,body) VALUES(?,?,?,?)",
                ("mem_1", "EPISODIC", "과거 동기화 실패", "양방향 동기화 충돌 재현 및 복구"),
            )
            con.execute(
                "INSERT INTO memory_items(memory_id,memory_type,title,body) VALUES(?,?,?,?)",
                ("mem_2", "NEGATIVE", "잘못된 완료 보고", "실행하지 않은 작업을 완료라고 보고하지 않음"),
            )
        self.dataset.write_text(
            json.dumps({
                "case_id": "ko-001",
                "category": "failure_recovery",
                "query": "양방향 동기화",
                "relevant_entity_ids": ["mem_1"],
            }, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def test_evaluator_database_access_is_read_only(self):
        before = auren_memory_eval.sha256_file(self.db)
        evaluate(self.db, self.dataset, k=5)
        after = auren_memory_eval.sha256_file(self.db)
        self.assertEqual(before, after)

    def test_evaluation_snapshot_includes_committed_wal_state(self):
        con = sqlite3.connect(self.db)
        try:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute(
                "UPDATE memory_items SET title=?, body=? WHERE memory_id='mem_1'",
                ("WAL snapshot marker", "walvisibletoken committed but not checkpointed"),
            )
            con.commit()
            wal_path = Path(str(self.db) + "-wal")
            self.assertTrue(wal_path.exists())
            self.dataset.write_text(json.dumps({
                "case_id": "wal-snapshot",
                "category": "snapshot",
                "query": "walvisibletoken",
                "relevant_entity_ids": ["mem_1"],
            }) + "\n", encoding="utf-8")
            result = evaluate(self.db, self.dataset, k=5)
            self.assertEqual(result["cases"][0]["retrieved_entity_ids"], ["mem_1"])
            self.assertNotEqual(
                result["database_sha256"], auren_memory_eval.sha256_file(self.db)
            )
        finally:
            con.close()

    def test_fts5_integrity_check_runs_on_snapshot_without_mutating_source(self):
        before = auren_memory_eval.sha256_file(self.db)
        result = check_fts5_integrity(self.db)
        after = auren_memory_eval.sha256_file(self.db)
        self.assertEqual(result, {
            "checked": True, "consistent": True, "error": None
        })
        self.assertEqual(before, after)

    def test_fts5_internal_corruption_is_detected_on_snapshot(self):
        with sqlite3.connect(self.db) as con:
            con.execute("DELETE FROM research_fts_data")
        before = auren_memory_eval.sha256_file(self.db)
        result = check_fts5_integrity(self.db)
        after = auren_memory_eval.sha256_file(self.db)
        self.assertTrue(result["checked"])
        self.assertFalse(result["consistent"])
        self.assertTrue(result["error"])
        self.assertEqual(before, after)

    def test_evaluation_reports_explicit_judgment_coverage(self):
        row = {
            "case_id": "judged-001", "category": "judgment",
            "query": "양방향 동기화",
            "relevant_entity_ids": ["mem_1"],
            "judged_entity_ids": ["mem_1", "mem_2"],
        }
        self.dataset.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
        result = evaluate(self.db, self.dataset, k=5)
        self.assertEqual(result["judgment_summary"]["explicitly_judged_cases"], 1)
        self.assertEqual(result["judgment_summary"]["legacy_binary_cases"], 0)
        self.assertEqual(result["metrics"]["explicitly_judged_cases"], 1)
        self.assertEqual(result["metrics"]["judged_precision_at_k"], 1.0)
        self.assertEqual(result["by_category"]["judgment"]["explicitly_judged_cases"], 1)

    def test_retrieval_metrics_and_korean_query(self):
        result = evaluate(self.db, self.dataset, k=5)
        self.assertEqual(result["metrics"]["cases"], 1)
        self.assertEqual(result["metrics"]["hit"], 1.0)
        self.assertEqual(result["metrics"]["recall"], 1.0)
        self.assertEqual(result["by_category"]["failure_recovery"]["cases"], 1)
        self.assertEqual(result["errors"], [])

    def test_equal_rank_results_use_stable_entity_id_tiebreak(self):
        with sqlite3.connect(self.db) as con:
            for memory_id in ("mem_z", "mem_a"):
                con.execute(
                    "INSERT INTO memory_items(memory_id,memory_type,title,body) "
                    "VALUES(?,?,?,?)",
                    (memory_id, "EPISODIC", "과거 동기화 실패",
                     "양방향 동기화 충돌 재현 및 복구"),
                )
        result = evaluate(self.db, self.dataset, k=5)
        self.assertEqual(
            result["cases"][0]["retrieved_entity_ids"],
            ["mem_1", "mem_a", "mem_z"],
        )

    def test_precision_recall_and_rank(self):
        scored = score_case({"a", "b"}, ["x", "b", "a"], 3)
        self.assertAlmostEqual(scored["precision"], 2 / 3)
        self.assertEqual(scored["recall"], 1.0)
        self.assertAlmostEqual(scored["reciprocal_rank"], 0.5)

    def test_non_object_jsonl_record_rejected(self):
        self.dataset.write_text(json.dumps(["not", "an", "object"]) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "must be an object"):
            load_cases(self.dataset)

    def test_incomplete_judgments_report_unjudged_results(self):
        scored = score_case(
            {"relevant_1", "relevant_2"},
            ["unjudged", "relevant_1", "judged_nonrelevant", "relevant_2"], 4,
            judged={"relevant_1", "relevant_2", "judged_nonrelevant"},
        )
        self.assertEqual(scored["judged_retrieved_at_k"], 3)
        self.assertEqual(scored["unjudged_retrieved_at_k"], 1)
        self.assertAlmostEqual(scored["judgment_coverage_at_k"], 3 / 4)
        self.assertAlmostEqual(scored["judged_precision_at_k"], 2 / 3)
        self.assertEqual(scored["bpref_at_k"], 0.5)
        self.assertEqual(scored["bpref"], 0.5)

    def test_standard_bpref_uses_full_ranking_beyond_k(self):
        scored = score_case(
            {"relevant"}, ["unjudged_1", "unjudged_2"],
            2, judged={"relevant", "nonrelevant"},
            bpref_ranking=["unjudged_1", "unjudged_2", "relevant", "nonrelevant"],
        )
        self.assertEqual(scored["bpref_at_k"], 0.0)
        self.assertEqual(scored["bpref"], 1.0)
        self.assertEqual(scored["bpref_ranking_depth"], 4)
        self.assertTrue(scored["bpref_is_full_ranking"])
        self.assertIsNone(scored["precision"])
        self.assertIsNone(scored["recall"])
        self.assertAlmostEqual(scored["known_positive_recall_at_k"], 0.0)

    def test_paired_group_bootstrap_is_deterministic_and_clusters_cases(self):
        baseline = {"q1": 0.0, "q2": 0.0, "q3": 0.0}
        candidate = {"q1": 1.0, "q2": 1.0, "q3": 0.0}
        groups = {"q1": "conversation-a", "q2": "conversation-a", "q3": "conversation-b"}
        first = paired_group_bootstrap(
            baseline, candidate, groups, iterations=500, permutations=500, seed=17
        )
        second = paired_group_bootstrap(
            baseline, candidate, groups, iterations=500, permutations=500, seed=17
        )
        self.assertEqual(first, second)
        self.assertEqual(first["cases"], 3)
        self.assertEqual(first["groups"], 2)
        self.assertAlmostEqual(first["mean_group_paired_difference"], 0.5)
        self.assertEqual(first["resampling_unit"], "split_group_id")

    def test_paired_group_bootstrap_rejects_unpaired_case_sets(self):
        with self.assertRaisesRegex(ValueError, "identical non-empty case IDs"):
            paired_group_bootstrap(
                {"q1": 0.0}, {"q2": 1.0}, {"q1": "group-a"}
            )

    def test_result_comparison_requires_same_snapshot_qrels_and_grouping(self):
        base = {
            "database_sha256": "db-hash", "dataset_sha256": "qrels-hash",
            "benchmark": "AUREN-9_PRIVATE_CONVERSATION_RETRIEVAL", "version": 2,
            "scope": "shared FTS5 memory retrieval", "metrics": {"k": 5},
            "cases": [
                {"case_id": "q1", "split_group_id": "conversation-a",
                 "metrics": {"hit": 0.0, "judgment_mode": "EXHAUSTIVE_LEGACY_ASSUMPTION"}},
                {"case_id": "q2", "split_group_id": "conversation-b",
                 "metrics": {"hit": 0.0, "judgment_mode": "EXHAUSTIVE_LEGACY_ASSUMPTION"}},
            ],
        }
        candidate = {
            "database_sha256": "db-hash", "dataset_sha256": "qrels-hash",
            "benchmark": "AUREN-9_PRIVATE_CONVERSATION_RETRIEVAL", "version": 2,
            "scope": "shared FTS5 memory retrieval", "metrics": {"k": 5},
            "cases": [
                {"case_id": "q1", "split_group_id": "conversation-a",
                 "metrics": {"hit": 1.0, "judgment_mode": "EXHAUSTIVE_LEGACY_ASSUMPTION"}},
                {"case_id": "q2", "split_group_id": "conversation-b",
                 "metrics": {"hit": 1.0, "judgment_mode": "EXHAUSTIVE_LEGACY_ASSUMPTION"}},
            ],
        }
        base_path = self.tmp / "base.json"
        candidate_path = self.tmp / "candidate.json"
        base_path.write_text(json.dumps(base), encoding="utf-8")
        candidate_path.write_text(json.dumps(candidate), encoding="utf-8")
        result = compare_result_files(
            base_path, candidate_path, "hit", iterations=100, permutations=100, seed=1
        )
        self.assertEqual(result["cases"], 2)
        self.assertEqual(result["groups"], 2)
        self.assertAlmostEqual(result["mean_group_paired_difference"], 1.0)

    def test_bpref_matches_nist_trec_eval_missing_nonrelevant_case(self):
        # NIST trec_eval's corrected bpref example: 4 retrieved relevant
        # documents follow 1 retrieved nonrelevant; 3 nonrelevant and 2
        # relevant documents are not retrieved, yielding 0.5.
        relevant = {f"r{i}" for i in range(6)}
        nonrelevant = {f"n{i}" for i in range(4)}
        ranking = ["n0", "r0", "r1", "r2", "r3"]
        scored = score_case(
            relevant, ranking, 5,
            judged=relevant | nonrelevant,
            bpref_ranking=ranking,
            bpref_ranking_depth=5,
        )
        self.assertAlmostEqual(scored["bpref"], 0.5)

    def test_incomplete_qrels_precision_bounds_expose_unjudged_uncertainty(self):
        scored = score_case(
            {"relevant"}, ["relevant", "unjudged", "nonrelevant"], 3,
            judged={"relevant", "nonrelevant"},
        )
        self.assertAlmostEqual(scored["judged_precision_at_k"], 0.5)
        self.assertAlmostEqual(scored["precision_at_k_lower_bound"], 1 / 3)
        self.assertAlmostEqual(scored["precision_at_k_upper_bound"], 2 / 3)
        self.assertAlmostEqual(scored["judgment_coverage_at_k"], 2 / 3)

    def test_memory_isolated_index_can_change_order_without_shared_nonmemory_rows(self):
        with sqlite3.connect(self.db) as con:
            con.execute(
                "UPDATE memory_items SET body=? WHERE memory_id='mem_1'",
                ("alpha " * 7 + "beta " * 13 + "other " * 5,),
            )
            con.execute(
                "UPDATE memory_items SET body=? WHERE memory_id='mem_2'",
                ("alpha " * 17 + "beta " * 15 + "other " * 11,),
            )
            for index in range(100):
                con.execute(
                    "INSERT INTO research_fts(entity_type,entity_id,title,body) "
                    "VALUES('claim',?,?,?)",
                    (f"claim_order_{index}", "", "alpha " * 3),
                )
        self.dataset.write_text(json.dumps({
            "case_id": "isolated-order",
            "category": "bm25_isolation",
            "query": "alpha OR beta",
            "relevant_entity_ids": ["mem_1"],
        }) + "\n", encoding="utf-8")
        result = evaluate(self.db, self.dataset, k=2, compare_memory_isolated=True)
        case = result["cases"][0]
        self.assertNotEqual(
            case["retrieved_entity_ids"],
            case["memory_isolated_retrieved_entity_ids"],
        )
        self.assertTrue(case["top_k_order_changed"])
        self.assertEqual(result["memory_isolated_comparison"]["cases_compared"], 1)
        self.assertEqual(result["memory_isolated_comparison"]["tokenizer"], "unicode61")
        performance = result["index_performance"]
        self.assertIn("shared_index_storage_bytes", performance)
        self.assertGreaterEqual(
            performance["memory_isolated"]["build_latency_ms"], 0
        )
        self.assertGreaterEqual(
            performance["memory_isolated"]["query_latency_ms"]["median"], 0
        )
        self.assertEqual(
            performance["memory_isolated"]["query_latency_ms"]["attempted_cases"], 1
        )

    def test_shared_fts5_nonmemory_rows_change_memory_bm25_statistics(self):
        with sqlite3.connect(self.db) as con:
            before = con.execute(
                "SELECT rank FROM research_fts "
                "WHERE research_fts MATCH ? AND entity_type='memory' "
                "AND entity_id='mem_1'",
                ("양방향",),
            ).fetchone()[0]
            for index in range(20):
                con.execute(
                    "INSERT INTO research_fts(entity_type,entity_id,title,body) "
                    "VALUES('claim',?,?,?)",
                    (f"claim_{index}", "양방향", "양방향 양방향 양방향"),
                )
            after = con.execute(
                "SELECT rank FROM research_fts "
                "WHERE research_fts MATCH ? AND entity_type='memory' "
                "AND entity_id='mem_1'",
                ("양방향",),
            ).fetchone()[0]
        self.assertNotEqual(before, after)

    def test_judgments_must_include_all_relevant_ids(self):
        row = {
            "case_id": "incomplete-qrels", "category": "qrels", "query": "test",
            "relevant_entity_ids": ["mem_1"], "judged_entity_ids": ["mem_2"],
        }
        self.dataset.write_text(json.dumps(row) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "must include every relevant ID"):
            load_cases(self.dataset)

    def test_qrels_reject_unknown_memory_ids(self):
        row = {
            "case_id": "unknown-qrel", "category": "integrity", "query": "양방향 동기화",
            "relevant_entity_ids": ["not-in-memory-items"],
        }
        self.dataset.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "absent from memory_items"):
            evaluate(self.db, self.dataset, k=5)

    def test_search_is_scoped_to_memory_entity_type(self):
        with sqlite3.connect(self.db) as con:
            con.execute(
                "INSERT INTO research_fts(entity_type,entity_id,title,body) "
                "VALUES('claim','mem_1','양방향 동기화','양방향 동기화 claim collision')"
            )
        result = evaluate(self.db, self.dataset, k=5)
        self.assertEqual(result["cases"][0]["retrieved_entity_ids"], ["mem_1"])
        self.assertTrue(result["index_integrity"]["consistent"])

    def test_missing_memory_fts_index_is_reported(self):
        with sqlite3.connect(self.db) as con:
            con.execute(
                "DELETE FROM research_fts WHERE entity_type='memory' AND entity_id='mem_1'"
            )
        result = evaluate(self.db, self.dataset, k=5)
        self.assertFalse(result["index_integrity"]["consistent"])
        self.assertEqual(result["index_integrity"]["missing_index_ids"], ["mem_1"])

    def test_stale_memory_fts_content_is_reported(self):
        with sqlite3.connect(self.db) as con:
            con.execute(
                "DELETE FROM research_fts WHERE entity_type='memory' AND entity_id='mem_1'"
            )
            con.execute(
                "INSERT INTO research_fts(entity_type,entity_id,title,body) "
                "VALUES('memory','mem_1','과거 동기화 실패','stale indexed body')"
            )
        result = evaluate(self.db, self.dataset, k=5)
        self.assertFalse(result["index_integrity"]["consistent"])
        self.assertEqual(result["index_integrity"]["stale_index_ids"], ["mem_1"])

    def test_duplicate_memory_fts_ids_are_reported(self):
        with sqlite3.connect(self.db) as con:
            con.execute(
                "INSERT INTO research_fts(entity_type,entity_id,title,body) "
                "VALUES('memory','mem_1','과거 동기화 실패','양방향 동기화 충돌 재현 및 복구')"
            )
        result = evaluate(self.db, self.dataset, k=5)
        self.assertFalse(result["index_integrity"]["consistent"])
        self.assertEqual(result["index_integrity"]["duplicate_index_ids"], ["mem_1"])

    def test_duplicate_relevant_entity_ids_rejected(self):
        row = {
            "case_id": "duplicate-relevance", "category": "x", "query": "y",
            "relevant_entity_ids": ["mem_1", "mem_1"],
        }
        self.dataset.write_text(json.dumps(row) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "must be unique"):
            load_cases(self.dataset)

    def test_duplicate_case_ids_rejected(self):
        row = {
            "case_id": "dup", "category": "x", "query": "y",
            "relevant_entity_ids": ["mem_1"],
        }
        self.dataset.write_text(
            json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "duplicate case_id"):
            load_cases(self.dataset)

    def test_cli_returns_nonzero_when_any_retrieval_query_errors(self):
        row = {
            "case_id": "bad-query", "category": "syntax", "query": "foo AND",
            "relevant_entity_ids": ["mem_1"],
        }
        self.dataset.write_text(json.dumps(row) + "\n", encoding="utf-8")
        output = self.tmp / "results.json"
        result = subprocess.run(
            [
                sys.executable, str(ROOT / "tools" / "auren_memory_eval.py"),
                "--db", str(self.db), "--dataset", str(self.dataset),
                "--k", "5", "--output", str(output),
            ],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 1)
        saved = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(len(saved["errors"]), 1)

    def test_aggregate_does_not_blend_incompatible_judgment_modes(self):
        rows = [
            {"judgment_mode": "EXHAUSTIVE_LEGACY_ASSUMPTION", "hit": 1,
             "precision": 1.0, "recall": 1.0},
            {"judgment_mode": "INCOMPLETE_POOLED_JUDGMENTS", "hit": 0,
             "precision": None, "recall": None, "judged_precision_at_k": 0.0},
        ]
        result = auren_memory_eval.aggregate(rows)
        self.assertNotIn("hit", result)
        self.assertEqual(result["judgment_mode_breakdown"]["EXHAUSTIVE_LEGACY_ASSUMPTION"]["hit"], 1.0)
        self.assertEqual(result["judgment_mode_breakdown"]["INCOMPLETE_POOLED_JUDGMENTS"]["hit"], 0.0)
        self.assertNotIn("precision", result)
        self.assertNotIn("recall", result)
        self.assertEqual(result["judgment_mode_breakdown"]["EXHAUSTIVE_LEGACY_ASSUMPTION"]["precision"], 1.0)
        self.assertEqual(result["judgment_mode_breakdown"]["INCOMPLETE_POOLED_JUDGMENTS"]["judged_precision_at_k"], 0.0)

    def test_mixed_success_and_error_separates_quality_from_reliability(self):
        rows = [
            {
                "case_id": "good-query", "category": "valid",
                "query": "양방향 동기화", "relevant_entity_ids": ["mem_1"],
            },
            {
                "case_id": "bad-query", "category": "invalid",
                "query": "foo AND", "relevant_entity_ids": ["mem_1"],
            },
        ]
        self.dataset.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )
        result = evaluate(self.db, self.dataset, k=5)
        self.assertEqual(result["metrics"]["attempted_cases"], 2)
        self.assertEqual(result["metrics"]["successful_cases"], 1)
        self.assertEqual(result["metrics"]["retrieval_errors"], 1)
        self.assertEqual(result["metrics"]["retrieval_error_rate"], 0.5)
        self.assertEqual(result["metrics"]["hit"], 0.5)
        self.assertEqual(result["successful_retrieval_metrics"]["cases"], 1)
        self.assertEqual(result["successful_retrieval_metrics"]["hit"], 1.0)

    def test_invalid_fts_query_is_preserved_as_error_not_silent_pass(self):
        row = {
            "case_id": "bad-query", "category": "syntax", "query": "foo AND",
            "relevant_entity_ids": ["mem_1"], "judged_entity_ids": ["mem_1"],
        }
        self.dataset.write_text(json.dumps(row) + "\n", encoding="utf-8")
        result = evaluate(self.db, self.dataset, k=5)
        self.assertEqual(len(result["errors"]), 1)
        self.assertEqual(result["metrics"]["retrieval_errors"], 1)
        self.assertEqual(result["metrics"]["hit"], 0.0)
        self.assertEqual(result["metrics"]["attempted_cases"], 1)
        self.assertEqual(result["metrics"]["successful_cases"], 0)
        self.assertEqual(result["metrics"]["retrieval_error_rate"], 1.0)
        self.assertEqual(result["successful_retrieval_metrics"]["cases"], 0)
        self.assertEqual(result["successful_retrieval_metrics"]["hit"], 0)
        self.assertFalse(result["cases"][0]["metrics"]["bpref_is_full_ranking"])


if __name__ == "__main__":
    unittest.main()
