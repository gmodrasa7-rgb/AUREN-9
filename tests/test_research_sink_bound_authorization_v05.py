import contextlib
import importlib.util
import io
import sys
import unittest
from pathlib import Path


class SinkBoundAuthorizationModelV05Tests(unittest.TestCase):
    def test_committed_research_model_scenarios(self):
        model_path = (
            Path(__file__).resolve().parents[1]
            / "research"
            / "AUREN_SINK_BOUND_AUTHORIZATION_MODEL_v0.5.py"
        )
        spec = importlib.util.spec_from_file_location(
            "auren_sink_bound_authorization_model_v05", model_path
        )
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            module.run_tests()

        self.assertIn("checks=15/15 PASS; expected_counterexamples=1 reproduced; total_scenarios=16", output.getvalue())
        self.assertIn("EXPECTED_COUNTEREXAMPLE counterexample_tombstone_gc_after_cache_expiry_allows_late_duplicate", output.getvalue())


if __name__ == "__main__":
    unittest.main()
