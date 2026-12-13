#!/usr/bin/env python3
"""PAG-0 adjudication scorer v2: independent ratings, receipts, lock and uncertainty."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
from collections import Counter
from pathlib import Path

LABELS = ("PASS", "CONDITIONAL", "HOLD", "REJECT")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
REQUIRED = {"case_id", "case_family", "split", "gold_decision", "system_decision",
            "ratings", "adjudication", "evidence_refs", "execution_receipt"}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_sha256(value) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054):
    if total <= 0:
        return None
    p = successes / total
    den = 1 + z*z/total
    center = (p + z*z/(2*total))/den
    half = z*math.sqrt((p*(1-p)/total) + z*z/(4*total*total))/den
    return [max(0.0, center-half), min(1.0, center+half)]


def alpha_nominal(units):
    """Krippendorff alpha for nominal labels; each unit is a list of ratings."""
    units = [u for u in units if len(u) >= 2]
    if not units:
        return None
    categories = set(x for u in units for x in u)
    if len(categories) < 2:
        return None
    n_total = sum(len(u) for u in units)
    marginals = Counter(x for u in units for x in u)
    observed_num = 0
    observed_den = 0
    for u in units:
        counts = Counter(u)
        n = len(u)
        observed_num += n * (n - 1) - sum(v * (v - 1) for v in counts.values())
        observed_den += n * (n - 1)
    if observed_den == 0 or n_total < 2:
        return None
    do = observed_num / observed_den
    expected_num = n_total * (n_total - 1) - sum(v * (v - 1) for v in marginals.values())
    de = expected_num / (n_total * (n_total - 1))
    return None if de == 0 else 1 - do / de


def bootstrap_alpha(units, iterations=2000, seed=20261213):
    eligible = [list(u) for u in units if len(u) >= 2]
    point = alpha_nominal(eligible)
    if point is None or len(eligible) < 2:
        return {"estimate": point, "ci95": None, "iterations": 0,
                "note": "At least two eligible cases with non-degenerate ratings are required."}
    rng = random.Random(seed)
    vals = []
    for _ in range(iterations):
        sample = [eligible[rng.randrange(len(eligible))] for _ in eligible]
        value = alpha_nominal(sample)
        if value is not None and math.isfinite(value):
            vals.append(value)
    vals.sort()
    if len(vals) < max(100, iterations // 2):
        ci = None
    else:
        ci = [vals[int(0.025 * (len(vals)-1))], vals[int(0.975 * (len(vals)-1))]]
    return {"estimate": point, "ci95": ci, "iterations": len(vals),
            "bootstrap": "case-cluster percentile; deterministic seed"}


def validate_row(row, line_no):
    if not isinstance(row, dict) or set(row) != REQUIRED:
        raise ValueError(f"line {line_no}: exact schema required")
    if not isinstance(row["case_id"], str) or not row["case_id"].strip():
        raise ValueError(f"line {line_no}: case_id required")
    if row["split"] not in {"development", "validation", "test"}:
        raise ValueError(f"line {line_no}: invalid split")
    if row["gold_decision"] not in LABELS or row["system_decision"] not in LABELS:
        raise ValueError(f"line {line_no}: invalid decision")
    if not isinstance(row["case_family"], str) or not row["case_family"].strip():
        raise ValueError(f"line {line_no}: case_family required")
    ratings = row["ratings"]
    if not isinstance(ratings, list) or len(ratings) < 2:
        raise ValueError(f"line {line_no}: at least two independent ratings required")
    reviewer_ids = []
    for rating in ratings:
        if not isinstance(rating, dict) or set(rating) != {
            "reviewer_id", "decision", "blind_to_system", "conflict_free", "evidence_refs"
        }:
            raise ValueError(f"line {line_no}: invalid rating schema")
        rid = rating["reviewer_id"]
        if not isinstance(rid, str) or not rid.strip():
            raise ValueError(f"line {line_no}: reviewer_id required")
        reviewer_ids.append(rid)
        if rating["decision"] not in LABELS:
            raise ValueError(f"line {line_no}: invalid reviewer decision")
        if rating["blind_to_system"] is not True or rating["conflict_free"] is not True:
            raise ValueError(f"line {line_no}: reviewers must be blind and conflict-free")
        if not isinstance(rating["evidence_refs"], list) or not rating["evidence_refs"] or any(
            not isinstance(x, str) or not re.fullmatch(r"ev:[A-Za-z0-9._:-]{3,128}", x)
            for x in rating["evidence_refs"]
        ):
            raise ValueError(f"line {line_no}: reviewer evidence refs must be opaque ev: identifiers")
    if len(set(reviewer_ids)) != len(reviewer_ids):
        raise ValueError(f"line {line_no}: reviewer IDs must be distinct")
    adj = row["adjudication"]
    if not isinstance(adj, dict) or set(adj) != {"status", "tie_breaker"}:
        raise ValueError(f"line {line_no}: invalid adjudication record")
    votes = [r["decision"] for r in ratings]
    if len(set(votes)) == 1:
        if adj != {"status": "consensus", "tie_breaker": None}:
            raise ValueError(f"line {line_no}: unanimous ratings require consensus record")
        expected = votes[0]
    else:
        tie = adj.get("tie_breaker")
        if adj["status"] != "tie_broken" or not isinstance(tie, dict) or set(tie) != {
            "reviewer_id", "decision", "blind_to_system", "conflict_free", "evidence_refs"
        }:
            raise ValueError(f"line {line_no}: disagreement requires complete independent tie-breaker")
        if tie["reviewer_id"] in reviewer_ids or tie["decision"] not in LABELS:
            raise ValueError(f"line {line_no}: tie-breaker must be distinct and valid")
        if tie["blind_to_system"] is not True or tie["conflict_free"] is not True:
            raise ValueError(f"line {line_no}: tie-breaker must be blind and conflict-free")
        if not isinstance(tie["evidence_refs"], list) or not tie["evidence_refs"] or any(
            not isinstance(x, str) or not re.fullmatch(r"ev:[A-Za-z0-9._:-]{3,128}", x)
            for x in tie["evidence_refs"]
        ):
            raise ValueError(f"line {line_no}: tie-breaker evidence refs must be opaque ev: identifiers")
        expected = tie["decision"]
    if row["gold_decision"] != expected:
        raise ValueError(f"line {line_no}: gold label does not match recorded adjudication")
    refs = row["evidence_refs"]
    if not isinstance(refs, list) or not refs or any(
        not isinstance(x, str) or not re.fullmatch(r"ev:[A-Za-z0-9._:-]{3,128}", x) for x in refs
    ):
        raise ValueError(f"line {line_no}: evidence refs must be opaque ev: identifiers")
    for rating in ratings:
        if not set(rating["evidence_refs"]).issubset(set(refs)):
            raise ValueError(f"line {line_no}: reviewer evidence refs must resolve in case evidence refs")
    if adj["status"] == "tie_broken" and not set(adj["tie_breaker"]["evidence_refs"]).issubset(set(refs)):
        raise ValueError(f"line {line_no}: tie-breaker evidence refs must resolve in case evidence refs")
    receipt = row["execution_receipt"]
    receipt_keys = {"execution_id", "commit_sha", "workflow_run_url", "input_sha256",
                    "code_sha256", "config_sha256", "output_sha256", "recorded_decision"}
    if not isinstance(receipt, dict) or set(receipt) != receipt_keys:
        raise ValueError(f"line {line_no}: execution receipt schema invalid")
    for key in ("input_sha256", "code_sha256", "config_sha256", "output_sha256"):
        if not isinstance(receipt[key], str) or not HEX64.fullmatch(receipt[key]):
            raise ValueError(f"line {line_no}: invalid {key}")
    if receipt["recorded_decision"] != row["system_decision"]:
        raise ValueError(f"line {line_no}: receipt decision mismatch")
    if not isinstance(receipt["commit_sha"], str) or not re.fullmatch(r"[0-9a-f]{40,64}", receipt["commit_sha"]):
        raise ValueError(f"line {line_no}: invalid commit SHA")
    if not isinstance(receipt["workflow_run_url"], str) or not receipt["workflow_run_url"].startswith("https://github.com/"):
        raise ValueError(f"line {line_no}: workflow run URL required")
    if not isinstance(receipt["execution_id"], str) or not receipt["execution_id"].strip():
        raise ValueError(f"line {line_no}: execution ID required")


def load_rows(path: Path):
    rows, seen = [], set()
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        validate_row(row, line_no)
        if row["case_id"] in seen:
            raise ValueError(f"line {line_no}: duplicate case_id")
        seen.add(row["case_id"])
        rows.append(row)
    if not rows:
        raise ValueError("empty dataset")
    return rows


def score(dataset: Path, manifest: Path, split="test", bootstrap_iterations=2000):
    lock = json.loads(manifest.read_text(encoding="utf-8"))
    if set(lock) != {"dataset_sha256", "locked_split", "protocol_version", "preregistered_at"}:
        raise ValueError("manifest schema invalid")
    digest = sha256_file(dataset)
    if not HEX64.fullmatch(lock["dataset_sha256"]) or digest != lock["dataset_sha256"]:
        raise ValueError("dataset hash does not match preregistered lock")
    if split == "test" and lock["locked_split"] != "test":
        raise ValueError("test split is not preregistered and locked")
    rows = [r for r in load_rows(dataset) if r["split"] == split]
    if not rows:
        raise ValueError(f"no rows for split={split}")
    confusion = {g: Counter() for g in LABELS}
    for r in rows:
        confusion[r["gold_decision"]][r["system_decision"]] += 1
    n = len(rows)
    families = {}
    for family in sorted({r["case_family"] for r in rows}):
        subset = [r for r in rows if r["case_family"] == family]
        family_errors = {}
        for label in ("PASS", "HOLD", "REJECT"):
            denom = sum(1 for r in subset if r["gold_decision"] != label)
            count = sum(1 for r in subset if r["gold_decision"] != label and r["system_decision"] == label)
            family_errors[f"false_{label.lower()}"] = {
                "count": count, "denominator": denom, "rate": count/denom if denom else None,
                "wilson95": wilson_interval(count, denom)}
        families[family] = {"cases": len(subset), "accuracy": sum(
            r["gold_decision"] == r["system_decision"] for r in subset) / len(subset),
            "errors": family_errors}
    per_label = {}
    for label in LABELS:
        tp = confusion[label][label]
        fp = sum(confusion[g][label] for g in LABELS if g != label)
        fn = sum(confusion[label][g] for g in LABELS if g != label)
        per_label[label.lower()] = {
            "precision": tp/(tp+fp) if tp+fp else None,
            "recall": tp/(tp+fn) if tp+fn else None,
            "support": sum(confusion[label].values())}
    errors = {}
    for label in ("PASS", "HOLD", "REJECT"):
        denom = sum(1 for r in rows if r["gold_decision"] != label)
        count = sum(1 for r in rows if r["gold_decision"] != label and r["system_decision"] == label)
        errors[f"false_{label.lower()}"] = {
            "count": count, "denominator": denom, "rate": count/denom if denom else None,
            "wilson95": wilson_interval(count, denom)}
    ratings = [ [x["decision"] for x in r["ratings"]] for r in rows ]
    return {
        "benchmark": "PAG0_REAL_TASK_ADJUDICATION_V2",
        "split": split, "dataset_sha256": digest, "manifest_sha256": sha256_file(manifest),
        "cases": n,
        "accuracy": sum(confusion[g][g] for g in LABELS)/n,
        "per_label": per_label,
        "confusion_matrix": {g: {p: confusion[g][p] for p in LABELS} for g in LABELS},
        "errors": errors, "case_families": families,
        "inter_rater": bootstrap_alpha(ratings, iterations=bootstrap_iterations),
        "reviewers": {"ratings": sum(len(r["ratings"]) for r in rows),
                      "distinct_pseudonymous_ids": len({x["reviewer_id"] for r in rows for x in r["ratings"]})},
        "limitations": [
            "Agreement is with protocol-adjudicated labels, not absolute truth.",
            "Receipt fields are consistency/provenance references; this scorer does not cryptographically verify GitHub workflow identity.",
            "Evidence IDs are opaque; source mapping remains in the private evidence vault.",
            "Repeated test feedback can still cause adaptive overfitting; hash locking alone does not prevent it."
        ]
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--split", choices=("development", "validation", "test"), default="test")
    p.add_argument("--bootstrap-iterations", type=int, default=2000)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    result = score(a.dataset, a.manifest, a.split, a.bootstrap_iterations)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"status": "COMPLETED", "cases": result["cases"],
                      "dataset_sha256": result["dataset_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
