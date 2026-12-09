"""AUREN sink-bound authorization model v0.5.
Research-only synthetic reference model. No network, credentials, DB or real provider.
The Provider.commit() method is the modeled atomic sink linearization point.
"""
from dataclasses import dataclass
from typing import Dict, Tuple

class Reject(Exception):
    pass

@dataclass(frozen=True)
class Request:
    op_id: str
    idem_key: str
    payload_hash: str
    principal: str
    actor: str
    scope: str
    resource: str
    effect_type: str
    approved_epoch: int
    worker_id: str
    worker_fence: int

@dataclass(frozen=True)
class Receipt:
    op_id: str
    idem_key: str
    payload_hash: str
    principal: str
    actor: str
    scope: str
    resource: str
    effect_type: str
    accepted_epoch: int
    accepted_fence: int
    effect_seq: int

class Provider:
    """Atomic sink model. Durable operation tombstones are assumed never GC'd."""
    def __init__(self, supports_epoch=True):
        self.supports_epoch = supports_epoch
        self.min_epoch: Dict[str, int] = {}
        self.fence: Dict[str, int] = {}
        self.key_index: Dict[Tuple[str, str, str], Tuple[str, str, Receipt]] = {}
        self.response_cache: Dict[Tuple[str, str, str], Receipt] = {}
        self.operation_ledger: Dict[Tuple[str, str], Tuple[str, Receipt]] = {}
        self.effects: Dict[Tuple[str, str], list] = {}

    def propagate_epoch(self, scope, epoch):
        old = self.min_epoch.get(scope, 0)
        if epoch < old:
            raise Reject("epoch rollback")
        self.min_epoch[scope] = epoch

    def expire_idempotency_cache(self, scope, principal, key):
        # Expire only the disposable response cache. Durable operation and key
        # tombstones remain authoritative for late retries.
        self.response_cache.pop((scope, principal, key), None)

    def commit(self, req: Request) -> Receipt:
        key_id = (req.scope, req.principal, req.idem_key)
        # 0. Fast-path replay is still bound to the original operation and payload.
        cached = self.response_cache.get(key_id)
        if cached is not None:
            if cached.op_id != req.op_id or cached.payload_hash != req.payload_hash:
                raise Reject("idempotency key rebound to different operation or payload")
            self._same_identity(cached, req)
            return cached

        # 1. Resolve an already committed operation before checking a new fence.
        # This is a receipt replay only; it cannot create another effect.
        op_key = (req.scope, req.op_id)
        prior_op = self.operation_ledger.get(op_key)
        if prior_op is not None:
            prior_hash, prior_receipt = prior_op
            if prior_hash != req.payload_hash:
                raise Reject("operation ID reused with different payload")
            self._same_identity(prior_receipt, req)
            self.response_cache[key_id] = prior_receipt
            return prior_receipt

        # 2. Enforce key binding even if the response cache has expired.
        prior_key = self.key_index.get(key_id)
        if prior_key is not None:
            prior_op_id, prior_hash, prior_receipt = prior_key
            if prior_op_id != req.op_id or prior_hash != req.payload_hash:
                raise Reject("idempotency key rebound to different operation or payload")
            self._same_identity(prior_receipt, req)
            self.response_cache[key_id] = prior_receipt
            return prior_receipt

        # 3. All checks below are atomic with the protected effect commit.
        current_epoch = self.min_epoch.get(req.scope, 0)
        if self.supports_epoch and req.approved_epoch != current_epoch:
            raise Reject("authorization epoch is not current at sink")
        fence_key = (req.scope, req.resource)
        current_fence = self.fence.get(fence_key, 0)
        if req.worker_fence <= current_fence:
            raise Reject("stale worker fencing token")

        seq_key = (req.scope, req.resource)
        seq = len(self.effects.get(seq_key, [])) + 1
        receipt = Receipt(
            req.op_id, req.idem_key, req.payload_hash, req.principal,
            req.actor, req.scope, req.resource, req.effect_type,
            req.approved_epoch, req.worker_fence, seq
        )
        # Atomic transaction in the model: effect + operation tombstone + key binding.
        self.effects.setdefault(seq_key, []).append((req.op_id, req.payload_hash))
        self.operation_ledger[op_key] = (req.payload_hash, receipt)
        self.key_index[key_id] = (req.op_id, req.payload_hash, receipt)
        self.response_cache[key_id] = receipt
        self.fence[fence_key] = req.worker_fence
        return receipt

    @staticmethod
    def _same_identity(receipt, req):
        expected = (receipt.principal, receipt.actor, receipt.scope,
                    receipt.resource, receipt.effect_type, receipt.idem_key)
        actual = (req.principal, req.actor, req.scope,
                  req.resource, req.effect_type, req.idem_key)
        if expected != actual:
            raise Reject("operation identity or scope mismatch")

    def lookup_operation(self, scope, op_id):
        item = self.operation_ledger.get((scope, op_id))
        return None if item is None else item[1]

