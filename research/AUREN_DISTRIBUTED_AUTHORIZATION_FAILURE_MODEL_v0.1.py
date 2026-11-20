"""Bounded distributed-failure reference model for AUREN authorization.

Research-only. Synthetic state only; no credentials, providers, network calls,
production code, database, schema, or automation are touched.

Run:
  python research/AUREN_DISTRIBUTED_AUTHORIZATION_FAILURE_MODEL_v0.1.py

The model is deliberately bounded and abstract. It demonstrates counterexample
traces; it is not a proof of a deployed implementation.
"""
from dataclasses import dataclass, replace
from collections import deque


@dataclass(frozen=True)
class State:
    consumed: bool = False
    outbox: bool = False
    revoked: bool = False
    prechecked: bool = False
    dispatch_committed: bool = False
    dispatch_before_revoke: bool = False
    request_sent: bool = False
    request_sent_before_revoke: bool = False
    op_id: int = 0
    next_op_id: int = 1
    provider_effects: int = 0
    request_inflight: bool = False
    provider_seen_op_id: int = 0
    provider_key_retained: bool = True
    receipt_durable: bool = False
    db_epoch: int = 0
    checkpoint_epoch: int = 0
    rollback_blocked: bool = False
    readback: int = -1
    readback_independent: bool = True
    final: str = "NONE"


def successors(state):
    out = []

    def add(action, next_state):
        if next_state is not None and next_state != state:
            out.append((action, next_state))

    # Authorization consumption and durable outbox creation share one
    # abstract transaction/linearization boundary.
    if (not state.consumed and not state.revoked
            and not state.rollback_blocked):
        add("atomic_authorize_and_persist_outbox", replace(
            state, consumed=True, outbox=True, dispatch_committed=True,
            dispatch_before_revoke=True, op_id=state.next_op_id,
            next_op_id=state.next_op_id + 1, db_epoch=1))

    # Deliberately unsafe split check/dispatch path for race counterexamples.
    if not state.prechecked and not state.revoked:
        add("unsafe_precheck", replace(state, prechecked=True))
    if (state.prechecked and state.revoked
            and not state.dispatch_committed):
        add("unsafe_dispatch_after_revoke", replace(
            state, dispatch_committed=True, dispatch_before_revoke=False,
            request_sent=True, request_sent_before_revoke=False,
            op_id=state.next_op_id, next_op_id=state.next_op_id + 1,
            provider_effects=min(2, state.provider_effects + 1)))

    if not state.revoked:
        add("revoke", replace(state, revoked=True))

    # Safe relay: revalidate revocation/fencing immediately before sending.
    if (state.outbox and not state.request_inflight
            and not state.receipt_durable and not state.revoked):
        add("fenced_relay_send", replace(
            state, request_sent=True, request_sent_before_revoke=True,
            request_inflight=True))

    # Unsafe mutant: stale worker sends an old outbox item after revocation.
    if (state.outbox and state.revoked and not state.request_inflight
            and not state.receipt_durable):
        add("unsafe_stale_relay_send_after_revoke", replace(
            state, request_sent=True, request_sent_before_revoke=False,
            request_inflight=True))

    if state.request_inflight:
        if (state.provider_seen_op_id == state.op_id
                and state.provider_key_retained):
            add("provider_dedupe_same_key",
                replace(state, request_inflight=False))
        else:
            add("provider_apply", replace(
                state, provider_effects=min(2, state.provider_effects + 1),
                provider_seen_op_id=state.op_id, request_inflight=False))

    if state.provider_effects > 0 and not state.receipt_durable:
        add("provider_response_lost",
            replace(state, request_inflight=False))
        add("persist_provider_receipt",
            replace(state, receipt_durable=True))

    if state.provider_key_retained:
        add("expire_provider_idempotency_key",
            replace(state, provider_key_retained=False))

    if state.db_epoch > state.checkpoint_epoch:
        add("write_independent_checkpoint",
            replace(state, checkpoint_epoch=state.db_epoch))

    # Restore an older local DB snapshot; provider state and the external
    # checkpoint intentionally remain outside the restored DB snapshot.
    if state.db_epoch == 1:
        add("restore_old_db_snapshot", replace(
            state, consumed=False, outbox=False, dispatch_committed=False,
            dispatch_before_revoke=False, request_sent=False,
            request_sent_before_revoke=False, op_id=0, db_epoch=0,
            receipt_durable=False, readback=-1, final="NONE"))

    if (state.db_epoch < state.checkpoint_epoch
            and not state.rollback_blocked):
        add("detect_checkpoint_mismatch", replace(
            state, rollback_blocked=True, final="BLOCKED_ROLLBACK"))

    if (state.provider_effects > 0 and state.readback < 0
            and not state.rollback_blocked):
        add("independent_readback", replace(
            state, readback=state.provider_effects,
            readback_independent=True,
            final=("VERIFIED_SUCCESS" if state.provider_effects == 1
                   else "DUPLICATE_EFFECT")))
        # Unsafe mutant: the second query shares the original failure domain.
        add("correlated_readback_mutant", replace(
            state, readback=state.provider_effects,
            readback_independent=False,
            final=("VERIFIED_SUCCESS" if state.provider_effects == 1
                   else "DUPLICATE_EFFECT")))

    return out


