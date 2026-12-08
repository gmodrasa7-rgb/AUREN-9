import sqlite3, unittest
from tools.auren_authorization import init_authorization_schema, issue_approval, authorize_action, execute_authorized_action

class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        init_authorization_schema(self.db)
        self.approval=dict(approved_by="human-1",actor_id="agent-1",action="repo.merge",
          resource="gmodrasa7-rgb/AUREN-9#66",parameters={"head":"abc","method":"squash"},
          issued_at="2026-12-08T12:00:00Z",expires_at="2026-12-08T12:05:00Z")
    def tearDown(self): self.db.close()
    def token(self): return issue_approval(self.db,**self.approval)
    def test_non_privileged_allowlisted_action_needs_no_approval(self):
        self.assertEqual(authorize_action(self.db,actor_id="agent-1",action="research.read",resource="repo",parameters={},now="2026-12-08T12:01:00Z"),"ALLOW")
    def test_unknown_action_fails_closed(self):
        with self.assertRaisesRegex(PermissionError,"allowlist"):
            authorize_action(self.db,actor_id="agent-1",action="shell.root",resource="host",parameters={},now="2026-12-08T12:01:00Z")
    def test_privileged_action_requires_approval(self):
        with self.assertRaisesRegex(PermissionError,"explicit approval"):
            authorize_action(self.db,actor_id="agent-1",action="repo.merge",resource="repo#66",parameters={},now="2026-12-08T12:01:00Z")
    def test_exact_bound_approval_consumes_once(self):
        token=self.token()
        args=dict(actor_id="agent-1",action="repo.merge",resource="gmodrasa7-rgb/AUREN-9#66",parameters={"head":"abc","method":"squash"},now="2026-12-08T12:01:00Z",approval_token=token)
        self.assertEqual(authorize_action(self.db,**args),"ALLOW")
        with self.assertRaisesRegex(PermissionError,"consumed"): authorize_action(self.db,**args)
    def test_actor_action_resource_and_parameters_are_bound(self):
        token=self.token()
        cases=[
          dict(actor_id="other",action="repo.merge",resource="gmodrasa7-rgb/AUREN-9#66",parameters={"head":"abc","method":"squash"}),
          dict(actor_id="agent-1",action="db.migrate",resource="gmodrasa7-rgb/AUREN-9#66",parameters={"head":"abc","method":"squash"}),
          dict(actor_id="agent-1",action="repo.merge",resource="other#66",parameters={"head":"abc","method":"squash"}),
          dict(actor_id="agent-1",action="repo.merge",resource="gmodrasa7-rgb/AUREN-9#66",parameters={"head":"changed","method":"squash"})]
        for case in cases:
          with self.assertRaisesRegex(PermissionError,"scope does not match"):
            authorize_action(self.db,now="2026-12-08T12:01:00Z",approval_token=token,**case)

    def test_future_dated_approval_is_not_valid_before_issued_at(self):
        self.approval["issued_at"]="2026-12-08T12:02:00Z"
        self.approval["expires_at"]="2026-12-08T12:07:00Z"
        token=self.token()
        with self.assertRaisesRegex(PermissionError,"not yet valid"):
          authorize_action(self.db,actor_id="agent-1",action="repo.merge",
            resource="gmodrasa7-rgb/AUREN-9#66",
            parameters={"head":"abc","method":"squash"},
            now="2026-12-08T12:01:00Z",approval_token=token)

    def test_expired_approval_is_rejected(self):
        token=self.token()
        with self.assertRaisesRegex(PermissionError,"expired"):
          authorize_action(self.db,actor_id="agent-1",action="repo.merge",resource="gmodrasa7-rgb/AUREN-9#66",parameters={"head":"abc","method":"squash"},now="2026-12-08T12:06:00Z",approval_token=token)
    def test_audit_is_append_only(self):
        self.token()
        with self.assertRaises(sqlite3.IntegrityError): self.db.execute("DELETE FROM auren_approval_audit")
    def test_route_independent_guard_rejects_replay(self):
        token=self.token()
        args=dict(actor_id="agent-1",action="repo.merge",resource="gmodrasa7-rgb/AUREN-9#66",parameters={"head":"abc","method":"squash"},now="2026-12-08T12:01:00Z",approval_token=token)
        self.assertEqual(authorize_action(self.db,**args),"ALLOW")
        for _route in ("CLI","API","WORKER","MCP"):
          with self.assertRaisesRegex(PermissionError,"consumed"): authorize_action(self.db,**args)


    def test_local_effect_and_approval_consumption_commit_atomically(self):
        token=self.token()
        self.db.execute("CREATE TABLE local_effects(value TEXT)")
        result=execute_authorized_action(self.db,actor_id="agent-1",action="repo.merge",
          resource="gmodrasa7-rgb/AUREN-9#66",
          parameters={"head":"abc","method":"squash"},now="2026-12-08T12:01:00Z",
          approval_token=token,
          effect=lambda conn: conn.execute("INSERT INTO local_effects VALUES('applied')").rowcount)
        self.assertEqual(result,1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM local_effects").fetchone()[0],1)
        self.assertEqual(self.db.execute("SELECT status FROM auren_action_approvals").fetchone()[0],"CONSUMED")

    def test_local_effect_failure_rolls_back_approval_consumption(self):
        token=self.token()
        self.db.execute("CREATE TABLE local_effects(value TEXT)")
        def fail(conn):
            conn.execute("INSERT INTO local_effects VALUES('partial')")
            raise RuntimeError("effect failed")
        with self.assertRaisesRegex(RuntimeError,"effect failed"):
            execute_authorized_action(self.db,actor_id="agent-1",action="repo.merge",
              resource="gmodrasa7-rgb/AUREN-9#66",
              parameters={"head":"abc","method":"squash"},now="2026-12-08T12:01:00Z",
              approval_token=token,effect=fail)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM local_effects").fetchone()[0],0)
        self.assertEqual(self.db.execute("SELECT status FROM auren_action_approvals").fetchone()[0],"ACTIVE")

if __name__=="__main__": unittest.main()
