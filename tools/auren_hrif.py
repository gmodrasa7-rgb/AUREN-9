#!/usr/bin/env python3
"""Deterministic HRIF evidence-axis and benchmark-manifest validator.

Standard-library only. Structural validation is not proof of truth, novelty,
independent replication, or real-world validity.
"""
import argparse
import json
import math
import sys
from pathlib import Path

CLAIM_AXES = {
    "claim_status": {"SUPPORTED", "REFUTED", "MIXED", "UNRESOLVED", "HYPOTHESIS"},
    "artifact_status": {"NOT_APPLICABLE", "NOT_IMPLEMENTED", "IMPLEMENTED_NOT_RUN", "EXECUTED", "REPRODUCED"},
    "independence_status": {"NOT_ASSESSED", "SAME_LINEAGE", "PARTIAL", "INDEPENDENT_REVIEWED"},
    "empirical_status": {"NOT_APPLICABLE", "SYNTHETIC", "OBSERVATIONAL", "QUASI_EXPERIMENTAL", "RANDOMIZED", "FIELD_VALIDATED"},
    "novelty_status": {"NOT_ASSESSED", "PRIOR_ART_FOUND", "NOVELTY_UNSUPPORTED", "NOVELTY_SUPPORTED_AFTER_REVIEW"},
}
CONDITIONS = {"HUMAN_ONLY", "AI_ONLY", "HUMAN_AI_COLLABORATION"}
ATTEMPT_STATES = {"COMPLETED", "FAILED", "INTERRUPTED"}
BUDGET_FIELDS = ("wall_time_seconds", "compute_units", "token_budget", "monetary_cost", "human_review_minutes", "human_review_minutes")
CONTAMINATION_CONTROLS = {"ISOLATED_SANDBOX", "HELD_OUT_TASKS", "RETRIEVAL_AUDIT", "OTHER_DOCUMENTED"}


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def validate_claim_axes(claim, index=0):
    errors = []
    prefix = f"claim[{index}]"
    if not isinstance(claim, dict):
        return [f"{prefix}: expected object"]
    if "evidence_level" in claim or "level" in claim:
        errors.append(f"{prefix}: scalar L1-L5/evidence_level is prohibited; use orthogonal axes")
    axes = claim.get("axes")
    if not isinstance(axes, dict):
        return errors + [f"{prefix}: axes object is required"]
    for axis, allowed in CLAIM_AXES.items():
        value = axes.get(axis)
        if not isinstance(value, str) or value not in allowed:
            errors.append(f"{prefix}: {axis} must be one of {sorted(allowed)}")
    unknown = set(axes) - set(CLAIM_AXES)
    if unknown:
        errors.append(f"{prefix}: unknown axes {sorted(unknown)}")
    if axes.get("artifact_status") == "REPRODUCED" and axes.get("independence_status") not in {"INDEPENDENT_REVIEWED"}:
        errors.append(f"{prefix}: REPRODUCED requires independently reviewed reproduction status")
    if axes.get("empirical_status") == "FIELD_VALIDATED" and axes.get("artifact_status") not in {"EXECUTED", "REPRODUCED"}:
        errors.append(f"{prefix}: FIELD_VALIDATED requires an executed artifact")
    if axes.get("novelty_status") == "NOVELTY_SUPPORTED_AFTER_REVIEW" and axes.get("independence_status") != "INDEPENDENT_REVIEWED":
        errors.append(f"{prefix}: supported novelty requires independent review")
    return errors


