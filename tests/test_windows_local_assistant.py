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
            mod.dispatch_tool("get_image_ai_inventory", {"root":"C:\\"})

if __name__ == "__main__":
    unittest.main()
