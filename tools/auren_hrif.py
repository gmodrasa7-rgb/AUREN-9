#!/usr/bin/env python3
"""Deterministic HRIF evidence-axis and benchmark-manifest validator.

Standard-library only. Structural validation is not proof of truth, novelty,
independent replication, or real-world validity.
"""
import argparse
import hashlib
import json
import math
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

CLAIM_AXES = {
    "claim_status": {"SUPPORTED", "REFUTED", "MIXED", "UNRESOLVED", "HYPOTHESIS"},
    "artifact_status": {"NOT_APPLICABLE", "NOT_IMPLEMENTED", "IMPLEMENTED_NOT_RUN", "EXECUTED", "REPRODUCED"},
    "independence_status": {"NOT_ASSESSED", "SAME_LINEAGE", "PARTIAL", "INDEPENDENT_REVIEWED"},
    "empirical_basis": {"NOT_APPLICABLE", "SYNTHETIC", "OBSERVATIONAL", "QUASI_EXPERIMENTAL", "RANDOMIZED_CONTROLLED", "FIELD_OBSERVATIONAL", "FIELD_INTERVENTIONAL"},
    "novelty_status": {"NOT_ASSESSED", "PRIOR_ART_FOUND", "NOVELTY_UNSUPPORTED", "NOVELTY_SUPPORTED_AFTER_REVIEW"},
}
CONDITIONS = {"HUMAN_ONLY", "AI_ONLY", "HUMAN_AI_COLLABORATION"}
ATTEMPT_STATES = {"COMPLETED", "FAILED", "INTERRUPTED"}
BUDGET_FIELDS = ("wall_time_seconds", "compute_units", "token_budget", "monetary_cost", "human_review_budget_minutes")
CONTAMINATION_CONTROLS = {"ISOLATED_SANDBOX", "HELD_OUT_TASKS", "RETRIEVAL_AUDIT", "OTHER_DOCUMENTED"}
CONSEQUENTIAL_PROPERTIES = {"factuality", "novelty", "success", "utility"}


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def _aware_timestamp(value):
    if not _nonempty(value):
        return None
    try:
        normalized = value[:-1] + "+00:00" if value.endswith(("Z", "z")) else value
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None
        return parsed
    except (TypeError, ValueError, OverflowError):
        return None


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
    if axes.get("artifact_status") == "REPRODUCED" and axes.get("independence_status") != "INDEPENDENT_REVIEWED":
        errors.append(f"{prefix}: REPRODUCED requires independently reviewed reproduction status")
    if axes.get("novelty_status") == "NOVELTY_SUPPORTED_AFTER_REVIEW" and axes.get("independence_status") != "INDEPENDENT_REVIEWED":
        errors.append(f"{prefix}: supported novelty requires independent review")
    return errors


