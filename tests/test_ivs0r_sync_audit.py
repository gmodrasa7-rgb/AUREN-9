import unittest
from tools.ivs0r_sync_audit import audit_sync_database

class IVS0RSyncAuditSmokeTests(unittest.TestCase):
    def test_callable(self):
        self.assertTrue(callable(audit_sync_database))
