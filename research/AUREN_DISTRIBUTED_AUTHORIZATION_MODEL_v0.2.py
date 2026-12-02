"""AUREN distributed authorization model v0.2.
Research-only finite model. No runtime/provider/credentials/database access.
Run: python research/AUREN_DISTRIBUTED_AUTHORIZATION_MODEL_v0.2.py
"""
from dataclasses import dataclass, replace
from collections import deque

@dataclass(frozen=True)
class S:
    approved: bool = False
    consumed: bool = False
    outbox: bool = False
    revoked: bool = False
    auth_epoch: int = 0
    relay_token: int = 0
    provider_fence: int = 0
    sent: bool = False
    accepted: bool = False
    op_id: int = 1
    key_alive: bool = True
    provider_seen: int = 0
    effects: int = 0
    receipt: bool = False
    unknown: bool = False
    db_epoch: int = 0
    checkpoint: int = 0
    blocked: bool = False
    readback: int = -1
    readback_independent: bool = False
    verified: bool = False

def successors(s, provider_fences=True):
    out=[]
    def add(name,n):
        if n != s: out.append((name,n))
    # Local transaction: exact approval consumption and outbox persistence.
    if not s.approved and not s.revoked and not s.blocked:
        add("commit_approval_and_outbox", replace(
            s, approved=True, consumed=True, outbox=True, db_epoch=1))
    if not s.revoked:
        add("revoke", replace(s, revoked=True, auth_epoch=s.auth_epoch+1))
    # New lease generations are monotonic. A stale worker keeps its old token.
    if s.outbox and s.relay_token < 2 and not s.blocked:
        add("claim_new_relay_generation", replace(s, relay_token=s.relay_token+1))
    # Sink-side fence is required. Provider must atomically reject old generations.
    # For strict revoke semantics, provider must also know/enforce the current auth epoch.
    if (s.outbox and s.consumed and not s.sent and not s.blocked
        and s.relay_token > s.provider_fence
        and (not provider_fences or not s.revoked)):
        add("provider_accepts_fenced_send", replace(
            s, sent=True, accepted=True, provider_fence=s.relay_token,
            effects=s.effects + (0 if s.key_alive and s.provider_seen == s.op_id else 1),
            provider_seen=s.op_id))
    if s.accepted and not s.receipt:
        add("provider_response_lost", replace(s, unknown=True))
        add("persist_receipt", replace(s, receipt=True, unknown=False))
    if s.key_alive:
        add("expire_idempotency_key", replace(s,key_alive=False))
    if s.db_epoch > s.checkpoint:
        add("persist_external_checkpoint", replace(s,checkpoint=s.db_epoch))
    if s.db_epoch > 0:
        add("restore_old_db_snapshot", replace(
            s, approved=False, consumed=False, outbox=False, sent=False,
            accepted=False, receipt=False, unknown=False, db_epoch=0,
            readback=-1, verified=False))
    if s.db_epoch < s.checkpoint and not s.blocked:
        add("detect_rollback_and_block", replace(s,blocked=True))
    if s.effects and s.readback < 0:
        add("independent_readback", replace(
            s,readback=s.effects,readback_independent=True,
            verified=(s.effects == 1 and not s.blocked)))
        add("correlated_readback_mutant", replace(
            s,readback=s.effects,readback_independent=False,
            verified=(s.effects == 1 and not s.blocked)))
    return out

def errors(s):
    e=[]
    if s.sent and not (s.approved and s.consumed and s.outbox):
        e.append("send_without_approved_durable_operation")
    if s.verified and not (s.readback == 1 and s.readback_independent and not s.blocked):
        e.append("false_verified_success")
    if s.blocked and s.db_epoch >= s.checkpoint:
        e.append("invalid_rollback_block")
    if s.effects > 1:
        e.append("duplicate_effect")
    return e

def explore(depth=12, provider_fences=True):
    q=deque([(S(),[])])
    seen={(S(),0)}
    transitions=0
    bad={}
    while q:
        s,path=q.popleft()
        for err in errors(s): bad.setdefault(err,path)
        if len(path)>=depth: continue
        for name,n in successors(s,provider_fences):
            transitions+=1
            k=(n,len(path)+1)
            if k not in seen:
                seen.add(k); q.append((n,path+[name]))
    return len(seen),transitions,bad

def run_checks():
    # 1. A revoked operation cannot be sent by a conforming provider-fenced path.
    s=S(approved=True,consumed=True,outbox=True,revoked=True,auth_epoch=1,relay_token=1)
    assert not any(n.sent for _,n in successors(s,provider_fences=True))
    # 2. A stale relay generation cannot overwrite a newer accepted fence.
    s=S(approved=True,consumed=True,outbox=True,relay_token=1,provider_fence=2)
    assert not any(n.sent for _,n in successors(s,provider_fences=True))
    # 3. A provider without revocation fencing cannot guarantee remote revoke.
    s=S(approved=True,consumed=True,outbox=True,revoked=True,auth_epoch=1,relay_token=1)
    assert any(n.sent for _,n in successors(s,provider_fences=False))
    # 4. Unknown outcome remains distinct from no effect.
    s=S(accepted=True,effects=1)
    assert any(n.unknown for name,n in successors(s) if name=="provider_response_lost")
    # 5. External checkpoint detects restored older DB state.
    s=S(db_epoch=0,checkpoint=1)
    assert any(n.blocked for name,n in successors(s) if name=="detect_rollback_and_block")
    # 6. Correlated readback cannot produce verified success.
    s=S(effects=1)
    assert any(not n.verified for name,n in successors(s) if name=="correlated_readback_mutant")
    # 7. Reusing same operation ID within key retention is deduplicated.
    s=S(approved=True,consumed=True,outbox=True,relay_token=1,provider_fence=0,
        key_alive=True,provider_seen=1,op_id=1)
    n=[n for name,n in successors(s) if name=="provider_accepts_fenced_send"][0]
    assert n.effects==0
    # 8. Key expiry means no global exactly-once guarantee: retry can duplicate.
    s=replace(s,key_alive=False,effects=1)
    n=[n for name,n in successors(s) if name=="provider_accepts_fenced_send"][0]
    assert n.effects==2
    print("checks=8/8 PASS")
    for fences in (True,False):
        states,trans,bad=explore(provider_fences=fences)
        print(f"provider_fences={fences} state_depth_pairs={states} transitions={trans} invariant_counterexample_types={sorted(bad)}")
    print("scope=bounded synthetic model; NOT TLC; NOT production proof")

if __name__=="__main__":
    run_checks()