@dataclass(frozen=True)
class FailureDomainIdentity:
    """Identity attributes supplied by an independently governed trust inventory."""
    infrastructure: str
    administration: str
    storage: str
    signing_authority: str


class IndependentWitness:
    """Separate evidence store; domain independence is an external trust assumption."""
    def __init__(self, witness_identity, trusted_provider_identity):
        self.witness_identity = witness_identity
        self.trusted_provider_identity = trusted_provider_identity
        self.records = {}

    def observe(self, receipt):
        self.records[(receipt.scope, receipt.op_id)] = receipt

    def verify(self, receipt):
        fields = ("infrastructure", "administration", "storage", "signing_authority")
        if any(
            getattr(self.witness_identity, field) ==
            getattr(self.trusted_provider_identity, field)
            for field in fields
        ):
            raise Reject("witness shares a provider trust/failure domain")
        seen = self.records.get((receipt.scope, receipt.op_id))
        if seen != receipt:
            raise Reject("independent witness missing or mismatched")
        return "VERIFIED_SUCCESS"

class Controller:
    def __init__(self, provider):
        self.provider = provider
        self.epoch: Dict[str, int] = {}
        self.revoked = set()
        self.next_fence: Dict[Tuple[str, str], int] = {}
        self.worker_fences = {}
        self.pending = {}
        self.receipts = {}

    def approve(self, op_id, key, payload_hash, principal, actor,
                scope, resource, effect_type):
        if scope in self.revoked:
            raise Reject("local authority revoked for scope")
        return (op_id, key, payload_hash, principal, actor, scope,
                resource, effect_type, self.epoch.get(scope, 0))

    def claim_worker(self, scope, resource, worker_id):
        k = (scope, resource)
        n = self.next_fence.get(k, 0) + 1
        self.next_fence[k] = n
        self.worker_fences[(scope, resource, worker_id)] = n
        return n

    def make_request(self, approval, worker_id):
        (op_id, key, payload_hash, principal, actor, scope, resource,
         effect_type, epoch) = approval
        fence = self.worker_fences.get((scope, resource, worker_id))
        if fence is None:
            raise Reject("worker has no resource-scoped fence")
        return Request(op_id, key, payload_hash, principal, actor, scope,
                       resource, effect_type, epoch, worker_id, fence)

    def revoke(self, scope):
        self.revoked.add(scope)
        self.epoch[scope] = self.epoch.get(scope, 0) + 1

    def propagate_revoke(self, scope):
        self.provider.propagate_epoch(scope, self.epoch[scope])

    def dispatch(self, req, lose_response=False):
        self.pending[(req.scope, req.op_id)] = req
        receipt = self.provider.commit(req)
        if lose_response:
            return "UNKNOWN_EFFECT"
        self.receipts[(req.scope, req.op_id)] = receipt
        self.pending.pop((req.scope, req.op_id), None)
        return receipt

    def reconcile(self, scope, op_id):
        # Provider query can resolve operation outcome, but is not independent proof.
        receipt = self.provider.lookup_operation(scope, op_id)
        if receipt is None:
            return "UNKNOWN_EFFECT"
        self.receipts[(scope, op_id)] = receipt
        self.pending.pop((scope, op_id), None)
        return "COMMITTED_UNVERIFIED"