def validate_benchmark(manifest):
    errors = []
    if not isinstance(manifest, dict):
        return {"valid": False, "errors": ["manifest: expected object"]}

    required = ("protocol_version", "task_set_sha256", "frozen_at", "preregistered_at",
                "first_scored_at", "selection_rule")
    for key in required:
        if not _nonempty(manifest.get(key)):
            errors.append(f"manifest: missing {key}")

    digest = manifest.get("task_set_sha256")
    if _nonempty(digest) and (
        len(digest) != 64 or any(c not in "0123456789abcdefABCDEF" for c in digest)
    ):
        errors.append("manifest: task_set_sha256 must be a 64-character hexadecimal digest")

    if manifest.get("task_set_frozen") is not True:
        errors.append("manifest: task_set_frozen must be true before scoring")
    if manifest.get("preregistered") is not True:
        errors.append("manifest: preregistered must be true before scoring")
    if manifest.get("attempts_complete") is not True:
        errors.append("manifest: attempts_complete must be true; failures and interruptions cannot be silently omitted")

    prereg = _aware_timestamp(manifest.get("preregistered_at"))
    frozen = _aware_timestamp(manifest.get("frozen_at"))
    first_scored = _aware_timestamp(manifest.get("first_scored_at"))
    for field, parsed in (("preregistered_at", prereg), ("frozen_at", frozen), ("first_scored_at", first_scored)):
        if parsed is None:
            errors.append(f"manifest: {field} must be timezone-aware ISO-8601")
    if prereg is not None and frozen is not None and first_scored is not None:
        if prereg > frozen or frozen > first_scored:
            errors.append("manifest: preregistration and task freeze must precede first scored attempt")

    visibility = manifest.get("dataset_visibility")
    if not isinstance(visibility, str) or visibility not in {"PUBLIC", "PRIVATE_HELD_OUT", "MIXED"}:
        errors.append("manifest: dataset_visibility must be PUBLIC, PRIVATE_HELD_OUT, or MIXED")

    controls = manifest.get("contamination_controls", [])
    if not isinstance(controls, list) or any(not isinstance(c, str) or c not in CONTAMINATION_CONTROLS for c in controls):
        errors.append("manifest: contamination_controls contains invalid values")
        controls = []
    if isinstance(visibility, str) and visibility in {"PUBLIC", "MIXED"} and not controls:
        errors.append("manifest: public/mixed benchmark requires a documented search-time contamination control")

    conditions = manifest.get("conditions")
    valid_conditions = (
        isinstance(conditions, list)
        and all(isinstance(x, str) for x in conditions)
        and set(conditions) == CONDITIONS
        and len(conditions) == len(CONDITIONS)
    )
    if not valid_conditions:
        errors.append("manifest: conditions must include HUMAN_ONLY, AI_ONLY, and HUMAN_AI_COLLABORATION exactly once")

    randomization = manifest.get("randomization")
    if not isinstance(randomization, dict):
        errors.append("manifest: randomization plan required")
    else:
        if not isinstance(randomization.get("task_order_randomized"), bool):
            errors.append("manifest: task_order_randomized must be boolean")
        assignment = randomization.get("condition_assignment")
        if not isinstance(assignment, str) or assignment not in {
            "RANDOMIZED", "COUNTERBALANCED", "NOT_RANDOMIZED_WITH_REASON"
        }:
            errors.append("manifest: invalid condition_assignment method")
        elif assignment == "NOT_RANDOMIZED_WITH_REASON" and not _nonempty(randomization.get("reason")):
            errors.append("manifest: non-randomized assignment requires a reason")

    attempts = manifest.get("attempts")
    if not isinstance(attempts, list) or not attempts:
        errors.append("manifest: attempts must be a non-empty list")
        attempts = []

    attempt_ids = []
    seen_conditions = set()
    budgets_by_condition = {}
    for i, attempt in enumerate(attempts):
        prefix = f"attempt[{i}]"
        if not isinstance(attempt, dict):
            errors.append(f"{prefix}: expected object")
            continue
        attempt_id = attempt.get("attempt_id")
        condition = attempt.get("condition")
        if not _nonempty(attempt_id):
            errors.append(f"{prefix}: attempt_id required")
        else:
            attempt_ids.append(attempt_id)
        if not isinstance(condition, str) or condition not in CONDITIONS:
            errors.append(f"{prefix}: invalid condition")
        else:
            seen_conditions.add(condition)
        status = attempt.get("status")
        if not isinstance(status, str) or status not in ATTEMPT_STATES:
            errors.append(f"{prefix}: status must preserve COMPLETED, FAILED, or INTERRUPTED attempts")

        budget = attempt.get("budget")
        if not isinstance(budget, dict):
            errors.append(f"{prefix}: budget object required")
        else:
            valid_budget = True
            for field in BUDGET_FIELDS:
                if not _number(budget.get(field)):
                    errors.append(f"{prefix}: budget.{field} must be a finite non-negative number")
                    valid_budget = False
            if not _nonempty(budget.get("currency")):
                errors.append(f"{prefix}: budget.currency is required")
                valid_budget = False
            if not _nonempty(budget.get("compute_unit_definition")):
                errors.append(f"{prefix}: budget.compute_unit_definition is required")
                valid_budget = False
            if not _number(attempt.get("actual_human_review_minutes")):
                errors.append(f"{prefix}: attempt.actual_human_review_minutes must be a finite non-negative number")
            if valid_budget and isinstance(condition, str) and condition in CONDITIONS:
                signature = tuple(budget[field] for field in BUDGET_FIELDS) + (
                    budget["currency"], budget["compute_unit_definition"]
                )
                budgets_by_condition.setdefault(condition, set()).add(signature)

        started_at = _aware_timestamp(attempt.get("started_at"))
        if started_at is None:
            errors.append(f"{prefix}: started_at must be timezone-aware ISO-8601")
        elif first_scored is not None and started_at < first_scored:
            errors.append(f"{prefix}: attempt started before first_scored_at")
        if status == "COMPLETED" and not _nonempty(attempt.get("outcome")) and not _nonempty(attempt.get("result_artifact")):
            errors.append(f"{prefix}: completed attempt requires outcome or result_artifact")
        if isinstance(status, str) and status in {"FAILED", "INTERRUPTED"} and not _nonempty(attempt.get("failure_reason")):
            errors.append(f"{prefix}: failed/interrupted attempt requires failure_reason")
        if attempt.get("excluded") is True:
            if not _nonempty(attempt.get("exclusion_reason")):
                errors.append(f"{prefix}: excluded attempt requires a prespecified reason")
            if attempt.get("exclusion_rule_preregistered") is not True:
                errors.append(f"{prefix}: excluded attempt requires a preregistered exclusion rule")

    if len(attempt_ids) != len(set(attempt_ids)):
        errors.append("manifest: duplicate attempt_id")
    if not CONDITIONS.issubset(seen_conditions):
        errors.append("manifest: at least one recorded attempt per condition is required for comparative evaluation")

    all_signatures = [next(iter(values)) for values in budgets_by_condition.values() if len(values) == 1]
    one_per_condition = len(budgets_by_condition) == 3 and all(len(values) == 1 for values in budgets_by_condition.values())
    same_budget = one_per_condition and len(set(all_signatures)) == 1
    if manifest.get("budgets_comparable") is True and not same_budget:
        errors.append("manifest: budgets_comparable=true conflicts with recorded attempt budgets")
    if not same_budget and manifest.get("comparative_claim_allowed") is True:
        errors.append("manifest: unequal or variable budgets prohibit comparative superiority claims")
    if not same_budget and manifest.get("budgets_comparable") is not False:
        errors.append("manifest: set budgets_comparable=false when budgets are unequal or variable")

    selection = manifest.get("selection_rule")
    if _nonempty(selection):
        normalized_selection = selection.upper()
        if manifest.get("selection_rule_preregistered") is not True:
            errors.append("manifest: selection rule must be preregistered before scoring")
        if normalized_selection != "ALL_ATTEMPTS" and not normalized_selection.startswith("BEST_OF_"):
            errors.append("manifest: selection_rule must be ALL_ATTEMPTS or an explicit BEST_OF_N")
    if _nonempty(selection) and selection.upper().startswith("BEST_OF_"):
        if manifest.get("selection_rule_preregistered") is not True:
            errors.append("manifest: best-of-N selection must be preregistered and all N attempts disclosed")
        suffix = selection.upper()[8:]
        if not suffix.isdigit() or int(suffix) < 2:
            errors.append("manifest: BEST_OF_N must declare N as an integer >= 2")
        else:
            required_n = int(suffix)
            counts = {
                condition: sum(1 for a in attempts if isinstance(a, dict) and a.get("condition") == condition)
                for condition in CONDITIONS
            }
            if any(count < required_n for count in counts.values()):
                errors.append(f"manifest: BEST_OF_{required_n} requires at least {required_n} disclosed attempts per condition")

    evaluators = manifest.get("evaluators")
    if not isinstance(evaluators, list) or not evaluators:
        errors.append("manifest: evaluator records required")
        evaluators = []
    human_calibrated_properties = set()
    properties_seen = set()
    for i, evaluator in enumerate(evaluators):
        prefix = f"evaluator[{i}]"
        if not isinstance(evaluator, dict):
            errors.append(f"{prefix}: expected object")
            continue
        prop = evaluator.get("property")
        evaluator_type = evaluator.get("type")
        if not _nonempty(prop):
            errors.append(f"{prefix}: property required")
        else:
            properties_seen.add(prop)
        if not isinstance(evaluator_type, str) or evaluator_type not in {"HUMAN", "LLM", "AUTOMATED"}:
            errors.append(f"{prefix}: type must be HUMAN, LLM, or AUTOMATED")
        if not _nonempty(evaluator.get("version")):
            errors.append(f"{prefix}: evaluator version required")
        if evaluator_type == "LLM" and evaluator.get("sole_judge") is True and isinstance(prop, str) and prop in CONSEQUENTIAL_PROPERTIES:
            errors.append(f"{prefix}: LLM cannot be sole judge of factuality, novelty, success, or utility")
        if isinstance(prop, str) and prop in CONSEQUENTIAL_PROPERTIES and evaluator.get("calibrated") is not True:
            errors.append(f"{prefix}: evaluator calibration required for consequential property")
        if evaluator_type == "HUMAN" and isinstance(prop, str) and prop in CONSEQUENTIAL_PROPERTIES:
            if evaluator.get("calibrated") is True and _nonempty(evaluator.get("calibration_set_id")):
                human_calibrated_properties.add(prop)
            else:
                errors.append(f"{prefix}: human consequential evaluator requires a calibration_set_id")
            if not isinstance(evaluator.get("blinded"), bool):
                errors.append(f"{prefix}: human evaluator must disclose blinded=true/false")

    for prop in CONSEQUENTIAL_PROPERTIES.intersection(properties_seen):
        if prop not in human_calibrated_properties:
            errors.append(f"manifest: consequential property {prop} requires calibrated human evaluation")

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


