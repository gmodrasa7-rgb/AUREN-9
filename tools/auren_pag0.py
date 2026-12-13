"""Evidence-backed Purpose Alignment Gate (PAG-0) validator.

Validates structured task receipts and comparable before/after measurements.
It does not judge free-form model reasoning or prove that a declared goal is valid.
"""
from __future__ import annotations

import math
import re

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
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def _valid_snapshot(value):
    if not isinstance(value, dict):
        return False
    number = value.get("value")
    sample_size = value.get("sample_size")
    return (
        _nonempty(value.get("metric"))
        and isinstance(number, (int, float))
        and not isinstance(number, bool)
        and math.isfinite(number)
        and isinstance(sample_size, int)
        and not isinstance(sample_size, bool)
        and sample_size > 0
        and isinstance(value.get("dataset_sha256"), str)
        and SHA256_RE.fullmatch(value["dataset_sha256"]) is not None
        and _nonempty(value.get("environment"))
    )


def _measurement_result(record):
    baseline = record.get("baseline")
    observed = record.get("observed_result")
    if not _valid_snapshot(baseline) or not _valid_snapshot(observed):
        return "UNKNOWN"
    if (
        baseline["metric"] != observed["metric"]
        or baseline["sample_size"] != observed["sample_size"]
        or baseline["dataset_sha256"] != observed["dataset_sha256"]
        or baseline["environment"] != observed["environment"]
    ):
        return "UNKNOWN"
    direction = record.get("direction")
    if direction == "lower_is_better":
        return "IMPROVED" if observed["value"] < baseline["value"] else "NOT_IMPROVED"
    if direction == "higher_is_better":
        return "IMPROVED" if observed["value"] > baseline["value"] else "NOT_IMPROVED"
    return "UNKNOWN"


def expected_decision(record):
    checks = record["checks"]
    purpose = checks["purpose_contribution"]["status"]
    if purpose == "NO":
        return "REJECT"
    if purpose != "YES":
        return "HOLD"
    if any(checks[name]["status"] != "YES" for name in BLOCKING_CHECKS):
        return "HOLD"
    measured = checks["measured_improvement"]["status"]
    if measured == "NO":
        return "REJECT"
    if measured != "YES":
        return "CONDITIONAL"
    if not isinstance(record.get("acceptance_criteria"), list) or not record["acceptance_criteria"]:
        return "CONDITIONAL"
    if any(not _nonempty(item) for item in record["acceptance_criteria"]):
        return "CONDITIONAL"
    evidence = record.get("outcome_evidence")
    if not isinstance(evidence, list) or not evidence or any(not _nonempty(item) for item in evidence):
        return "CONDITIONAL"
    measured_result = _measurement_result(record)
    if measured_result == "UNKNOWN":
        return "CONDITIONAL"
    if measured_result == "NOT_IMPROVED":
        return "REJECT"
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
