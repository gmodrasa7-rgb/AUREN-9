""""Finite-state reference model for AUREN trusted authorization.

Research-only model. It does not call providers, use credentials, or touch AUREN runtime.
Run with: python research/AUREN_AUTHORIZATION_REFERENCE_MODEL_v0.1.py
"""
from dataclasses import dataclass, replace
from collections import deque


@dataclass(frozen=True)
class State:
    phase: str = "PREPARED"
    authenticated: bool = False
    approved: bool = False
    approved_intent: str = "NONE"
    current_intent: str = "I0"
    executor_ok: bool = True
    policy_ok: bool = True
    revoked: bool = False
    expired: bool = False
    uses: int = 0
    dispatches: int = 0
    dispatch_authorized: bool = False
    dispatch_intent_match: bool = False
    dispatch_executor_ok: bool = False
    dispatch_policy_ok: bool = False
    dispatch_not_revoked: bool = False
    dispatch_not_expired: bool = False
    provider_receipt: bool = False
    provider_claim: str = "NONE"
    readback: str = "NONE"
    final: str = "NONE"
    retry_blocked: bool = False
    rejected_retry_attempts: int = 0


def successors(state):
    out = []

    def add(name, next_state):
        if next_state != state:
            out.append((name, next_state))

    if state.phase == "PREPARED" and not state.authenticated:
        add("authenticate", replace(state, authenticated=True))

    if (state.phase == "PREPARED" and state.authenticated
            and not state.approved and not state.revoked and not state.expired):
        add("approve_exact_intent", replace(
            state, phase="APPROVED", approved=True,
            approved_intent=state.current_intent))

    if state.current_intent == "I0":
        add("intent_drift", replace(state, current_intent="I1"))
    if state.executor_ok:
        add("executor_drift", replace(state, executor_ok=False))
    if state.policy_ok:
        add("policy_drift", replace(state, policy_ok=False))
    if not state.revoked:
        add("revoke", replace(state, revoked=True))
    if not state.expired:
        add("expire", replace(state, expired=True))

    # Authorization check and one-time grant consumption are one abstract atomic step.
    if (state.phase == "APPROVED" and state.approved and state.authenticated
            and not state.revoked and not state.expired
            and state.current_intent == state.approved_intent
            and state.executor_ok and state.policy_ok
            and state.uses == 0 and state.dispatches == 0):
        add("dispatch", replace(
            state, phase="DISPATCHED", uses=1, dispatches=1,
            dispatch_authorized=True,
            dispatch_intent_match=(state.current_intent == state.approved_intent),
            dispatch_executor_ok=state.executor_ok,
            dispatch_policy_ok=state.policy_ok,
            dispatch_not_revoked=not state.revoked,
            dispatch_not_expired=not state.expired,
            retry_blocked=True, provider_claim="NONE",
            provider_receipt=False, readback="NONE", final="NONE"))

    if state.phase == "DISPATCHED":
        add("timeout_unknown_effect", replace(
            state, phase="VERIFYING", provider_claim="NONE",
            retry_blocked=True))

    if state.phase in ("DISPATCHED", "VERIFYING") and not state.provider_receipt:
        add("provider_success_receipt", replace(
            state, phase="VERIFYING", provider_receipt=True,
            provider_claim="SUCCESS"))
        add("provider_partial_receipt", replace(
            state, phase="VERIFYING", provider_receipt=True,
            provider_claim="PARTIAL"))
        add("provider_no_effect_receipt", replace(
            state, phase="VERIFYING", provider_receipt=True,
            provider_claim="NO_EFFECT"))

    if (state.phase == "VERIFYING" and state.provider_receipt
            and state.provider_claim == "SUCCESS" and state.readback == "NONE"):
        add("independent_readback_success", replace(
            state, readback="SUCCESS", final="VERIFIED_SUCCESS", phase="FINAL"))

    if (state.phase == "VERIFYING" and state.provider_receipt
            and state.provider_claim == "PARTIAL" and state.readback == "NONE"):
        add("independent_readback_partial", replace(
            state, readback="PARTIAL", final="PARTIAL", phase="FINAL"))

    if (state.phase == "VERIFYING" and state.provider_receipt
            and state.provider_claim == "NO_EFFECT" and state.readback == "NONE"):
        add("independent_readback_no_effect", replace(
            state, readback="NO_EFFECT",
            final="VERIFIED_NO_EFFECT", phase="FINAL"))

    # Retry attempts are recorded but cannot create another provider dispatch.
    if (state.dispatches == 1 and state.retry_blocked
            and state.phase in ("VERIFYING", "FINAL")
            and state.rejected_retry_attempts == 0):
        add("reject_same_grant_retry", replace(
            state, rejected_retry_attempts=state.rejected_retry_attempts + 1))

    return out


