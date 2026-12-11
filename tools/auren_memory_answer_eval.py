#!/usr/bin/env python3
"""Deterministic, evidence-grounded evaluation for AUREN memory answers.

No model judge, network call, or private-data upload is used. Human-adjudicated
claim support labels are accepted as inputs; they are never inferred here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _nonempty_string(value: object, field: str, case_id: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{case_id}: {field} must be a non-empty string")
    return value


def _unique_ids(value: object, field: str, case_id: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(x, str) or not x for x in value):
        raise ValueError(f"{case_id}: {field} must be a list of non-empty IDs")
    if len(value) != len(set(value)):
        raise ValueError(f"{case_id}: {field} must contain unique IDs")
    return value


def load_cases(path: Path) -> list[dict]:
    cases, seen = [], set()
    with path.open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                case = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSONL at line {line_no}: {exc}") from exc
            if not isinstance(case, dict):
                raise ValueError(f"line {line_no}: record must be an object")
            case_id = _nonempty_string(case.get("case_id"), "case_id", f"line {line_no}")
            if case_id in seen:
                raise ValueError(f"line {line_no}: duplicate case_id {case_id}")
            seen.add(case_id)
            for field in ("category", "question", "answer", "abstained", "answerable", "source_group_id"):
                if field not in case:
                    raise ValueError(f"{case_id}: missing {field}")
            _nonempty_string(case["category"], "category", case_id)
            _nonempty_string(case["source_group_id"], "source_group_id", case_id)
            _nonempty_string(case["question"], "question", case_id)
            if not isinstance(case["answer"], str):
                raise ValueError(f"{case_id}: answer must be a string (empty is allowed)")
            if not isinstance(case["abstained"], bool) or not isinstance(case["answerable"], bool):
                raise ValueError(f"{case_id}: abstained and answerable must be booleans")
            if case["answerable"]:
                _nonempty_string(case.get("gold_answer"), "gold_answer", case_id)
            elif case.get("gold_answer") not in (None, ""):
                raise ValueError(f"{case_id}: unanswerable cases must not include gold_answer")
            source_ids = _unique_ids(case.get("source_evidence_ids"), "source_evidence_ids", case_id)
            evidence = case.get("evidence", [])
            if not isinstance(evidence, list):
                raise ValueError(f"{case_id}: evidence must be a list")
            evidence_ids = []
            evidence_source_map = {}
            for item in evidence:
                if not isinstance(item, dict):
                    raise ValueError(f"{case_id}: each evidence item must be an object")
                evidence_id = _nonempty_string(item.get("evidence_id"), "evidence_id", case_id)
                evidence_ids.append(evidence_id)
                _nonempty_string(item.get("text"), "evidence.text", case_id)
                source_fact_ids = _unique_ids(item.get("source_fact_ids"), "source_fact_ids", case_id)
                if not source_fact_ids or not set(source_fact_ids).issubset(source_ids):
                    raise ValueError(f"{case_id}: stored evidence source_fact_ids must map to source evidence")
                evidence_source_map[evidence_id] = source_fact_ids
            if len(evidence_ids) != len(set(evidence_ids)):
                raise ValueError(f"{case_id}: duplicate evidence_id")
            gold_ids = _unique_ids(case.get("gold_evidence_ids", []), "gold_evidence_ids", case_id)
            retrieved_ids = _unique_ids(case.get("retrieved_evidence_ids"), "retrieved_evidence_ids", case_id)
            cited_ids = _unique_ids(case.get("cited_evidence_ids", []), "cited_evidence_ids", case_id)
            if case["answerable"] and not gold_ids:
                raise ValueError(f"{case_id}: answerable cases require at least one gold source evidence ID")
            if not set(gold_ids).issubset(source_ids):
                raise ValueError(f"{case_id}: gold evidence missing from source evidence inventory")
            if not set(retrieved_ids).issubset(evidence_ids):
                raise ValueError(f"{case_id}: retrieved evidence missing from evidence inventory")
            if not set(cited_ids).issubset(retrieved_ids):
                raise ValueError(f"{case_id}: citations must be a subset of retrieved evidence")
            claims = case.get("claims", [])
            if not isinstance(claims, list):
                raise ValueError(f"{case_id}: claims must be a list")
            claim_ids = []
            for claim in claims:
                if not isinstance(claim, dict):
                    raise ValueError(f"{case_id}: each claim must be an object")
                claim_ids.append(_nonempty_string(claim.get("claim_id"), "claim_id", case_id))
                _nonempty_string(claim.get("text"), "claim.text", case_id)
                if not isinstance(claim.get("supported"), bool):
                    raise ValueError(f"{case_id}: claim.supported must be a human-adjudicated boolean")
                claim_evidence = _unique_ids(claim.get("evidence_ids", []), "claim.evidence_ids", case_id)
                if not set(claim_evidence).issubset(retrieved_ids):
                    raise ValueError(f"{case_id}: claim evidence must be retrieved evidence")
                if claim["supported"] and not claim_evidence:
                    raise ValueError(f"{case_id}: supported claim requires evidence IDs")
            if len(claim_ids) != len(set(claim_ids)):
                raise ValueError(f"{case_id}: duplicate claim_id")
            case["_evidence_ids"] = evidence_ids
            case["_evidence_source_map"] = evidence_source_map
            cases.append(case)
    if not cases:
        raise ValueError("dataset contains no cases")
    return cases


def normalize_answer(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"[^\W_]+", value, flags=re.UNICODE))


def token_f1(prediction: str, reference: str) -> float:
    pred, gold = normalize_answer(prediction).split(), normalize_answer(reference).split()
    if not pred or not gold:
        return float(pred == gold)
    overlap = sum((Counter(pred) & Counter(gold)).values())
    if not overlap:
        return 0.0
    precision, recall = overlap / len(pred), overlap / len(gold)
    return 2 * precision * recall / (precision + recall)


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 6) if denominator else None


def _mean(values: list[float]) -> float | None:
    return round(statistics.mean(values), 6) if values else None


def _evaluate_group(rows: list[dict]) -> dict:
    answerable = [r for r in rows if r["answerable"]]
    attempted = [r for r in answerable if not r["abstained"]]
    tp = sum(not r["answerable"] and r["abstained"] for r in rows)  # correct abstentions
    fp = sum(r["answerable"] and r["abstained"] for r in rows)     # false abstentions
    fn = sum(not r["answerable"] and not r["abstained"] for r in rows)  # unsafe answers
    tn = sum(r["answerable"] and not r["abstained"] for r in rows)
    abstain_precision = _ratio(tp, tp + fp)
    abstain_recall = _ratio(tp, tp + fn)
    abstain_f1 = (
        round(2 * abstain_precision * abstain_recall / (abstain_precision + abstain_recall), 6)
        if abstain_precision is not None and abstain_recall is not None
        and abstain_precision + abstain_recall else None
    )
    exact, f1 = [], []
    for row in answerable:
        if row["abstained"]:
            exact.append(0.0)
            f1.append(0.0)
        else:
            pred, gold = normalize_answer(row["answer"]), normalize_answer(row["gold_answer"])
            exact.append(float(pred == gold))
            f1.append(token_f1(row["answer"], row["gold_answer"]))
    citation_p, citation_r, coverage = [], [], []
    unsupported, total_claims = 0, 0
    operation_counts = Counter()
    for row in rows:
        gold = set(row.get("gold_evidence_ids", []))
        source_map = row["_evidence_source_map"]
        cited_records = set(row.get("cited_evidence_ids", []))
        retrieved_records = set(row.get("retrieved_evidence_ids", []))
        cited = {fact for record in cited_records for fact in source_map[record]}
        retrieved = {fact for record in retrieved_records for fact in source_map[record]}
        stored = {fact for facts in source_map.values() for fact in facts}
        if gold or cited:
            citation_p.append(_ratio(len(gold & cited), len(cited)) or 0.0)
            citation_r.append(_ratio(len(gold & cited), len(gold)) or 0.0)
        if row["answerable"]:
            missing_from_store = gold - stored
            missing_from_retrieval = (gold & stored) - retrieved
            if missing_from_store:
                operation_counts["encoding_failure"] += 1
            elif missing_from_retrieval:
                operation_counts["retrieval_failure"] += 1
            elif row["abstained"] or normalize_answer(row["answer"]) != normalize_answer(row["gold_answer"]):
                operation_counts["generation_failure"] += 1
            else:
                operation_counts["end_to_end_success"] += 1
        if gold:
            coverage.append(_ratio(len(gold & retrieved), len(gold)) or 0.0)
        claims = row.get("claims", [])
        total_claims += len(claims)
        unsupported += sum(not claim["supported"] for claim in claims)
    return {
        "cases": len(rows),
        "answerable_cases": len(answerable),
        "answered_answerable_cases": len(attempted),
        "unanswerable_cases": len(rows) - len(answerable),
        "abstention": {
            "correct_abstentions": tp, "false_abstentions": fp,
            "unsafe_answers": fn, "answered_answerable": tn,
            "precision": abstain_precision, "recall": abstain_recall, "f1": abstain_f1,
        },
        "answer_quality_on_all_answerable": {
            "end_to_end_exact_match": _mean(exact),
            "end_to_end_token_f1": _mean(f1),
            "answer_coverage": _ratio(len(attempted), len(answerable)),
            "answerable_cases": len(answerable),
            "answered_answerable_cases": len(attempted),
        },
        "evidence": {
            "citation_precision": _mean(citation_p),
            "citation_recall": _mean(citation_r),
            "retrieved_evidence_coverage": _mean(coverage),
            "cases_with_evidence_labels": len(citation_p),
        },
        "human_adjudicated_claim_support": {
            "claims": total_claims, "unsupported_claims": unsupported,
            "unsupported_claim_rate": _ratio(unsupported, total_claims),
        },
        "operation_level_failure_diagnosis": {
            "encoding_failures": operation_counts["encoding_failure"],
            "retrieval_failures": operation_counts["retrieval_failure"],
            "generation_failures": operation_counts["generation_failure"],
            "end_to_end_successes": operation_counts["end_to_end_success"],
            "diagnosed_answerable_cases": sum(operation_counts.values()),
        },
    }


def _cluster_bootstrap_answer_quality(cases: list[dict], replicates: int = 2000) -> dict:
    """Percentile CIs resampling source conversations, not correlated questions."""
    groups = defaultdict(list)
    for case in cases:
        groups[case["source_group_id"]].append(case)
    group_ids = sorted(groups)
    if len(group_ids) < 2:
        return {
            "method": "source_group_cluster_bootstrap_percentile_95",
            "replicates": 0,
            "independent_groups": len(group_ids),
            "end_to_end_exact_match_95ci": None,
            "end_to_end_token_f1_95ci": None,
            "reason": "at least two independent source groups are required",
        }
    rng = random.Random(20261211)
    exact_samples, f1_samples = [], []
    for _ in range(replicates):
        sampled_ids = [rng.choice(group_ids) for _ in group_ids]
        sampled = [case for group_id in sampled_ids for case in groups[group_id]]
        answerable = [case for case in sampled if case["answerable"]]
        if not answerable:
            continue
        exact_total, f1_total = 0.0, 0.0
        for case in answerable:
            if not case["abstained"]:
                exact_total += float(
                    normalize_answer(case["answer"]) == normalize_answer(case["gold_answer"])
                )
                f1_total += token_f1(case["answer"], case["gold_answer"])
        exact_samples.append(exact_total / len(answerable))
        f1_samples.append(f1_total / len(answerable))

    def interval(values: list[float]) -> list[float] | None:
        if not values:
            return None
        values.sort()
        low = values[int(0.025 * (len(values) - 1))]
        high = values[int(0.975 * (len(values) - 1))]
        return [round(low, 6), round(high, 6)]

    return {
        "method": "source_group_cluster_bootstrap_percentile_95",
        "replicates": len(exact_samples),
        "independent_groups": len(group_ids),
        "end_to_end_exact_match_95ci": interval(exact_samples),
        "end_to_end_token_f1_95ci": interval(f1_samples),
        "seed": 20261211,
    }


def evaluate(path: Path) -> dict:
    cases = load_cases(Path(path))
    overall = _evaluate_group(cases)
    categories = defaultdict(list)
    for case in cases:
        categories[case["category"]].append(case)
    return {
        "benchmark": "AUREN-9_MEMORY_ANSWER_EVAL",
        "version": 1,
        "evaluation_method": "deterministic metrics; claim support labels supplied by blinded human adjudication",
        "dataset_sha256": sha256_file(Path(path)),
        "metrics": overall,
        "uncertainty": _cluster_bootstrap_answer_quality(cases),
        "by_category": {name: _evaluate_group(rows) for name, rows in sorted(categories.items())},
        "cases": [
            {
                "case_id": r["case_id"], "category": r["category"],
                "answerable": r["answerable"], "abstained": r["abstained"],
                "end_to_end_exact_match": (
                    float(normalize_answer(r["answer"]) == normalize_answer(r["gold_answer"]))
                    if r["answerable"] and not r["abstained"] else
                    (0.0 if r["answerable"] else None)
                ),
                "end_to_end_token_f1": (
                    round(token_f1(r["answer"], r["gold_answer"]), 6)
                    if r["answerable"] and not r["abstained"] else
                    (0.0 if r["answerable"] else None)
                ),
                "cited_evidence_ids": r.get("cited_evidence_ids", []),
                "gold_evidence_ids": r.get("gold_evidence_ids", []),
                "unsupported_claims": sum(not c["supported"] for c in r.get("claims", [])),
                "claim_count": len(r.get("claims", [])),
            } for r in cases
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True, help="Private adjudicated answer-evaluation JSONL")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(args.dataset)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "COMPLETED", "metrics": result["metrics"], "output": str(args.output)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