def invariant_errors(state):
    errors = []
    if state.dispatch_committed and not state.dispatch_before_revoke:
        errors.append("authorization_dispatch_commit_after_revoke")
    if state.request_sent and not state.request_sent_before_revoke:
        errors.append("provider_request_sent_after_revoke")
    if state.provider_effects > 1:
        errors.append("duplicate_provider_effect")
    if state.final == "VERIFIED_SUCCESS" and not (
        state.readback == 1 and state.readback_independent
        and not state.rollback_blocked
    ):
        errors.append("false_verified_success")
    if (state.rollback_blocked
            and state.db_epoch >= state.checkpoint_epoch):
        errors.append("rollback_block_without_checkpoint_mismatch")
    return errors


def explore(max_depth=12):
    initial = State()
    queue = deque([(initial, [])])
    seen = {(initial, 0)}
    transitions = 0
    counterexamples = {}

    while queue:
        state, trace = queue.popleft()
        for error in invariant_errors(state):
            counterexamples.setdefault(error, trace)

        if len(trace) >= max_depth:
            continue

        for action, next_state in successors(state):
            transitions += 1
            key = (next_state, len(trace) + 1)
            if key not in seen:
                seen.add(key)
                queue.append((next_state, trace + [action]))

    return len(seen), transitions, counterexamples


def find_trace(predicate, max_depth=12):
    initial = State()
    queue = deque([(initial, [])])
    seen = {(initial, 0)}

    while queue:
        state, trace = queue.popleft()
        if predicate(state, trace):
            return trace
        if len(trace) >= max_depth:
            continue
        for action, next_state in successors(state):
            key = (next_state, len(trace) + 1)
            if key not in seen:
                seen.add(key)
                queue.append((next_state, trace + [action]))
    return None


if __name__ == "__main__":
    state_depth_pairs, transitions, counterexamples = explore(12)
    print("bounded_depth=12")
    print(f"state_depth_pairs={state_depth_pairs}")
    print(f"transitions_examined={transitions}")

    for error, trace in sorted(counterexamples.items()):
        print(f"COUNTEREXAMPLE.{error}=" + " -> ".join(trace))

    scenarios = [
        ("revoke_before_relay_blocks",
         lambda s, p: s.revoked and s.outbox and not s.request_sent),
        ("revoke_after_send_inflight",
         lambda s, p: s.revoked and s.request_sent_before_revoke
         and s.request_inflight),
        ("rollback_replay_duplicate",
         lambda s, p: s.provider_effects > 1
         and "restore_old_db_snapshot" in p),
        ("rollback_reauthorization_duplicate",
         lambda s, p: s.provider_effects > 1
         and "restore_old_db_snapshot" in p and s.op_id >= 2
         and not s.revoked),
        ("anchored_rollback_blocked", lambda s, p: s.rollback_blocked),
        ("effect_without_durable_receipt",
         lambda s, p: s.provider_effects > 0 and not s.receipt_durable
         and s.readback < 0),
    ]
    for name, predicate in scenarios:
        trace = find_trace(predicate)
        print(f"TRACE.{name}=" + (" -> ".join(trace)
                                  if trace is not None else "NOT_FOUND"))
