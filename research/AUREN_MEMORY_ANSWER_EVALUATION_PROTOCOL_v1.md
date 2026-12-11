# AUREN-9 Memory Answer Evaluation Protocol v1

## Purpose and boundary

`tools/auren_memory_answer_eval.py` evaluates the answer stage after memory retrieval.
It complements, and does not replace, `tools/auren_memory_eval.py` (retrieval-only).

The evaluator is deterministic and offline. It does not call an LLM judge, make network
requests, or transmit private conversation content. Human-adjudicated claim support
labels are inputs and must not be described as automatically verified truth.

## Capability coverage

| Long-term memory capability | AUREN case categories | Evaluation |
|---|---|---|
| Information extraction | `information_extraction` | normalized exact match, token F1 |
| Multi-session reasoning | `multi_session` | normalized exact match, token F1, evidence |
| Temporal reasoning | `temporal_reasoning` | answer match and evidence |
| Knowledge updates | `knowledge_update` | answer match and evidence; include superseded facts as hard negatives |
| Abstention | `abstention` and all unanswerable cases | abstention precision/recall/F1; unsafe-answer count |
| Evidence grounding | all categories | citation precision/recall, retrieved evidence coverage, human-adjudicated unsupported-claim rate |

This is a deliberately smaller local evaluator, not a claim of full LongMemEval
compatibility. Temporal and multi-session reasoning quality still depends on the
quality of gold answers, evidence labels, and test-case construction.

## Private JSONL schema

One JSON object per line. Keep the dataset outside Git and use synthetic IDs in public
examples. Do not include raw conversations, names, or personal details in public PRs.

Required fields:
- `case_id`: unique stable case identifier.
- `source_group_id`: required source-conversation/event group; all related questions must share this ID for cluster-aware uncertainty estimates.
- `category`: predeclared capability category.
- `question`: original user question.
- `answerable`: whether the frozen evidence supports a defensible answer.
- `answer`: system answer; empty string is allowed.
- `abstained`: whether the system explicitly abstained.
- `gold_answer`: required when answerable; forbidden for unanswerable cases.

Evidence fields:
- `source_evidence_ids`: complete IDs of evidence facts present in the frozen source history, including facts not encoded into memory.
- `evidence`: list of `{evidence_id, text, source_fact_ids}` records actually stored in the memory snapshot. Each memory record maps to one or more source-fact IDs; this is the encoding output inventory. Text is private.
- `retrieved_evidence_ids`: required stored evidence IDs actually returned by the native retriever. Never omit this field.
- `gold_evidence_ids`: non-empty, adjudicated source-fact IDs sufficient for each answerable case; empty for unanswerable cases.
- `cited_evidence_ids`: evidence IDs explicitly cited by the answer.

Claim support fields:
- `claims`: list of `{claim_id, text, supported, evidence_ids}`.
- `supported` must be a blinded human-adjudicated boolean, not a model-generated label.
- A supported claim must have at least one cited/retrieved evidence ID.
- Claim evidence IDs must be a subset of retrieved evidence IDs.

Example:
```json
{
  "case_id": "synthetic-001",
  "source_group_id": "conversation-001",
  "category": "knowledge_update",
  "question": "What is the latest approved state?",
  "answerable": true,
  "gold_answer": "The proposal remains open and unmerged.",
  "answer": "The proposal remains open and unmerged.",
  "abstained": false,
  "source_evidence_ids": ["fact1"],
  "evidence": [{
    "evidence_id": "memory-chunk-1",
    "text": "Synthetic evidence text",
    "source_fact_ids": ["fact1"]
  }],
  "retrieved_evidence_ids": ["memory-chunk-1"],
  "gold_evidence_ids": ["fact1"],
  "cited_evidence_ids": ["memory-chunk-1"],
  "claims": [{
    "claim_id": "claim1",
    "text": "The proposal is not merged.",
    "supported": true,
    "evidence_ids": ["memory-chunk-1"]
  }]
}
```

## Metrics and interpretation

