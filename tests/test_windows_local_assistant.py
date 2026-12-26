import importlib.util
import pathlib
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools" / "windows" / "auren_local_assistant.py"
spec = importlib.util.spec_from_file_location("auren_local_assistant", SOURCE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class LocalAssistantTests(unittest.TestCase):
    def test_root_launcher_passes_explicit_script_argument(self):
        launcher = (ROOT / "START_AUREN_PC_ASSISTANT.cmd").read_text(encoding="utf-8")
        self.assertIn("AUREN_SCRIPT=%~dp0tools\\windows\\auren_local_assistant.py", launcher)
        self.assertIn('if not exist "%AUREN_SCRIPT%"', launcher)
        self.assertIn('"%AUREN_PY%" -u "%AUREN_SCRIPT%"', launcher)

    def test_nested_launcher_passes_explicit_script_argument(self):
        launcher = (ROOT / "tools" / "windows" / "START_AUREN_ASSISTANT.cmd").read_text(encoding="utf-8")
        self.assertIn("AUREN_SCRIPT=%~dp0auren_local_assistant.py", launcher)
        self.assertIn('if not exist "%AUREN_SCRIPT%"', launcher)
        self.assertIn('"%AUREN_PY%" -u "%AUREN_SCRIPT%"', launcher)

    def test_origin_allows_same_loopback_origin(self):
        self.assertTrue(mod.origin_allowed("http://127.0.0.1:8765", "127.0.0.1:8765"))
        self.assertTrue(mod.origin_allowed("http://localhost:8765/", "localhost:8765"))

    def test_origin_rejects_cross_origin_and_malformed_values(self):
        self.assertFalse(mod.origin_allowed("http://evil.example:8765", "127.0.0.1:8765"))
        self.assertFalse(mod.origin_allowed("https://127.0.0.1:8765", "127.0.0.1:8765"))
        self.assertFalse(mod.origin_allowed("null", "127.0.0.1:8765"))
        self.assertTrue(mod.origin_allowed("http://127.0.0.1", "127.0.0.1:8765"))
        self.assertFalse(mod.origin_allowed(None, "127.0.0.1:8765"))
        self.assertFalse(mod.origin_allowed(None, "evil.example:8765"))
        self.assertFalse(mod.origin_allowed("http://127.0.0.1:8766", "127.0.0.1:8765"))
        self.assertFalse(mod.origin_allowed("http://127.0.0.1:80", "127.0.0.1:8765"))
        self.assertFalse(mod.origin_allowed("http://localhost", "127.0.0.1:8765"))
        self.assertFalse(mod.origin_allowed("http://127.0.0.1:8765.evil.example", "127.0.0.1:8765"))

    def test_inventory_does_not_override_execution_policy(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertNotIn('"Bypass"', source)
        self.assertNotIn('"-ExecutionPolicy"', source)
    def test_only_allowlisted_tools(self):
        self.assertEqual(mod.dispatch_tool("get_pc_status", {} )["mode"], "READ_ONLY")
        with self.assertRaises(ValueError):
            mod.dispatch_tool("run_powershell", {"command":"whoami"})

    def test_tool_arguments_rejected(self):
        with self.assertRaises(ValueError):
            mod.dispatch_tool("get_pc_status", {"path":"C:\\\\"})

    def test_unknown_tool_rejected(self):
        with self.assertRaises(ValueError):
            mod.dispatch_tool("delete_file", {})

    def test_pc_status_has_no_personal_hostname(self):
        result=mod.get_pc_status()
        self.assertEqual(result["computer_name"], "비공개")
        self.assertIn("home_drive", result)

    def test_image_ai_inventory_is_allowlisted(self):
        expected = {"status":"MOCKED_READ_ONLY"}
        with mock.patch.object(mod, "get_image_ai_inventory", return_value=expected):
            self.assertEqual(mod.dispatch_tool("get_image_ai_inventory", {}), expected)

    def test_image_ai_inventory_rejects_arguments(self):
        with self.assertRaises(ValueError):
            mod.dispatch_tool("get_image_ai_inventory", {"root":"C:\\\\"})

    def test_forge_neo_installation_and_model_ref_are_discovered(self):
        script = (ROOT / "tools" / "windows" / "auren_readonly_inventory.ps1").read_text(encoding="utf-8")
        self.assertIn(r"C:\sd-webui-forge-neo", script)
        self.assertIn("--model-ref", script)
        self.assertIn("modelRefDirectories", script)
        self.assertIn("Read, never execute, webui-user.bat", script)

    def test_inventory_script_uses_metadata_only_python_probe(self):
        script = (ROOT / "tools" / "windows" / "auren_readonly_inventory.ps1").read_text(encoding="utf-8")
        self.assertIn('cudaRuntimeProbe = "NOT_RUN_READ_ONLY"', script)
        self.assertNotIn("Start-Job", script)
        self.assertNotIn("& $exe", script)

    def test_inventory_stdout_mode_precedes_desktop_file_write(self):
        script = (ROOT / "tools" / "windows" / "auren_readonly_inventory.ps1").read_text(encoding="utf-8")
        self.assertLess(script.index("if ($JsonToStdout)"), script.index("[System.IO.File]::WriteAllText"))

class LocalAssistantHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import threading
        cls.original_port = mod.PORT
        cls.server = mod.ThreadingHTTPServer((mod.HOST, 0), mod.Handler)
        mod.PORT = cls.server.server_port
        mod.Handler.token = "unit-test-token"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        mod.PORT = cls.original_port
        mod.Handler.token = ""

    def post(self, origin_marker, include_token=True, content_type="application/json"):
        import http.client
        import json
        headers = {"Content-Type": content_type}
        if include_token:
            headers["Authorization"] = "Bearer unit-test-token"
        if origin_marker is not False:
            headers["Origin"] = origin_marker
        conn = http.client.HTTPConnection(mod.HOST, mod.PORT, timeout=3)
        try:
            with mock.patch.object(mod, "chat", return_value={"reply": "ok", "tools_used": []}):
                body = json.dumps({"messages": [{"role": "user", "content": "test"}]})
                conn.request("POST", "/api/chat", body=body, headers=headers)
                response = conn.getresponse()
                payload = json.loads(response.read().decode("utf-8"))
                return response.status, payload
        finally:
            conn.close()

    def test_http_same_origin_and_portless_loopback_origin_with_token(self):
        status, payload = self.post("http://%s:%s" % (mod.HOST, mod.PORT))
        self.assertEqual(status, 200)
        self.assertEqual(payload["reply"], "ok")
        status, payload = self.post("http://%s" % mod.HOST)
        self.assertEqual(status, 200)
        self.assertEqual(payload["reply"], "ok")

    def test_http_missing_origin_is_rejected(self):
        status, payload = self.post(False)
        self.assertEqual(status, 403)
        self.assertEqual(payload["error"], "origin rejected")

    def test_http_portless_origin_still_requires_token(self):
        status, payload = self.post("http://%s" % mod.HOST, include_token=False)
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"], "unauthorized")

    def test_http_simple_content_type_is_rejected(self):
        status, payload = self.post("http://%s:%s" % (mod.HOST, mod.PORT), content_type="text/plain")
        self.assertEqual(status, 415)
        self.assertEqual(payload["error"], "application/json required")

    def test_http_cross_origin_is_rejected_with_diagnostics(self):
        status, payload = self.post("http://attacker.invalid")
        self.assertEqual(status, 403)
        self.assertEqual(payload["error"], "origin rejected")
        self.assertEqual(payload["received_origin"], "http://attacker.invalid")
        self.assertEqual(payload["received_host"], "%s:%s" % (mod.HOST, mod.PORT))

if __name__ == "__main__":
    unittest.main()
