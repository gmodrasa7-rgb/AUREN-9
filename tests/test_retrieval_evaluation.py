import importlib.util, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('auren_eval',ROOT/'tools'/'auren_eval.py')
ev=importlib.util.module_from_spec(spec);spec.loader.exec_module(ev)
class RetrievalEvaluationTests(unittest.TestCase):
 def test_ranked_retrieval_and_contradiction_metrics(self):
  case={'query_id':'q1','gold_relevant':['a','b'],'retrieved':['x','a','b'],'gold_contradictions':['b'],'retrieved_contradictions':['b']}
  result=ev.score(case,3)
  self.assertAlmostEqual(result['precision_at_k'],2/3)
  self.assertEqual(result['recall_at_k'],1.0)
  self.assertEqual(result['contradiction_recall'],1.0)
  self.assertAlmostEqual(result['reciprocal_rank'],0.5)
 def test_unjudged_contradiction_is_not_zero_recall(self):
  result=ev.score({'gold_relevant':[],'retrieved':['a'],'gold_contradictions':[]},5)
  self.assertIsNone(result['recall_at_k'])
  self.assertIsNone(result['contradiction_recall'])
 def test_independence_citation_and_claim_metrics(self):
  case={'query_id':'q2','gold_relevant':['a','b'],'retrieved':['a','a','b'],
        'source_cluster_by_id':{'a':'study-1','b':'study-1'},
        'gold_citation_pairs':[{'claim_id':'c1','source_id':'a'},{'claim_id':'c2','source_id':'b'}],
        'retrieved_citation_pairs':[{'claim_id':'c1','source_id':'a'}],
        'gold_claim_labels':{'c1':'SUPPORTED','c2':'CONTRADICTED'},
        'predicted_claim_labels':{'c1':'SUPPORTED','c2':'SUPPORTED'}}
  result=ev.score(case,3)
  self.assertEqual(result['retrieved_unique_count'],2)
  self.assertAlmostEqual(result['source_independence_ratio'],0.5)
  self.assertEqual(result['citation_precision'],1.0)
  self.assertEqual(result['citation_recall'],0.5)
  self.assertEqual(result['claim_label_accuracy'],0.5)
 def test_unlabelled_evidence_metrics_are_null(self):
  result=ev.score({'retrieved':['a']},5)
  self.assertIsNone(result['source_independence_ratio'])
  self.assertIsNone(result['citation_precision'])
  self.assertIsNone(result['claim_label_accuracy'])
 def test_partial_source_cluster_coverage_is_explicit(self):
  case={'retrieved':['a','b','c'],'source_cluster_by_id':{'a':'study-1'}}
  result=ev.score(case,3)
  self.assertEqual(result['source_cluster_label_coverage_at_k'],1/3)
  self.assertEqual(result['source_cluster_labelled_count_at_k'],1)
  self.assertEqual(result['source_cluster_unlabelled_count_at_k'],2)
  self.assertIsNone(result['source_independence_ratio'])
  self.assertEqual(result['source_independence_ratio_labeled'],1.0)
  self.assertIsNone(result['claim_label_coverage'])

 def test_partial_claim_label_coverage_is_explicit(self):
  case={'gold_claim_labels':{'c1':'SUPPORTED','c2':'REFUTED'},
        'predicted_claim_labels':{'c1':'SUPPORTED','extra':'MIXED'}}
  result=ev.score(case,10)
  self.assertEqual(result['claim_label_accuracy'],0.5)
  self.assertEqual(result['claim_label_accuracy_on_judged'],1.0)
  self.assertEqual(result['claim_label_coverage'],0.5)
  self.assertEqual(result['missing_claim_label_count'],1)
  self.assertEqual(result['unexpected_claim_label_count'],1)

 def test_union_claim_accuracy_penalizes_missing_and_unexpected_predictions(self):
  case={'gold_claim_labels':{'c1':'SUPPORTED','c2':'REFUTED'},
        'predicted_claim_labels':{'c1':'SUPPORTED','extra':'MIXED'}}
  result=ev.score(case,10)
  self.assertEqual(result['claim_label_accuracy_on_judged'],1.0)
  self.assertEqual(result['claim_label_accuracy'],0.5)
  self.assertAlmostEqual(result['claim_label_accuracy_union'],1/3)

 def test_empty_cases(self):
  result=ev.evaluate([],10)
  self.assertEqual(result['case_count'],0)
  self.assertIsNone(result['macro_metrics']['recall_at_k'])
if __name__=='__main__':unittest.main()