def mk(controller, op="op1", key="key1", payload="hash1", principal="p1",
       actor="agent1", scope="scope1", resource="r1", effect="write",
       worker="w1"):
    a = controller.approve(op, key, payload, principal, actor, scope,
                           resource, effect)
    controller.claim_worker(scope, resource, worker)
    return controller.make_request(a, worker)

def run_tests():
    tests = []
    def check(name, fn):
        fn()
        tests.append(name)

    def stale_epoch_rejected_after_propagation():
        p=Provider(); c=Controller(p); r=mk(c)
        c.revoke("scope1"); c.propagate_revoke("scope1")
        try: c.dispatch(r); raise AssertionError("stale epoch accepted")
        except Reject as e: assert "epoch" in str(e)

    def pre_propagation_window_is_explicit():
        p=Provider(); c=Controller(p); r=mk(c)
        c.revoke("scope1"); c.dispatch(r)
        assert len(p.effects[("scope1","r1")]) == 1

    def provider_without_epoch_support_cannot_enforce_remote_revoke():
        p=Provider(False); c=Controller(p); r=mk(c)
        c.revoke("scope1"); c.propagate_revoke("scope1"); c.dispatch(r)
        assert len(p.effects[("scope1","r1")]) == 1

    def stale_worker_fence_rejected():
        p=Provider(); c=Controller(p)
        old=mk(c,op="op1",key="key1",worker="old")
        new=mk(c,op="op2",key="key2",worker="new")
        c.dispatch(new)
        try: c.dispatch(old); raise AssertionError("stale fence accepted")
        except Reject as e: assert "fencing" in str(e)

    def exact_same_request_replay_returns_prior_receipt():
        p=Provider(); c=Controller(p); r=mk(c)
        first=c.dispatch(r); second=p.commit(r)
        assert first == second
        assert len(p.effects[("scope1","r1")]) == 1

    def same_key_different_payload_rejected():
        p=Provider(); c=Controller(p); r=mk(c); c.dispatch(r)
        changed=Request(**{**r.__dict__,"payload_hash":"changed"})
        try: p.commit(changed); raise AssertionError("payload drift accepted")
        except Reject: pass

    def same_key_different_operation_rejected():
        p=Provider(); c=Controller(p); r=mk(c); c.dispatch(r)
        changed=Request(**{**r.__dict__,"op_id":"op2"})
        try: p.commit(changed); raise AssertionError("operation rebound")
        except Reject: pass

    def same_operation_different_payload_rejected_after_cache_expiry():
        p=Provider(); c=Controller(p); r=mk(c); c.dispatch(r)
        p.expire_idempotency_cache(r.scope,r.principal,r.idem_key)
        changed=Request(**{**r.__dict__,"payload_hash":"changed"})
        try: p.commit(changed); raise AssertionError("op payload rebound")
        except Reject: pass

    def expired_response_cache_does_not_duplicate_effect():
        p=Provider(); c=Controller(p); r=mk(c); first=c.dispatch(r)
        key_id=(r.scope,r.principal,r.idem_key)
        assert key_id in p.response_cache
        p.expire_idempotency_cache(r.scope,r.principal,r.idem_key)
        assert key_id not in p.response_cache
        assert (r.scope,r.op_id) in p.operation_ledger
        assert key_id in p.key_index
        assert p.commit(r) == first
        assert key_id in p.response_cache
        assert len(p.effects[("scope1","r1")]) == 1

    def lost_response_reconciles_without_repeating_effect():
        p=Provider(); c=Controller(p); r=mk(c)
        assert c.dispatch(r,lose_response=True) == "UNKNOWN_EFFECT"
        assert c.reconcile("scope1","op1") == "COMMITTED_UNVERIFIED"
        assert len(p.effects[("scope1","r1")]) == 1

    def independent_witness_verifies_receipt():
        p=Provider(); c=Controller(p); r=mk(c); receipt=c.dispatch(r)
        provider=FailureDomainIdentity("provider-infra","provider-admin","provider-store","provider-sign")
        witness=FailureDomainIdentity("witness-infra","witness-admin","witness-store","witness-sign")
        w=IndependentWitness(witness,provider)
        w.observe(receipt)
        assert w.verify(receipt) == "VERIFIED_SUCCESS"

    def correlated_witness_rejected():
        p=Provider(); c=Controller(p); r=mk(c); receipt=c.dispatch(r)
        provider=FailureDomainIdentity("provider-infra","provider-admin","provider-store","provider-sign")
        witness=FailureDomainIdentity("separate-infra","provider-admin","separate-store","separate-sign")
        w=IndependentWitness(witness,provider); w.observe(receipt)
        try: w.verify(receipt); raise AssertionError("correlated administrative domain")
        except Reject: pass

    def scope_epoch_isolated():
        p=Provider(); c=Controller(p)
        a=mk(c,scope="A",resource="rA",op="a")
        b=mk(c,scope="B",resource="rB",op="b")
        c.revoke("A"); c.propagate_revoke("A")
        try: c.dispatch(a); raise AssertionError("A stale request accepted")
        except Reject: pass
        c.dispatch(b)
        assert len(p.effects[("B","rB")]) == 1

    def future_epoch_rejected_until_sink_catches_up():
        p=Provider(); c=Controller(p); r=mk(c)
        future=Request(**{**r.__dict__,"approved_epoch":1})
        try: p.commit(future); raise AssertionError("future epoch accepted")
        except Reject: pass

    def actor_scope_substitution_rejected():
        p=Provider(); c=Controller(p); r=mk(c); c.dispatch(r)
        changed=Request(**{**r.__dict__,"actor":"other-agent"})
        try: p.commit(changed); raise AssertionError("actor substitution")
        except Reject: pass

    def counterexample_tombstone_gc_after_cache_expiry_allows_late_duplicate():
        p=Provider(); c=Controller(p); r=mk(c); c.dispatch(r)
        p.expire_idempotency_cache(r.scope,r.principal,r.idem_key)
        del p.operation_ledger[(r.scope,r.op_id)]
        del p.key_index[(r.scope,r.principal,r.idem_key)]
        c.claim_worker(r.scope,r.resource,"replacement-worker")
        new_fence=c.worker_fences[(r.scope,r.resource,"replacement-worker")]
        late=Request(**{**r.__dict__,"worker_id":"replacement-worker",
                        "worker_fence":new_fence})
        p.commit(late)
        assert len(p.effects[(r.scope,r.resource)]) == 2

    cases=[stale_epoch_rejected_after_propagation,pre_propagation_window_is_explicit,
           provider_without_epoch_support_cannot_enforce_remote_revoke,
           stale_worker_fence_rejected,exact_same_request_replay_returns_prior_receipt,
           same_key_different_payload_rejected,same_key_different_operation_rejected,
           same_operation_different_payload_rejected_after_cache_expiry,
           expired_response_cache_does_not_duplicate_effect,
           lost_response_reconciles_without_repeating_effect,
           independent_witness_verifies_receipt,correlated_witness_rejected,
           scope_epoch_isolated,future_epoch_rejected_until_sink_catches_up,
           actor_scope_substitution_rejected]
    for case in cases: check(case.__name__,case)
    counterexample_tombstone_gc_after_cache_expiry_allows_late_duplicate()
    print(
        f"checks={len(tests)}/{len(cases)} PASS; "
        "expected_counterexamples=1 reproduced; total_scenarios=16"
    )
    for name in tests:
        print("PASS",name)
    print("EXPECTED_COUNTEREXAMPLE counterexample_tombstone_gc_after_cache_expiry_allows_late_duplicate")
    print("ASSUMPTIONS: atomic sink transaction; durable op tombstones/key binding;")
    print("             authentic epoch propagation; witness independence is external.")
    print("LIMIT: synthetic reference model; no real provider or production proof.")

if __name__ == "__main__":
    run_tests()