def validate_benchmark(manifest):
    errors = []
    if not isinstance(manifest, dict):
        return {"valid": False, "errors": ["manifest: expected object"]}
    for key in ("protocol_version", "task_set_sha256", "frozen_at", "preregistered_at", "first_scored_at", "selection_rule"):
        if not _nonempty(manifest.get(key)):
            errors.append(f"manifest: missing {key}")
    digest = manifest.get("task_set_sha256")
    if _nonempty(digest) and (len(digest) != 64 or any(c not in "0123456789abcdefABCDEF" for c in digest)):
        errors.append("manifest: task_set_sha256 must be a 64-character hexadecimal digest")
    if manifest.get("task_set_frozen") is not True:
        errors.append("manifest: task_set_frozen must be true before scoring")
    if manifest.get("preregistered") is not True:
        errors.append("manifest: preregistered must be true before scoring")
    if manifest.get("attempts_complete") is not True:
        errors.append("manifest: attempts_complete must be true; failures and interruptions cannot be silently omitted")

    dataset_visibility = manifest.get("dataset_visibility")
    controls = manifest.get("contamination_controls", [])
    if not isinstance(controls, list) or any(not isinstance(c, str) or c not in CONTAMINATION_CONTROLS for c in controls):
        errors.append("manifest: contamination_controls contains invalid values")
        controls = []
    if dataset_visibility == "PUBLIC" and not controls:
        errors.append("manifest: public benchmark requires a documented search-time contamination control")
    if not isinstance(dataset_visibility, str) or dataset_visibility not in {"PUBLIC", "PRIVATE_HELD_OUT", "MIXED"}:
        errors.append("manifest: dataset_visibility must be PUBLIC, PRIVATE_HELD_OUT, or MIXED")

    conditions = manifest.get("conditions")
    if not isinstance(conditions, list) or any(not isinstance(x, str) for x in conditions) or set(conditions) != CONDITIONS or len(conditions) != len(CONDITIONS):
        errors.append("manifest: conditions must include HUMAN_ONLY, AI_ONLY, and HUMAN_AI_COLLABORATION exactly once")

    attempts = manifest.get("attempts")
    if not isinstance(attempts, list) or not attempts:
        errors.append("manifest: attempts must be a non-empty list")
        attempts = []
    attempt_ids = []
    seen_conditions = set()
    budgets_by_condition = {}
    for i, attempt in enumerate(attempts):
        p = f"attempt[{i}]"
        if not isinstance(attempt, dict):
            errors.append(f"{p}: expected object")
            continue
        aid = attempt.get("attempt_id")
        condition = attempt.get("condition")
        if not _nonempty(aid):
            errors.append(f"{p}: attempt_id required")
        else:
            attempt_ids.append(aid)
        if not isinstance(condition, str) or condition not in CONDITIONS:
            errors.append(f"{p}: invalid condition")
        else:
            seen_conditions.add(condition)
        if not isinstance(attempt.get("status"), str) or attempt.get("status") not in ATTEMPT_STATES:
            errors.append(f"{p}: status must preserve COMPLETED, FAILED, or INTERRUPTED attempts")
        budget = attempt.get("budget")
        if not isinstance(budget, dict):
            errors.append(f"{p}: budget object required")
        else:
            for field in BUDGET_FIELDS:
                if not _number(budget.get(field)):
                    errors.append(f"{p}: budget.{field} must be a finite non-negative number")
            if condition in CONDITIONS:
                signature = tuple(budget.get(f) for f in BUDGET_FIELDS)
                budgets_by_condition.setdefault(condition, set()).add(signature)
        if attempt.get("excluded") is True and not _nonempty(attempt.get("exclusion_reason")):
            errors.append(f"{p}: excluded attempt requires a prespecified reason")
    if len(attempt_ids) != len(set(attempt_ids)):
        errors.append("manifest: duplicate attempt_id")
    if not CONDITIONS.issubset(seen_conditions):
        errors.append("manifest: at least one recorded attempt per condition is required for comparative evaluation")

    comparable = manifest.get("budgets_comparable")
    all_signatures = [next(iter(v)) for v in budgets_by_condition.values() if len(v) == 1]
    one_per_condition = len(budgets_by_condition) == 3 and all(len(v) == 1 for v in budgets_by_condition.values())
    same_budget = one_per_condition and len(set(all_signatures)) == 1
    if comparable is True and not same_budget:
        errors.append("manifest: budgets_comparable=true conflicts with recorded attempt budgets")
    if not same_budget and manifest.get("comparative_claim_allowed") is True:
        errors.append("manifest: unequal or variable budgets prohibit comparative superiority claims")
    if not same_budget and comparable is not False:
        errors.append("manifest: set budgets_comparable=false when budgets are unequal or variable")

    selection = manifest.get("selection_rule")
    if _nonempty(selection) and selection.upper().startswith("BEST_OF") and manifest.get("selection_rule_preregistered") is not True:
        errors.append("manifest: best-of-N selection must be preregistered and all N attempts disclosed")

    evaluators = manifest.get("evaluators")
    if not isinstance(evaluators, list) or not evaluators:
        errors.append("manifest: evaluator records required")
        evaluators = []
    human_calibrated_properties = set()\n    for i, evaluator in enumerate(evaluators):
        p = f"evaluator[{i}]"
        if not isinstance(evaluator, dict):
            errors.append(f"{p}: expected object")
            continue
        if not _nonempty(evaluator.get("property")):
            errors.append(f"{p}: property required")
        if not isinstance(evaluator.get("type"), str) or evaluator.get("type") not in {"HUMAN", "LLM", "AUTOMATED"}:
            errors.append(f"{p}: type must be HUMAN, LLM, or AUTOMATED")
        if not _nonempty(evaluator.get("version")):
            errors.append(f"{p}: evaluator version required")
        if evaluator.get("type") == "LLM" and evaluator.get("sole_judge") is True and evaluator.get("property") in {"factuality", "novelty", "success"}:
            errors.append(f"{p}: LLM cannot be sole judge of factuality, novelty, or success")
        if evaluator.get("calibrated") is not True and evaluator.get("property") in {"factuality", "novelty", "success", "utility"}:
            errors.append(f"{p}: evaluator calibration required for consequential property")
    return {
        "valid": not errors,
        "attempt_count": len(attempts),
        "conditions_observed": sorted(seen_conditions),
        "budgets_comparable": same_budget,
        "errors": errors,
        "limitations": [
            "Structural validity does not prove task validity, scientific truth, novelty, or external validity.",
            "A hash proves byte identity only when independently recomputed from the actual frozen task set.",
            "Contamination controls reduce specified risks; they do not prove absence of leakage.",
            "A valid protocol does not imply that any experiment has been run."
        ]
    }


def validate_document(document):
    if not isinstance(document, dict):
        return {"valid": False, "errors": ["document: expected JSON object"]}
    errors = []
    claims = document.get("claims", [])
    if not isinstance(claims, list):
        errors.append("document: claims must be a list")
        claims = []
    errors.extend(e for i, claim in enumerate(claims) for e in validate_claim_axes(claim, i))
    benchmark = document.get("benchmark")
    benchmark_result = validate_benchmark(benchmark) if benchmark is not None else None
    if benchmark_result is not None and not benchmark_result["valid"]:
        errors.extend("benchmark: " + e for e in benchmark_result["errors"])
    return {"valid": not errors, "claim_count": len(claims), "benchmark": benchmark_result, "errors": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="UTF-8 JSON file containing claims and/or benchmark")
    parser.add_argument("--output", help="Optional JSON report path")
    args = parser.parse_args()
    try:
        document = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "errors": [str(exc)]}, ensure_ascii=False, indent=2))
        return 2
    result = validate_document(document)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
