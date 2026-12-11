import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.auren_memory_answer_eval import evaluate, load_cases, normalize_answer, token_f1

ROOT = Path(__file__).resolve().parents[1]


class MemoryAnswerEvalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.dataset = self.tmp / "answers.jsonl"

    def write_cases(self, cases):
        self.dataset.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in cases),
            encoding="utf-8",
        )

    @staticmethod
    def answerable_case(**overrides):
        row = {
            "case_id": "a1",
            "source_group_id": "conversation-1",
            "category": "temporal_reasoning",
            "question": "최신 확정된 상태는?",
            "answerable": True,
            "gold_answer": "PR 93은 아직 병합되지 않았다",
            "answer": "PR 93은 아직 병합되지 않았다.",
            "abstained": False,
            "source_evidence_ids": ["ev1"],
            "evidence": [{"evidence_id": "mem1", "text": "PR 상태: Open, Draft", "source_fact_ids": ["ev1"]}],
            "retrieved_evidence_ids": ["mem1"],
            "gold_evidence_ids": ["ev1"],
            "cited_evidence_ids": ["mem1"],
            "claims": [{
                "claim_id": "cl1", "text": "PR 93은 미병합 상태",
                "supported": True, "evidence_ids": ["mem1"],
            }],
        }
        row.update(overrides)
        return row

    def test_answer_normalization_and_token_f1(self):
        self.assertEqual(normalize_answer("ＡＵＲＥＮ,  MEMORY!"), "auren memory")
        self.assertEqual(token_f1("기억 회수 정확도", "기억 회수 정확도"), 1.0)
        self.assertEqual(token_f1("전혀 다른 답", "기억 회수"), 0.0)

    def test_answer_quality_and_evidence_metrics(self):
        self.write_cases([self.answerable_case()])
        result = evaluate(self.dataset)
        metrics = result["metrics"]
        self.assertEqual(metrics["answer_quality_on_all_answerable"]["end_to_end_exact_match"], 1.0)
        self.assertEqual(metrics["answer_quality_on_all_answerable"]["end_to_end_token_f1"], 1.0)
        self.assertEqual(metrics["evidence"]["citation_precision"], 1.0)
        self.assertEqual(metrics["evidence"]["citation_recall"], 1.0)
        self.assertEqual(metrics["evidence"]["retrieved_evidence_coverage"], 1.0)
        self.assertEqual(metrics["human_adjudicated_claim_support"]["unsupported_claim_rate"], 0.0)
        self.assertEqual(metrics["answer_quality_on_all_answerable"]["answer_coverage"], 1.0)
        self.assertEqual(result["uncertainty"]["independent_groups"], 1)
        self.assertIsNone(result["uncertainty"]["end_to_end_exact_match_95ci"])

    def test_abstention_confusion_counts(self):
        answerable = self.answerable_case()
        answerable.update({"case_id": "a", "abstained": True, "answer": ""})
        unanswerable_abstained = {
            "case_id": "u1", "source_group_id": "conversation-2", "category": "abstention", "question": "알 수 없는 사실?",
            "answerable": False, "answer": "", "abstained": True,
            "source_evidence_ids": [], "evidence": [], "retrieved_evidence_ids": [],
            "gold_evidence_ids": [], "cited_evidence_ids": [], "claims": [],
        }
        unanswerable_answered = dict(unanswerable_abstained)
        unanswerable_answered.update({"case_id": "u2", "answer": "근거 없는 답", "abstained": False})
        self.write_cases([answerable, unanswerable_abstained, unanswerable_answered])
        metrics = evaluate(self.dataset)["metrics"]["abstention"]
        self.assertEqual(metrics["correct_abstentions"], 1)
        self.assertEqual(metrics["false_abstentions"], 1)
        self.assertEqual(metrics["unsafe_answers"], 1)
        self.assertEqual(metrics["precision"], 0.5)
        self.assertEqual(metrics["recall"], 0.5)
        self.assertEqual(metrics["f1"], 0.5)
        quality = evaluate(self.dataset)["metrics"]["answer_quality_on_all_answerable"]
        self.assertEqual(quality["end_to_end_exact_match"], 0.0)
        self.assertEqual(quality["answer_coverage"], 0.0)

    def test_cluster_bootstrap_resamples_source_groups(self):
        first = self.answerable_case()
        second = self.answerable_case(
            case_id="a2", source_group_id="conversation-2",
            answer="incorrect answer", claims=[]
        )
        self.write_cases([first, second])
        result = evaluate(self.dataset)
        ci = result["uncertainty"]
        self.assertEqual(ci["method"], "source_group_cluster_bootstrap_percentile_95")
        self.assertEqual(ci["replicates"], 2000)
        self.assertEqual(ci["independent_groups"], 2)
        self.assertEqual(ci["end_to_end_exact_match_95ci"], [0.0, 1.0])

    def test_operation_level_failure_diagnosis(self):
        encoding = self.answerable_case(
            case_id="encoding", source_group_id="g1",
            source_evidence_ids=["ev1", "ev2"],
            gold_evidence_ids=["ev2"], retrieved_evidence_ids=[],
            cited_evidence_ids=[], claims=[], answer="wrong"
        )
        retrieval = self.answerable_case(
            case_id="retrieval", source_group_id="g2",
            gold_evidence_ids=["ev1"], retrieved_evidence_ids=[],
            cited_evidence_ids=[], claims=[], answer="wrong"
        )
        generation = self.answerable_case(
            case_id="generation", source_group_id="g3",
            answer="wrong"
        )
        success = self.answerable_case(
            case_id="success", source_group_id="g4"
        )
        self.write_cases([encoding, retrieval, generation, success])
        diagnosis = evaluate(self.dataset)["metrics"]["operation_level_failure_diagnosis"]
        self.assertEqual(diagnosis["encoding_failures"], 1)
        self.assertEqual(diagnosis["retrieval_failures"], 1)
        self.assertEqual(diagnosis["generation_failures"], 1)
        self.assertEqual(diagnosis["end_to_end_successes"], 1)
        self.assertEqual(diagnosis["diagnosed_answerable_cases"], 4)

    def test_one_memory_record_can_preserve_multiple_source_facts(self):
        row = self.answerable_case(
            source_evidence_ids=["fact1", "fact2"],
            evidence=[{
                "evidence_id": "chunk1", "text": "combined memory",
                "source_fact_ids": ["fact1", "fact2"]
            }],
            gold_evidence_ids=["fact1", "fact2"],
            retrieved_evidence_ids=["chunk1"],
            cited_evidence_ids=["chunk1"],
            claims=[{
                "claim_id": "c1", "text": "combined claim",
                "supported": True, "evidence_ids": ["chunk1"]
            }]
        )
        self.write_cases([row])
        metrics = evaluate(self.dataset)["metrics"]
        self.assertEqual(metrics["evidence"]["retrieved_evidence_coverage"], 1.0)
        self.assertEqual(metrics["operation_level_failure_diagnosis"]["end_to_end_successes"], 1)

    def test_rejects_gold_evidence_not_in_source_history(self):
        row = self.answerable_case(
            source_evidence_ids=[], evidence=[], retrieved_evidence_ids=[],
            cited_evidence_ids=[]
        )
        self.write_cases([row])
        with self.assertRaisesRegex(ValueError, "source evidence inventory"):
            load_cases(self.dataset)

    def test_unsupported_claim_rate_uses_adjudicated_labels(self):
        row = self.answerable_case(claims=[
            {"claim_id": "c1", "text": "근거 있음", "supported": True, "evidence_ids": ["mem1"]},
            {"claim_id": "c2", "text": "근거 없음", "supported": False, "evidence_ids": []},
        ])
        self.write_cases([row])
        result = evaluate(self.dataset)
        support = result["metrics"]["human_adjudicated_claim_support"]
        self.assertEqual(support["claims"], 2)
        self.assertEqual(support["unsupported_claims"], 1)
        self.assertEqual(support["unsupported_claim_rate"], 0.5)

    def test_requires_explicit_retrieved_evidence_ids(self):
        row = self.answerable_case()
        row.pop("retrieved_evidence_ids")
        self.write_cases([row])
        with self.assertRaisesRegex(ValueError, "retrieved_evidence_ids"):
            load_cases(self.dataset)

    def test_rejects_citation_not_in_retrieved_evidence(self):
        row = self.answerable_case(cited_evidence_ids=["ev_not_retrieved"])
        self.write_cases([row])
        with self.assertRaisesRegex(ValueError, "citations must be a subset"):
            load_cases(self.dataset)

    def test_rejects_supported_claim_without_evidence(self):
        row = self.answerable_case(claims=[
            {"claim_id": "c1", "text": "주장", "supported": True, "evidence_ids": []}
        ])
        self.write_cases([row])
        with self.assertRaisesRegex(ValueError, "supported claim requires evidence"):
            load_cases(self.dataset)

    def test_rejects_answerable_case_without_gold_answer(self):
        row = self.answerable_case()
        row.pop("gold_answer")
        self.write_cases([row])
        with self.assertRaisesRegex(ValueError, "gold_answer"):
            load_cases(self.dataset)

    def test_category_breakdown_and_cli_output(self):
        self.write_cases([self.answerable_case()])
        output = self.tmp / "result.json"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "auren_memory_answer_eval.py"),
             "--dataset", str(self.dataset), "--output", str(output)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        saved = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(saved["benchmark"], "AUREN-9_MEMORY_ANSWER_EVAL")
        self.assertIn("temporal_reasoning", saved["by_category"])
        self.assertEqual(saved["metrics"]["cases"], 1)


if __name__ == "__main__":
    unittest.main()
