""""AUREN v0.3 sink-bound authorization model (research-only synthetic model).
No network, credentials, database, or provider access.
"""
from dataclasses import dataclass
from typing import Dict, Tuple

@dataclass(frozen=True)
class Request:
    op_id: str
    idem_key: str
    payload_hash: str
    approved_epoch: int
    worker_id: str
    worker_fence: int

@dataclass(frozen=True)
class Receipt:
    op_id: str
    idem_key: str
    payload_hash: str
    effect_seq: int
    accepted_epoch: int
    accepted_fence: int

class Reject(Exception):
    pass

class Provider:
    """Atomic protected sink: epoch/fence/idempotency check + effect commit."""
    def __init__(self, supports_epoch: bool = True):
        self.supports_epoch = supports_epoch
        self.min_epoch = 0
        self.fence = 0
        self.dedupe: Dict[str, Tuple[str, Receipt]] = {}
        self.effects: Dict[str, list] = {}
        self.receipts: Dict[str, Receipt] = {}

    def propagate_epoch(self, epoch: int):
        if epoch < self.min_epoch:
            raise Reject("epoch rollback")
        self.min_epoch = epoch

    def expire_key(self, key: str):
        self.dedupe.pop(key, None)

    def commit(self, req: Request) -> Receipt:
        # This method is the model's single linearization point.
        if self.supports_epoch and req.approved_epoch < self.min_epoch:
            raise Reject("stale authorization epoch")
        if req.worker_fence <= self.fence:
            raise Reject("stale worker fencing token")
        prior = self.dedupe.get(req.idem_key)
        if prior is not None:
            prior_hash, prior_receipt = prior
            if prior_hash != req.payload_hash:
                raise Reject("idempotency key reused with different payload")
            self.fence = req.worker_fence
            return prior_receipt
        seq = len(self.effects.get(req.op_id, [])) + 1
        receipt = Receipt(req.op_id, req.idem_key, req.payload_hash, seq,
                          self.min_epoch, req.worker_fence)
        self.effects.setdefault(req.op_id, []).append(req.payload_hash)
        self.receipts[req.op_id] = receipt
        self.dedupe[req.idem_key] = (req.payload_hash, receipt)
        self.fence = req.worker_fence
        return receipt

    def independent_readback(self, op_id: str, witness_domain: str):
        if witness_domain == "provider-write-domain":
            raise Reject("read-back witness shares write failure domain")
        return tuple(self.effects.get(op_id, []))

class Controller:
    def __init__(self, provider: Provider):
        self.provider = provider
        self.epoch = 0
        self.revoked = False
        self.next_fence = 0
        self.worker_fences: Dict[str, int] = {}
        self.unknown: Dict[str, Request] = {}
        self.receipts: Dict[str, Receipt] = {}

    def approve(self, op_id: str, key: str, payload_hash: str):
        if self.revoked:
            raise Reject("local authority revoked")
        return (op_id, key, payload_hash, self.epoch)

    def claim_worker(self, worker_id: str):
        self.next_fence += 1
        self.worker_fences[worker_id] = self.next_fence
        return self.next_fence

    def make_request(self, approval, worker_id: str):
        op_id, key, payload_hash, epoch = approval
        if worker_id not in self.worker_fences:
            raise Reject("worker has no fence")
        return Request(op_id, key, payload_hash, epoch, worker_id,
                       self.worker_fences[worker_id])

    def revoke(self):
        self.revoked = True
        self.epoch += 1

    def propagate_revoke(self):
        self.provider.propagate_epoch(self.epoch)

    def dispatch(self, req: Request, lose_response: bool = False):
        receipt = self.provider.commit(req)
        if lose_response:
            self.unknown[req.op_id] = req
            return "UNKNOWN_EFFECT"
        self.receipts[req.op_id] = receipt
        self.unknown.pop(req.op_id, None)
        return receipt

    def retry(self, req: Request, key_retained: bool,
              independent_noncommit_proof: bool = False):
        if not key_retained and not independent_noncommit_proof:
            raise Reject("retry blocked: expired key and no independent non-commit proof")
        return self.dispatch(req)

    def verify(self, op_id: str, expected_hash: str,
               witness_domain: str = "independent-witness"):
        if op_id in self.unknown:
            raise Reject("outcome remains UNKNOWN_EFFECT")
        if op_id not in self.receipts:
            raise Reject("no durable receipt")
        receipt = self.receipts[op_id]
        if receipt.payload_hash != expected_hash:
            raise Reject("receipt payload mismatch")
        observed = self.provider.independent_readback(op_id, witness_domain)
        if observed != (expected_hash,):
            raise Reject("read-back mismatch or duplicate effect")
        return "VERIFIED_SUCCESS"

