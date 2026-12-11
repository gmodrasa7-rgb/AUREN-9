import json
import tempfile
import unittest
from pathlib import Path
from tools.auren_ir_stats import paired_group_bootstrap, compare_result_files


class IRStatsValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=Path(tempfile.mkdtemp()); self.base=self.tmp/"base.json"; self.candidate=self.tmp/"candidate.json"
        self.doc={"benchmark":"AUREN-9_PRIVATE_CONVERSATION_RETRIEVAL","version":2,
          "database_sha256":"db-sha","dataset_sha256":"qrels-sha","scope":"shared FTS5 memory retrieval","metrics":{"k":5},
          "cases":[
            {"case_id":"q1","split_group_id":"g1","metrics":{"hit":0.0,"judgment_mode":"EXHAUSTIVE_LEGACY_ASSUMPTION"},
             "memory_isolated_metrics":{"hit":0.0,"judgment_mode":"EXHAUSTIVE_LEGACY_ASSUMPTION"}},
            {"case_id":"q2","split_group_id":"g1","metrics":{"hit":0.0,"judgment_mode":"EXHAUSTIVE_LEGACY_ASSUMPTION"},
             "memory_isolated_metrics":{"hit":1.0,"judgment_mode":"EXHAUSTIVE_LEGACY_ASSUMPTION"}},
            {"case_id":"q3","split_group_id":"g2","metrics":{"hit":0.0,"judgment_mode":"EXHAUSTIVE_LEGACY_ASSUMPTION"},
             "memory_isolated_metrics":{"hit":1.0,"judgment_mode":"EXHAUSTIVE_LEGACY_ASSUMPTION"}}]}
        self.cand=json.loads(json.dumps(self.doc))
        for row in self.cand["cases"]: row["metrics"]["hit"]=1.0
        self.write()
    def write(self):
        self.base.write_text(json.dumps(self.doc),encoding="utf-8")
        self.candidate.write_text(json.dumps(self.cand),encoding="utf-8")
    def test_rejects_cutoff_mismatch(self):
        self.cand["metrics"]["k"]=10; self.write()
        with self.assertRaisesRegex(ValueError,"cutoff K differs"): compare_result_files(self.base,self.candidate,"hit")
    def test_rejects_mixed_modes_without_stratification(self):
        self.doc["cases"][0]["metrics"]["judgment_mode"]="INCOMPLETE_POOLED_JUDGMENTS"
        self.cand["cases"][0]["metrics"]["judgment_mode"]="INCOMPLETE_POOLED_JUDGMENTS"; self.write()
        with self.assertRaisesRegex(ValueError,"mixed judgment modes"): compare_result_files(self.base,self.candidate,"hit")
    def test_explicit_mode_selects_homogeneous_subset(self):
        self.doc["cases"][0]["metrics"]["judgment_mode"]="INCOMPLETE_POOLED_JUDGMENTS"
        self.cand["cases"][0]["metrics"]["judgment_mode"]="INCOMPLETE_POOLED_JUDGMENTS"; self.write()
        r=compare_result_files(self.base,self.candidate,"hit",judgment_mode="EXHAUSTIVE_LEGACY_ASSUMPTION")
        self.assertEqual(r["cases"],2); self.assertEqual(r["groups"],2)
    def test_rejects_paired_case_judgment_mode_mismatch(self):
        self.cand["cases"][0]["metrics"]["judgment_mode"]="INCOMPLETE_POOLED_JUDGMENTS"; self.write()
        with self.assertRaisesRegex(ValueError,"judgment modes differ within paired"):
            compare_result_files(self.base,self.candidate,"hit")
    def test_rejects_single_group(self):
        with self.assertRaisesRegex(ValueError,"at least 2 independent groups"):
            paired_group_bootstrap({"q1":0,"q2":0},{"q1":1,"q2":1},{"q1":"g","q2":"g"})
    def test_exact_sign_flip(self):
        r=paired_group_bootstrap({"q1":0,"q2":0},{"q1":1,"q2":1},{"q1":"g1","q2":"g2"},iterations=100)
        self.assertEqual(r["permutation_method"],"exact_group_sign_flip"); self.assertEqual(r["permutations_evaluated"],4)
    def test_group_weighted_estimand_is_explicit(self):
        r=paired_group_bootstrap({"q1":0,"q2":0,"q3":0},{"q1":1,"q2":1,"q3":0},
          {"q1":"large","q2":"large","q3":"small"},iterations=100)
        self.assertEqual(r["estimand"],"unweighted_mean_of_group_mean_paired_differences")
        self.assertAlmostEqual(r["mean_group_paired_difference"],.5)
    def test_shared_vs_isolated_index_comparison(self):
        r=compare_result_files(self.base,self.candidate,"hit",baseline_index="shared",candidate_index="memory-isolated")
        self.assertEqual(r["baseline_index"],"shared"); self.assertEqual(r["candidate_index"],"memory-isolated")
    def test_incomplete_qrels_reject_hit_as_inferential_metric(self):
        for doc in (self.doc,self.cand):
            for row in doc["cases"]:
                row["metrics"]["judgment_mode"]="INCOMPLETE_POOLED_JUDGMENTS"
        self.write()
        with self.assertRaisesRegex(ValueError,"only with bpref"):
            compare_result_files(self.base,self.candidate,"hit")
    def test_incomplete_qrels_bpref_requires_full_ranking(self):
        for doc in (self.doc,self.cand):
            for row in doc["cases"]:
                row["metrics"]["judgment_mode"]="INCOMPLETE_POOLED_JUDGMENTS"
                row["metrics"]["bpref"]=0.5
                row["metrics"]["bpref_is_full_ranking"]=False
        self.write()
        with self.assertRaisesRegex(ValueError,"complete retrieval ranking"):
            compare_result_files(self.base,self.candidate,"bpref")
    def test_rejects_nonfinite_scores(self):
        self.cand["cases"][0]["metrics"]["hit"]=float("nan"); self.write()
        with self.assertRaisesRegex(ValueError,"not finite"): compare_result_files(self.base,self.candidate,"hit")


if __name__=="__main__": unittest.main()
