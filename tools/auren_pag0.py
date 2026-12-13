"""Evidence-backed Purpose Alignment Gate (PAG-0) validator.

This module validates structured task receipts. It does not judge free-form model
reasoning or claim that a validated record proves a task is valuable.
"""
from __future__ import annotations

CHECKS = (
    "purpose_contribution",
    "prior_work_recovery",
    "stage_integrity",
    "measured_improvement",
    "unknown_preservation",
    "simpler_alternative",
)
STATUSES = {"YES", "NO", "UNKNOWN"}
DECISIONS = {"PASS", "CONDITIONAL", "HOLD", "REJECT"}
BLOCKING_CHECKS = {
    "prior_work_recovery",
    "stage_integrity",
    "unknown_preservation",
    "simpler_alternative",
}


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def expected_decision(record):
    checks = record["checks"]
    purpose = checks["purpose_contribution"]["status"]
    if purpose == "NO":
        return "REJECT"
    if purpose != "YES":
        return "HOLD"
    if checks["measured_improvement"]["status"] == "NO":
        return "REJECT"
    if any(checks[name]["status"] != "YES" for name in BLOCKING_CHECKS):
        return "HOLD"
    measured = checks["measured_improvement"]["status"]
    if measured != "YES":
        return "CONDITIONAL"
    if not _nonempty(record.get("baseline")):
        return "CONDITIONAL"
    if not isinstance(record.get("acceptance_criteria"), list) or not record["acceptance_criteria"]:
        return "CONDITIONAL"
    if not isinstance(record.get("outcome_evidence"), list) or not record["outcome_evidence"]:
        return "CONDITIONAL"
    return "PASS"


def validate_record(record, stage):
    """Validate one PAG-0 record and return its normalized decision."""
    if not isinstance(record, dict):
        raise ValueError("PAG-0 record must be an object")
    if record.get("pag_version") != "PAG-0":
        raise ValueError("PAG-0 record requires pag_version='PAG-0'")
    if stage not in {"INVESTIGATION", "DESIGN", "IMPLEMENTATION"}:
        raise ValueError("unsupported PAG-0 validation stage")
    checks = record.get("checks")
    if not isinstance(checks, dict) or set(checks) != set(CHECKS):
        raise ValueError("PAG-0 checks must contain exactly the six required check keys")
    for name in CHECKS:
        item = checks[name]
        if not isinstance(item, dict):
            raise ValueError(f"PAG-0 check {name} must be an object")
        if item.get("status") not in STATUSES:
            raise ValueError(f"PAG-0 check {name} status must be YES, NO, or UNKNOWN")
        if not _nonempty(item.get("rationale")):
            raise ValueError(f"PAG-0 check {name} requires a rationale")
        refs = item.get("evidence_refs")
        if not isinstance(refs, list) or any(not _nonempty(ref) for ref in refs):
            raise ValueError(f"PAG-0 check {name} evidence_refs must be a list of non-empty references")
        if item["status"] == "YES" and not refs:
            raise ValueError(f"PAG-0 check {name}: YES requires at least one evidence reference")

    decision = record.get("decision")
    if decision not in DECISIONS:
        raise ValueError("PAG-0 decision must be PASS, CONDITIONAL, HOLD, or REJECT")
    expected = expected_decision(record)
    if decision != expected:
        raise ValueError(f"PAG-0 decision mismatch: declared {decision}, evidence requires {expected}")

    if decision == "CONDITIONAL":
        if stage in {"DESIGN", "IMPLEMENTATION"} and record.get("bounded_investigation_only") is not True:
            raise ValueError("PAG-0 CONDITIONAL may proceed only as bounded investigation")
        if stage == "IMPLEMENTATION":
            if record.get("bounded_scope") != "reversible_evaluation_harness":
                raise ValueError("PAG-0 CONDITIONAL implementation is limited to a reversible evaluation harness")
            if record.get("no_external_effects") is not True:
                raise ValueError("PAG-0 CONDITIONAL evaluation harness must declare no_external_effects=true")
    if decision in {"HOLD", "REJECT"} and stage != "INVESTIGATION":
        raise ValueError(f"PAG-0 {decision} blocks progression beyond investigation")
    return decision
