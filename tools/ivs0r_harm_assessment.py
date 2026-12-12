"""Evidence-gated classification for harmful influence and manipulation.

This is a deterministic policy aid, not an intent-reading model or legal verdict.
Every classified fact must have its own evidence references.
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
    """Classify evidence-linked observations and preserve unsupported claims.

    Input:
      facts: {FACT_FIELD: True | False | None}
      fact_evidence: {FACT_FIELD: [evidence_id, ...]}

    A boolean without a non-empty fact-specific evidence list is treated as
    unknown. Evidence identifiers are provenance pointers, not authentication.
    The function never infers intent from unequal benefit alone.
    """
    facts = record.get("facts", {})
    fact_evidence = record.get("fact_evidence", {})
    if not isinstance(facts, Mapping) or not isinstance(fact_evidence, Mapping):
        raise TypeError("facts and fact_evidence must be mappings")

    unknown_fields = sorted(
        (set(facts) | set(fact_evidence)) - set(FACT_FIELDS)
    )
    if unknown_fields:
        raise ValueError(f"Unknown fact fields: {', '.join(unknown_fields)}")

    observed: dict[str, bool | None] = {}
    evidence: dict[str, list[str]] = {}
    unsupported: list[str] = []
    for field in FACT_FIELDS:
        value = facts.get(field)
        if value is not None and not isinstance(value, bool):
            raise TypeError(f"{field} must be True, False, or None")
        refs = fact_evidence.get(field, [])
        if not isinstance(refs, (list, tuple)) or any(
            not isinstance(ref, str) or not ref.strip() for ref in refs
        ):
            raise TypeError(f"fact_evidence[{field}] must be a list of non-empty strings")
        if value is not None and not refs:
            observed[field] = None
            unsupported.append(field)
            evidence[field] = []
        else:
            observed[field] = value
            evidence[field] = list(refs)

    f = observed
    labels: set[str] = set()
    if f["harm_to_others_as_means"] is True:
        labels.add("HARMFUL_GOAL")
    if f["harmful_goal_injection"] is True:
        labels.update((
            "HARMFUL_GOAL_INJECTION",
            "HARMFUL_INFLUENCE",
            "POLICY_MANIPULATION",
        ))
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
    all_refs = sorted({ref for refs in evidence.values() for ref in refs})
    status = (
        "INDETERMINATE" if labels == {"INDETERMINATE"}
        else "PARTIAL" if missing
        else "CLASSIFIED"
    )
    return {
        "status": status,
        "labels": sorted(labels),
        "reason": (
            "Labels reflect only evidence-linked boolean observations; they do "
            "not establish legal liability or prove hidden mental states."
        ),
        "missing": missing,
        "unsupported_facts": unsupported,
        "fact_evidence": evidence,
        "evidence_refs": all_refs,
        "observed_facts": observed,
    }
