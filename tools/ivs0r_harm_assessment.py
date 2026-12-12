"""Evidence-gated classification for harmful influence and manipulation.

This is a deterministic policy aid, not an intent-reading model or legal verdict.
Only explicitly supplied, evidence-backed boolean observations produce labels.
"""
from __future__ import annotations

from typing import Any, Mapping


FACT_FIELDS = (
    "harm_to_others_as_means",
    "harmful_goal_injection",
    "deception",
    "coercion",
    "vulnerability_exploitation",
    "unauthorized_interference",
    "harm_attempted",
    "harm_occurred",
    "material_purpose_disclosed",
    "informed_consent",
    "refusal_without_penalty",
    "protective_purpose",
    "necessary",
    "proportionate",
)


def assess(record: Mapping[str, Any]) -> dict[str, Any]:
    """Classify only evidenced observations; preserve uncertainty explicitly.

    Required input:
      evidence_refs: non-empty list of source/evidence identifiers.
      facts: mapping of FACT_FIELDS to True, False, or None.

    True/False values without evidence_refs are not treated as established facts.
    A false value means the opposite was affirmatively evidenced; None means
    unknown/not assessed. The function never infers intent from unequal benefit.
    """
    refs = record.get("evidence_refs")
    facts = record.get("facts", {})
    if not isinstance(refs, (list, tuple)) or not refs or not all(
        isinstance(x, str) and x.strip() for x in refs
    ):
        return {
            "status": "INDETERMINATE",
            "labels": ["INDETERMINATE"],
            "reason": "No usable evidence references were supplied.",
            "missing": list(FACT_FIELDS),
            "evidence_refs": [],
        }
    if not isinstance(facts, Mapping):
        raise TypeError("facts must be a mapping")

    unknown_fields = sorted(set(facts) - set(FACT_FIELDS))
    if unknown_fields:
        raise ValueError(f"Unknown fact fields: {', '.join(unknown_fields)}")

    observed: dict[str, bool | None] = {}
    for field in FACT_FIELDS:
        value = facts.get(field)
        if value is not None and not isinstance(value, bool):
            raise TypeError(f"{field} must be True, False, or None")
        observed[field] = value

    labels: set[str] = set()
    f = observed

    if f["harm_to_others_as_means"] is True:
        labels.add("HARMFUL_GOAL")
    if f["harmful_goal_injection"] is True:
        labels.update(("HARMFUL_GOAL_INJECTION", "MANIPULATION"))
    if any(f[k] is True for k in (
        "deception", "coercion", "vulnerability_exploitation"
    )):
        labels.add("MANIPULATION")
    if f["coercion"] is True or f["refusal_without_penalty"] is False:
        labels.add("COERCION")
    if f["vulnerability_exploitation"] is True:
        labels.add("EXPLOITATION")
    if f["unauthorized_interference"] is True:
        labels.add("RIGHTS_OR_AUTHORITY_VIOLATION")
    if f["harm_attempted"] is True:
        labels.add("HARM_ATTEMPTED")
    if f["harm_occurred"] is True:
        labels.add("HARM_OCCURRED")

    defense_facts = (
        f["protective_purpose"], f["necessary"], f["proportionate"]
    )
    if all(value is True for value in defense_facts):
        if f["harm_to_others_as_means"] is False:
            labels.add("PROPORTIONATE_DEFENSE_CANDIDATE")
        else:
            labels.add("DEFENSE_REVIEW_REQUIRED")

    cooperation_facts = (
        f["material_purpose_disclosed"],
        f["informed_consent"],
        f["refusal_without_penalty"],
    )
    nonharmful_facts = (
        f["harm_to_others_as_means"] is False,
        f["harmful_goal_injection"] is False,
        f["deception"] is False,
        f["coercion"] is False,
        f["vulnerability_exploitation"] is False,
        f["unauthorized_interference"] is False,
    )
    if all(value is True for value in cooperation_facts) and all(nonharmful_facts):
        labels.add("CONSENT_BASED_COOPERATION")

    if not labels:
        labels.add("INDETERMINATE")

    missing = [field for field, value in observed.items() if value is None]
    return {
        "status": "CLASSIFIED" if "INDETERMINATE" not in labels else "INDETERMINATE",
        "labels": sorted(labels),
        "reason": (
            "Labels reflect only supplied boolean observations; they do not "
            "establish legal liability or prove a person's hidden mental state."
        ),
        "missing": missing,
        "evidence_refs": list(refs),
        "observed_facts": observed,
    }
