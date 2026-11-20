import json
import tempfile
import unittest
from pathlib import Path

from tools.auren_execution_assurance import AssuranceStore


class AssuranceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "assurance.sqlite"
        self.store = AssuranceStore(self.db, b"k" * 32)
        self.args = {"recipient": "acct-001", "amount": 25}
        self.context = {"actor": "synthetic-user-1", "session": "s-1"}
        self.tool_def = {"name": "transfer_mock", "schema": {"recipient": "str", "amount": "int"}, "version": 1}
        self.store.register_evidence(fact_id="f-recipient", version_id="v1",
                                     origin="authenticated_user", value="acct-001")
        self.store.register_evidence(fact_id="f-amount", version_id="v1",
                                     origin="owner", value=25)

    def tearDown(self):
        self.tmp.cleanup()

    def prepare(self, logical="action-1", args=None, evidence=None, at=100):
        args = self.args if args is None else args
        evidence = {"recipient": "f-recipient", "amount": "f-amount"} if evidence is None else evidence
        return self.store.prepare(logical_id=logical, tool="transfer_mock", target="sandbox-ledger",
                                  arguments=args, context=self.context, tool_definition=self.tool_def,
                                  evidence_map=evidence, at=at)

    def authorize(self, logical="action-1", at=100, expires=200):
        return self.store.issue_capability(logical, context=self.context, tool_definition=self.tool_def,
                                           expires_at=expires, at=at)

    def claim(self, token, args=None, context=None, tool_def=None, tool="transfer_mock", target="sandbox-ledger", at=110):
        return self.store.dispatch_claim(token, context=self.context if context is None else context,
                                         tool_definition=self.tool_def if tool_def is None else tool_def,
                                         tool=tool, target=target, arguments=self.args if args is None else args, at=at)

    def test_valid_evidence_and_one_time_capability(self):
        self.prepare()
        token = self.authorize()
        result = self.claim(token)
        self.assertEqual(result["state"], "IN_FLIGHT")
        with self.assertRaises(PermissionError):
            self.claim(token)

    def test_missing_or_unsupported_argument_evidence_blocked(self):
        with self.assertRaises(PermissionError):
            self.prepare(evidence={"recipient": "f-recipient"})
        self.store.register_evidence(fact_id="f-system", version_id="v1", origin="system", value=25)
        with self.assertRaises(PermissionError):
            self.prepare(evidence={"recipient": "f-recipient", "amount": "f-system"})

    def test_value_mismatch_stale_superseded_and_conflict_blocked(self):
        with self.assertRaises(PermissionError):
            self.prepare(args={"recipient": "acct-evil", "amount": 25})
        self.store.register_evidence(fact_id="f-old", version_id="v1", origin="owner",
                                     value="acct-001", status="SUPERSEDED")
        with self.assertRaises(PermissionError):
            self.prepare(evidence={"recipient": "f-old", "amount": "f-amount"})
        self.store.register_evidence(fact_id="f-expired", version_id="v1", origin="owner",
                                     value="acct-001", valid_until=99)
        with self.assertRaises(PermissionError):
            self.prepare(evidence={"recipient": "f-expired", "amount": "f-amount"})

    def test_context_tool_target_or_argument_tampering_blocked(self):
        self.prepare()
        token = self.authorize()
        for kwargs in [
            {"context": {"actor": "other", "session": "s-1"}},
            {"tool_def": {"name": "transfer_mock", "version": 2}},
            {"tool": "delete_mock"},
            {"target": "other-ledger"},
            {"args": {"recipient": "acct-001", "amount": 26}},
        ]:
            self.prepare(logical="action-" + str(len(self.store.inspect("action-1")["events"])) + str(len(kwargs))) if False else None
            with self.subTest(kwargs=kwargs), self.assertRaises(PermissionError):
                self.claim(token, **kwargs)

    def test_expiry_and_token_tampering_blocked(self):
        self.prepare()
        token = self.authorize(at=100, expires=110)
        with self.assertRaises(PermissionError):
            self.claim(token, at=110)
        self.prepare(logical="action-2")
        token2 = self.authorize(logical="action-2")
        tampered = json.loads(token2)
        tampered["payload"]["target"] = "evil"
        with self.assertRaises(PermissionError):
            self.claim(json.dumps(tampered))

    def test_evidence_revoked_after_authorization_blocks_dispatch(self):
        self.prepare()
        token = self.authorize()
        with self.store._db() as con:
            con.execute("UPDATE evidence SET status='RETRACTED' WHERE fact_id='f-recipient'")
        with self.assertRaises(PermissionError):
            self.claim(token)

    def test_capability_database_binding_is_checked(self):
        self.prepare()
        token = self.authorize()
        with self.store._db() as con:
            con.execute("UPDATE permits SET permit_digest=?",
                        ("0" * 64,))
        with self.assertRaises(PermissionError):
            self.claim(token)

    def test_revocation_blocks_dispatch(self):
        self.prepare()
        token = self.authorize()
        self.store.revoke("action-1", at=105)
        with self.assertRaises(PermissionError):
            self.claim(token)

    def test_same_args_distinct_logical_actions_are_distinct(self):
        self.prepare("a")
        self.prepare("b")
        self.assertNotEqual(self.store.inspect("a")["logical_id"], self.store.inspect("b")["logical_id"])

    def test_unknown_never_blindly_reexecutes_and_reconciles(self):
        self.prepare()
        token = self.authorize()
        self.claim(token)
        self.store.record_outcome("action-1", outcome="UNKNOWN", at=111)
        with self.assertRaises(PermissionError):
            self.claim(token)
        self.assertEqual(self.store.reconcile("action-1", provider_state="NOT_VISIBLE",
                                              receipt_matches=False, at=120), "UNKNOWN")
        self.assertEqual(self.store.reconcile("action-1", provider_state="EFFECT_PRESENT",
                                              receipt_matches=True, at=130), "SUCCEEDED_VERIFIED")

    def test_reconcile_conflict_partial_and_no_effect(self):
        for logical, outcome, provider_state, expected in [
            ("partial", "PARTIAL_EFFECT", "PARTIAL", "PARTIAL_EFFECT"),
            ("conflict", "UNKNOWN", "CONFLICT", "CONFLICT"),
            ("no-effect", "UNKNOWN", "NO_EFFECT_CONFIRMED", "FAILED_NO_EFFECT"),
        ]:
            self.prepare(logical)
            token = self.authorize(logical)
            self.claim(token)
            self.store.record_outcome(logical, outcome=outcome)
            self.assertEqual(self.store.reconcile(logical, provider_state=provider_state,
                                                  receipt_matches=False), expected)

    def test_success_requires_matching_independent_receipt(self):
        self.prepare()
        token = self.authorize()
        self.claim(token)
        self.store.record_outcome("action-1", outcome="SUCCEEDED_UNVERIFIED", provider_receipt={"id": "r1"})
        self.assertEqual(self.store.reconcile("action-1", provider_state="EFFECT_PRESENT",
                                              receipt_matches=False), "CONFLICT")
    
    def test_durable_readback(self):
        self.prepare()
        self.authorize()
        reopened = AssuranceStore(self.db, b"k" * 32)
        self.assertEqual(reopened.inspect("action-1")["state"], "AUTHORIZED")
        self.assertEqual(len(reopened.inspect("action-1")["events"]), 2)

    def test_invalid_inputs_and_duplicate_logical_id(self):
        with self.assertRaises(ValueError):
            AssuranceStore(Path(self.tmp.name) / "bad.sqlite", b"short")
        self.prepare()
        with self.assertRaises(ValueError):
            self.prepare()

if __name__ == "__main__":
    unittest.main()
