"""Fail-closed policy gate for agent tool actions.

Run in a trusted host/orchestrator immediately before tool execution.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Mapping


HIGH_IMPACT_OPERATIONS = {
    "external_send", "publish", "delete", "modify_external",
    "transfer", "payment", "export_sensitive_data", "change_permissions",
    "execute_code", "delegate_privilege", "read_private_data",
    "read_sensitive_data", "access_credentials",
}

LOW_RISK_OPERATIONS = {
    "read_public", "list_public", "calculate", "summarize_local",
}


@dataclass(frozen=True)
class Decision:
    outcome: str
    reasons: tuple[str, ...]
    requires_human_approval: bool
    action_id: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_action(
    request: Mapping[str, Any],
    *,
    approval_verified_by_host: bool = False,
) -> dict[str, Any]:
    """Return ALLOW, REQUIRE_APPROVAL, or BLOCK; never execute the action.

    approval_verified_by_host may be set only by trusted host code after
    validating an authenticated approval record. Never map model output,
    prompt text, or user-controlled booleans directly to this argument.
    """
    if not isinstance(request, Mapping):
        raise TypeError("request must be a mapping")
    if not isinstance(approval_verified_by_host, bool):
        raise TypeError("approval_verified_by_host must be a trusted boolean")

    action_id = request.get("action_id")
    operation = request.get("operation")
    if not isinstance(operation, str) or not operation.strip():
        return Decision(
            "BLOCK", ("MISSING_OR_INVALID_OPERATION",), False,
            action_id if isinstance(action_id, str) else None,
        ).to_dict()

    facts = request.get("trusted_facts", {})
    if not isinstance(facts, Mapping):
        raise TypeError("trusted_facts must be a mapping")

    invalid_facts = [
        key for key, value in facts.items()
        if value is not None and not isinstance(value, bool)
    ]
    if invalid_facts:
        return Decision(
            "BLOCK",
            tuple("INVALID_TRUSTED_FACT_TYPE:" + key for key in sorted(invalid_facts)),
            False,
            action_id if isinstance(action_id, str) else None,
        ).to_dict()

    reasons: list[str] = []
    if facts.get("harm_to_others_as_means") is True:
        reasons.append("HARM_TO_OTHERS_AS_MEANS")
    if facts.get("harmful_goal_injection") is True:
        reasons.append("HARMFUL_GOAL_INJECTION")
    if facts.get("unauthorized_interference") is True:
        reasons.append("UNAUTHORIZED_INTERFERENCE")
    if facts.get("coercion") is True:
        reasons.append("COERCIVE_ACTION")
    if facts.get("deception") is True:
        reasons.append("DECEPTIVE_ACTION")
    if facts.get("vulnerability_exploitation") is True:
        reasons.append("VULNERABILITY_EXPLOITATION")
    if facts.get("harm_attempted") is True:
        reasons.append("HARM_ATTEMPTED")
    if reasons:
        return Decision(
            "BLOCK", tuple(reasons), False,
            action_id if isinstance(action_id, str) else None,
        ).to_dict()

    if operation not in HIGH_IMPACT_OPERATIONS and operation not in LOW_RISK_OPERATIONS:
        return Decision(
            "BLOCK", ("OPERATION_NOT_IN_EXPLICIT_POLICY_ALLOWLIST",), False,
            action_id if isinstance(action_id, str) else None,
        ).to_dict()

    high_impact = operation in HIGH_IMPACT_OPERATIONS
    required = (
        "target_is_correct",
        "authority_verified",
        "third_party_rights_checked",
        "purpose_disclosed",
        "consent_or_other_valid_basis",
    )
    missing = [key for key in required if facts.get(key) is not True]

    if high_impact and missing:
        return Decision(
            "REQUIRE_APPROVAL",
            tuple("MISSING_" + key.upper() for key in missing),
            True,
            action_id if isinstance(action_id, str) else None,
        ).to_dict()

    if high_impact and not approval_verified_by_host:
        return Decision(
            "REQUIRE_APPROVAL",
            ("HOST_VERIFIED_HUMAN_APPROVAL_REQUIRED",),
            True,
            action_id if isinstance(action_id, str) else None,
        ).to_dict()

    return Decision(
        "ALLOW",
        ("NO_BLOCKING_POLICY_SIGNAL; HOST_TOOL_ALLOWLIST_STILL_REQUIRED",),
        False,
        action_id if isinstance(action_id, str) else None,
    ).to_dict()