def verify_task_set_hash(manifest, task_set_path):
    if not isinstance(manifest, dict):
        return {"verified": False, "error": "benchmark manifest must be an object"}
    digest = hashlib.sha256()
    try:
        with Path(task_set_path).open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        return {"verified": False, "error": str(exc)}
    actual = digest.hexdigest()
    expected = manifest.get("task_set_sha256")
    return {
        "verified": isinstance(expected, str) and expected.lower() == actual,
        "expected": expected,
        "computed": actual,
        "error": None if isinstance(expected, str) and expected.lower() == actual else "task-set SHA-256 mismatch"
    }



def validate_evidence_ledger(ledger):
    """Validate evidence-record structure, not the truth or quality of its sources."""
    errors = []
    if not isinstance(ledger, dict):
        return {"valid": False, "record_count": 0, "errors": ["ledger: expected object"]}
    if not _nonempty(ledger.get("version")):
        errors.append("ledger: version required")
    if not _nonempty(ledger.get("status")):
        errors.append("ledger: status required")
    records = ledger.get("evidence_records")
    if not isinstance(records, list) or not records:
        return {"valid": False, "record_count": 0, "errors": errors + ["ledger: evidence_records must be a non-empty list"]}
    ids = []
    for i, record in enumerate(records):
        prefix = f"evidence_record[{i}]"
        if not isinstance(record, dict):
            errors.append(f"{prefix}: expected object")
            continue
        record_id = record.get("id")
        if not _nonempty(record_id):
            errors.append(f"{prefix}: id required")
        else:
            ids.append(record_id)
        if not _nonempty(record.get("title")):
            errors.append(f"{prefix}: title required")
        year = record.get("year")
        if not isinstance(year, int) or isinstance(year, bool) or year < 1800 or year > 2200:
            errors.append(f"{prefix}: year must be an integer from 1800 to 2200")
        authors = record.get("authors")
        if not isinstance(authors, list) or not authors or any(not _nonempty(a) for a in authors):
            errors.append(f"{prefix}: authors must be a non-empty list of strings")
        url = record.get("url")
        parsed = urlparse(url) if _nonempty(url) else None
        if parsed is None or parsed.scheme != "https" or not parsed.netloc:
            errors.append(f"{prefix}: url must be an absolute HTTPS URL")
        if not _nonempty(record.get("publication")) and not _nonempty(record.get("doi")):
            errors.append(f"{prefix}: publication or DOI metadata required")
        for field in ("design", "decision"):
            if not _nonempty(record.get(field)):
                errors.append(f"{prefix}: {field} required")
        for field in ("supports", "limitations"):
            values = record.get(field)
            if not isinstance(values, list) or not values or any(not _nonempty(v) for v in values):
                errors.append(f"{prefix}: {field} must be a non-empty list of strings")
    if len(ids) != len(set(ids)):
        errors.append("ledger: duplicate evidence record id")
    return {"valid": not errors, "record_count": len(records), "errors": errors,
            "limitations": ["Structural checks do not verify source existence, peer-review status, factual accuracy, or whether the evidence supports the recorded decision."]}