def run_tests():
    passed=[]
    def ok(name, fn):
        fn(); passed.append(name)
    def stale_epoch_rejected_after_propagation():
        p=Provider(); c=Controller(p); a=c.approve("op1","k1","h1")
        c.claim_worker("w1"); r=c.make_request(a,"w1")
        c.revoke(); c.propagate_revoke()
        try: c.dispatch(r); raise AssertionError("stale request accepted")
        except Reject as e: assert "epoch" in str(e)
    def request_before_propagation_can_still_commit():
        p=Provider(); c=Controller(p); a=c.approve("op1","k1","h1")
        c.claim_worker("w1"); r=c.make_request(a,"w1"); c.revoke()
        c.dispatch(r)
        assert len(p.effects["op1"]) == 1
    def noncooperating_provider_has_no_remote_revoke_guarantee():
        p=Provider(supports_epoch=False); c=Controller(p); a=c.approve("op1","k1","h1")
        c.claim_worker("w1"); r=c.make_request(a,"w1"); c.revoke(); c.propagate_revoke()
        c.dispatch(r); assert len(p.effects["op1"]) == 1
    def stale_worker_rejected_after_newer_worker_commits():
        p=Provider(); c=Controller(p); a=c.approve("op1","k1","h1")
        c.claim_worker("old"); old=c.make_request(a,"old")
        c.claim_worker("new"); new=c.make_request(a,"new")
        c.dispatch(new)
        try: c.dispatch(old); raise AssertionError("stale worker accepted")
        except Reject as e: assert "fencing" in str(e)
    def same_key_same_payload_dedupes():
        p=Provider(); c=Controller(p); a=c.approve("op1","k1","h1")
        c.claim_worker("w1"); r=c.make_request(a,"w1"); c.dispatch(r)
        c.claim_worker("w2"); retry=c.make_request(a,"w2"); c.dispatch(retry)
        assert len(p.effects["op1"]) == 1
    def same_key_different_payload_rejected():
        p=Provider(); c=Controller(p); a=c.approve("op1","k1","h1")
        c.claim_worker("w1"); c.dispatch(c.make_request(a,"w1"))
        c.claim_worker("w2"); changed=c.make_request(("op2","k1","h2",0),"w2")
        try: c.dispatch(changed); raise AssertionError("payload drift accepted")
        except Reject as e: assert "different payload" in str(e)
    def timeout_is_unknown_not_failure():
        p=Provider(); c=Controller(p); a=c.approve("op1","k1","h1")
        c.claim_worker("w1"); r=c.make_request(a,"w1")
        assert c.dispatch(r,lose_response=True)=="UNKNOWN_EFFECT"
        try: c.verify("op1","h1"); raise AssertionError("unknown verified")
        except Reject as e: assert "UNKNOWN" in str(e)
    def expired_key_retry_blocked_without_noncommit_proof():
        p=Provider(); c=Controller(p); a=c.approve("op1","k1","h1")
        c.claim_worker("w1"); r=c.make_request(a,"w1"); c.dispatch(r,lose_response=True)
        p.expire_key("k1")
        try: c.retry(r,key_retained=False); raise AssertionError("unsafe retry allowed")
        except Reject as e: assert "retry blocked" in str(e)
    def independent_readback_verifies_exactly_one_effect():
        p=Provider(); c=Controller(p); a=c.approve("op1","k1","h1")
        c.claim_worker("w1"); c.dispatch(c.make_request(a,"w1"))
        assert c.verify("op1","h1")=="VERIFIED_SUCCESS"
    def correlated_readback_rejected():
        p=Provider(); c=Controller(p); a=c.approve("op1","k1","h1")
        c.claim_worker("w1"); c.dispatch(c.make_request(a,"w1"))
        try: c.verify("op1","h1","provider-write-domain"); raise AssertionError("correlated witness accepted")
        except Reject as e: assert "failure domain" in str(e)
    tests=[stale_epoch_rejected_after_propagation,request_before_propagation_can_still_commit,
           noncooperating_provider_has_no_remote_revoke_guarantee,
           stale_worker_rejected_after_newer_worker_commits,same_key_same_payload_dedupes,
           same_key_different_payload_rejected,timeout_is_unknown_not_failure,
           expired_key_retry_blocked_without_noncommit_proof,
           independent_readback_verifies_exactly_one_effect,correlated_readback_rejected]
    for t in tests: ok(t.__name__,t)
    print(f"tests={len(passed)}/{len(tests)} PASS")
    for x in passed: print("PASS",x)
    print("scope=synthetic executable reference model; no production/provider proof")

if __name__=="__main__": run_tests()