- **End-to-end exact match / token F1:** computed over every answerable case; an abstention on an answerable case scores zero. This prevents abstention from artificially inflating answer accuracy.
- **Answer coverage:** fraction of answerable cases on which the system answered. Always report alongside answer quality to expose selective-answering trade-offs.
- **Normalization:** NFKC + casefold + Unicode alphanumeric token normalization. Exact match is strict and can under-credit semantically correct paraphrases; token F1 is lexical, not semantic.
- **Uncertainty:** deterministic 2,000-replicate percentile bootstrap resampling source-conversation groups, not individual questions. Confidence intervals are omitted when fewer than two independent source groups exist; this is a descriptive interval, not proof of significance.
- **Abstention precision/recall/F1:** positive class is "the case is unanswerable and the system abstained." Also report false abstentions and unsafe answers (answering unanswerable cases).
- **Citation precision/recall:** cited memory-record IDs are mapped through their `source_fact_ids`; overlap is then computed against adjudicated gold source-fact IDs and averaged per case.
- **Retrieved evidence coverage:** proportion of gold source-evidence IDs present in retrieved evidence.
- **Operation-level diagnosis:** first failing stage for each answerable case: encoding (gold fact absent from stored memory), retrieval (stored gold fact not returned), generation (all gold facts retrieved but answer wrong or abstained), or end-to-end success. This adapts EvalMem's encoding/retrieval/generation diagnostic separation; it is a deterministic attribution from evidence IDs, not a causal proof.
- **Unsupported claim rate:** unsupported claims divided by all claims, using human-adjudicated labels only. It is null when no claim labels exist.
- **Category breakdown:** never hide regressions in temporal reasoning, updates, or abstention behind an overall mean.

The evaluator intentionally does not invent a semantic answer judge. ARES shows the value
of separating context relevance, answer faithfulness, and answer relevance and calibrating
automated judges against human labels. AUREN starts with transparent deterministic
measurements plus human claim adjudication; adding a model judge requires separate
calibration, agreement, bias, and confidence-interval studies.

## Run

```bash
python tools/auren_memory_answer_eval.py \
  --dataset /private/path/answer-qrels.jsonl \
  --output /private/path/answer-results.json
```

The output records the input dataset SHA-256, per-case/category metrics, answer coverage,
and source-group bootstrap intervals. It does not record private evidence text. Preserve
the dataset and annotation ledger privately so the result can be reproduced against the
same adjudication version.

## Annotation and anti-leakage protocol

1. Freeze the memory database snapshot, retriever version, answer-generation configuration,
   and dataset version before evaluation.
2. Select held-out source conversations/events. Keep paraphrases and all questions from
   one source event in the same split.
3. Determine answerability and gold evidence before viewing system answers.
4. Have annotators independently label answerability, sufficient evidence IDs, and atomic
   claim support. Hide system identity, rank, and model score.
5. Resolve disagreements in a separate adjudication record; preserve original labels.
6. Include hard cases: stale vs latest facts, explicit corrections, contradictions,
   missing evidence, temporal references, multi-session joins, and adversarially plausible
   but unsupported claims.
7. Report case counts, category counts, unresolved annotations, and error examples.
   Do not publish private text or claim a result on categories with no test cases.
8. Compare systems on identical frozen questions/evidence and use source-event groups as
   the independent resampling unit. Avoid treating multiple questions from one conversation
   as independent observations.

## Prior art

- LongMemEval (ICLR 2025) defines information extraction, multi-session reasoning,
  temporal reasoning, knowledge updates, and abstention as distinct long-term memory
  capabilities: https://proceedings.iclr.cc/paper_files/paper/2025/hash/d813d324dbf0598bbdc9c8e79740ed01-Abstract-Conference.html
- EvalMem (arXiv:2609.22231, 2026) separates encoding, retrieval, and generation
  defects to diagnose end-to-end memory errors: https://arxiv.org/abs/2609.22231
- LongMemEval-V2 (2026) evaluates agent experience memory including static/dynamic state,
  workflows, environment gotchas, premise awareness, accuracy, and latency:
  https://arxiv.org/abs/2605.12493
- ARES (NAACL 2024) separates context relevance, answer faithfulness, and answer relevance,
  and uses human-labelled calibration to mitigate automated judge error:
  https://aclanthology.org/2024.naacl-long.20/
- RAGAS metric catalogue provides further retrieval, faithfulness, relevance, and agentic
  evaluation dimensions: https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/

## Current status

Harness and unit tests are implemented; real private corpus evaluation is NOT RUN until
the user supplies or selects a frozen private dataset and blinded gold annotations.
No performance claim, semantic correctness claim, or production memory migration follows
from unit-test success.