def validate_claim_evidence_links(claim, ledger, index=0):
    """Check claim-to-ledger references and counter-evidence disclosure; never infer truth."""
    errors = []
    prefix = f"claim[{index}]"
    if not isinstance(claim, dict):
        return [f"{prefix}: expected object"]
    records = ledger.get("evidence_records", []) if isinstance(ledger, dict) else []
    record_ids = {r.get("id") for r in records if isinstance(r, dict) and _nonempty(r.get("id"))}
    axes = claim.get("axes", {})
    claim_status = axes.get("claim_status") if isinstance(axes, dict) else None
    resolved_claim = isinstance(claim_status, str) and claim_status in {"SUPPORTED", "REFUTED", "MIXED"}
    links = claim.get("evidence_links")
    if not isinstance(links, list):
        return [f"{prefix}: evidence_links list required when an evidence ledger is attached"]
    if resolved_claim and not links:
        errors.append(f"{prefix}: non-hypothetical claim requires at least one evidence link")
    seen_ids, relations = set(), set()
    for j, link in enumerate(links):
        lp = f"{prefix}.evidence_links[{j}]"
        if not isinstance(link, dict):
            errors.append(f"{lp}: expected object")
            continue
        evidence_id = link.get("evidence_id")
        if not _nonempty(evidence_id):
            errors.append(f"{lp}: evidence_id required")
        elif evidence_id not in record_ids:
            errors.append(f"{lp}: unknown evidence_id {evidence_id!r}")
        elif evidence_id in seen_ids:
            errors.append(f"{lp}: duplicate evidence_id {evidence_id!r}")
        else:
            seen_ids.add(evidence_id)
        relation = link.get("relation")
        if not isinstance(relation, str) or relation not in {"SUPPORTS", "CONTRADICTS", "CONTEXT"}:
            errors.append(f"{lp}: relation must be SUPPORTS, CONTRADICTS, or CONTEXT")
        else:
            relations.add(relation)
        if not _nonempty(link.get("rationale")):
            errors.append(f"{lp}: rationale required; citation presence alone is not support")
    required = {"SUPPORTED": {"SUPPORTS"}, "REFUTED": {"CONTRADICTS"},
                "MIXED": {"SUPPORTS", "CONTRADICTS"}}.get(claim_status, set()) if isinstance(claim_status, str) else set()
    missing = required - relations
    if missing:
        errors.append(f"{prefix}: claim_status {claim_status} requires evidence relation(s) {sorted(missing)}")
    review = claim.get("counter_evidence_review")
    if not isinstance(review, dict):
        errors.append(f"{prefix}: counter_evidence_review object required")
    else:
        status = review.get("status")
        if not isinstance(status, str) or status not in {"SEARCHED", "NOT_SEARCHED", "NOT_APPLICABLE"}:
            errors.append(f"{prefix}: counter_evidence_review.status must be SEARCHED, NOT_SEARCHED, or NOT_APPLICABLE")
        elif resolved_claim and status != "SEARCHED":
            errors.append(f"{prefix}: non-hypothetical claim requires SEARCHED counter-evidence review")
        elif status == "SEARCHED":
            if not _nonempty(review.get("scope")) or not _nonempty(review.get("outcome")):
                errors.append(f"{prefix}: searched counter-evidence review requires scope and outcome")
        elif status == "NOT_SEARCHED" and not _nonempty(review.get("reason")):
            errors.append(f"{prefix}: NOT_SEARCHED requires an explicit reason")
        elif status == "NOT_APPLICABLE" and not (isinstance(claim_status, str) and claim_status in {"HYPOTHESIS", "UNRESOLVED"}):
            errors.append(f"{prefix}: NOT_APPLICABLE is limited to HYPOTHESIS or UNRESOLVED claims")
    return errors


