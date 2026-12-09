import os
import unittest
from unittest.mock import patch

from tools import auren_identity, auren_kb


class LocalPrincipalTests(unittest.TestCase):
    def test_posix_principal_uses_process_uid_and_gid(self):
        if os.name != "posix" or not hasattr(os, "geteuid"):
            self.skipTest("POSIX UID/GID identity")
        self.assertEqual(
            auren_identity.local_principal_id(),
            f"posix:euid:{os.geteuid()}:egid:{os.getegid()}",
        )

    def test_kb_write_guard_passes_os_principal_not_fixed_label(self):
        import sqlite3
        conn = sqlite3.connect(":memory:")
        seen = {}
        def capture(connection, **kwargs):
            seen.update(kwargs)
            return "ALLOW"
        try:
            with patch.object(auren_kb, "local_principal_id", return_value="test:principal"):
                with patch.object(auren_kb, "authorize_action", side_effect=capture):
                    auren_kb.authorize_kb_write(
                        conn, "kb.claim.write", "test-db", {"text": "claim"}
                    )
            self.assertEqual(seen["actor_id"], "test:principal")
            self.assertNotEqual(seen["actor_id"], "local-cli")
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