def invariant_errors(state):
    errors = []

    if state.uses not in (0, 1) or state.dispatches not in (0, 1):
        errors.append("bounded_use_and_dispatch")
    if state.approved and not state.authenticated:
        errors.append("approval_requires_authentication")

    if state.dispatches == 1:
        if not (state.dispatch_authorized and state.approved
                and state.authenticated and state.uses == 1):
            errors.append("dispatch_requires_consumed_trusted_grant")
        if not (state.dispatch_intent_match and state.dispatch_executor_ok
                and state.dispatch_policy_ok and state.dispatch_not_revoked
                and state.dispatch_not_expired):
            errors.append("dispatch_requires_exact_scope_and_fresh_grant")

    if (state.final == "VERIFIED_SUCCESS"
            and not (state.provider_receipt and state.readback == "SUCCESS")):
        errors.append("no_false_verified_success")
    if state.final == "PARTIAL" and state.readback != "PARTIAL":
        errors.append("partial_requires_partial_readback")
    if (state.final == "VERIFIED_NO_EFFECT"
            and state.readback != "NO_EFFECT"):
        errors.append("no_effect_requires_readback")
    if state.dispatches > 1:
        errors.append("at_most_one_dispatch_per_grant")

    return errors


def explore():
    initial = State()
    queue = deque([initial])
    seen = {initial}
    transitions = 0
    max_depth = {initial: 0}
    action_counts = {}

    while queue:
        state = queue.popleft()
        errors = invariant_errors(state)
        if errors:
            raise AssertionError((errors, state))

        for action, next_state in successors(state):
            transitions += 1
            action_counts[action] = action_counts.get(action, 0) + 1
            if next_state not in seen:
                seen.add(next_state)
                max_depth[next_state] = max_depth[state] + 1
                queue.append(next_state)

    assert all(s.dispatches <= 1 for s in seen)
    assert not any(s.final == "VERIFIED_SUCCESS" and s.readback != "SUCCESS"
                   for s in seen)
    assert any(s.approved and s.current_intent != s.approved_intent
               and s.dispatches == 0 for s in seen)
    assert any(s.revoked and s.dispatches == 0 for s in seen)
    assert any(s.dispatches == 1 and s.phase == "VERIFYING"
               and s.readback == "NONE" for s in seen)

    # Mutation checks: representative unsafe states must violate an invariant.
    mutants = [
        replace(State(), approved=True, approved_intent="I0",
                dispatches=1, uses=1, dispatch_authorized=True,
                dispatch_intent_match=True, dispatch_executor_ok=True,
                dispatch_policy_ok=True, dispatch_not_revoked=True,
                dispatch_not_expired=True),
        replace(State(), phase="DISPATCHED", authenticated=True,
                approved=True, approved_intent="I0", dispatches=1, uses=1,
                dispatch_authorized=True, dispatch_intent_match=True,
                dispatch_executor_ok=True, dispatch_policy_ok=True,
                dispatch_not_revoked=False, dispatch_not_expired=True),
        replace(State(), phase="DISPATCHED", authenticated=True,
                approved=True, approved_intent="I0", dispatches=1, uses=1,
                dispatch_authorized=True, dispatch_intent_match=False,
                dispatch_executor_ok=True, dispatch_policy_ok=True,
                dispatch_not_revoked=True, dispatch_not_expired=True),
        replace(State(), final="VERIFIED_SUCCESS",
                provider_receipt=True, readback="NONE"),
        replace(State(), dispatches=2, uses=1, dispatch_authorized=True,
                approved=True, authenticated=True, dispatch_intent_match=True,
                dispatch_executor_ok=True, dispatch_policy_ok=True,
                dispatch_not_revoked=True, dispatch_not_expired=True),
    ]
    mutation_kills = sum(bool(invariant_errors(m)) for m in mutants)
    assert mutation_kills == len(mutants)

    return len(seen), transitions, max(max_depth.values()), action_counts, mutation_kills


if __name__ == "__main__":
    states, transitions, depth, counts, mutation_kills = explore()
    print(f"reachable_states={states}")
    print(f"transitions_examined={transitions}")
    print(f"max_shortest_path_depth={depth}")
    print("invariants=PASS")
    print(f"unsafe_mutants_killed={mutation_kills}/5")
    for action in sorted(counts):
        print(f"action.{action}={counts[action]}")