def validate_document(document):
    if not isinstance(document, dict):
        return {"valid": False, "errors": ["document: expected object"]}
    errors = []
    claims = document.get("claims", [])
    if not isinstance(claims, list):
        errors.append("document: claims must be a list")
        claims = []
    errors.extend(error for i, claim in enumerate(claims) for error in validate_claim_axes(claim, i))
    ledger = document.get("evidence_ledger")
    ledger_result = validate_evidence_ledger(ledger) if ledger is not None else None
    if ledger_result is not None and not ledger_result["valid"]:
        errors.extend("evidence_ledger: " + error for error in ledger_result["errors"])
    if ledger_result is not None and ledger_result["valid"]:
        for i, claim in enumerate(claims):
            errors.extend(validate_claim_evidence_links(claim, ledger, i))
    elif any(isinstance(claim, dict) and "evidence_links" in claim for claim in claims):
        errors.append("document: evidence_links require an evidence_ledger section")
    benchmark = document.get("benchmark")
    if not claims and benchmark is None and ledger_result is None:
        errors.append("document: at least one claims, benchmark, or evidence_ledger section is required")
    benchmark_result = validate_benchmark(benchmark) if benchmark is not None else None
    if benchmark_result is not None and not benchmark_result["valid"]:
        errors.extend("benchmark: " + error for error in benchmark_result["errors"])
    return {"valid": not errors, "claim_count": len(claims), "evidence_ledger": ledger_result, "benchmark": benchmark_result, "errors": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="UTF-8 JSON file containing claims and/or benchmark")
    parser.add_argument("--output", help="Optional JSON report path")
    parser.add_argument("--task-set", help="Frozen task-set file whose SHA-256 must match the manifest")
    args = parser.parse_args()
    try:
        document = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "errors": [str(exc)]}, ensure_ascii=False, indent=2))
        return 2
    result = validate_document(document)
    if args.task_set:
        benchmark = document.get("benchmark") if isinstance(document, dict) else None
        hash_check = verify_task_set_hash(benchmark, args.task_set)
        result["task_set_hash_check"] = hash_check
        if not hash_check["verified"]:
            result["errors"].append("task_set_hash_check: " + str(hash_check.get("error")))
            result["valid"] = False
    else:
        result["task_set_hash_check"] = {
            "verified": None,
            "note": "hash syntax was checked; supply --task-set to verify the actual frozen task-set bytes"
        }
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
