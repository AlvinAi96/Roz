"""Native module integration; these scripted fixtures are not policy scores."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(os.environ.get("ROZ_TEST_ROBOSUITE") == "1", "opt-in native visual estimates")
class NativeVisualFeedbackTests(unittest.TestCase):
    def test_sensor_grasp_empty_and_release_estimates_against_terminal_native_grasp(self):
        path = Path(__file__).resolve().parents[1] / "examples/sensor_state_probe.py"
        spec = importlib.util.spec_from_file_location("sensor_state_module_fixture", path)
        fixture = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixture)
        for held, release in ((False, False), (True, False), (True, True)):
            with self.subTest(held=held, release=release), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "run"
                result = fixture.run(root, held, drop=release)
                expected = "PASS" if held else "FAIL"
                self.assertEqual(result["estimate"]["status"], expected, result)
                self.assertEqual(
                    result["evaluator_only_native_grasp"]["status"],
                    "PASS" if held and not release else "FAIL",
                )
                if release:
                    self.assertEqual(result["drop_estimate"]["status"], "PASS", result)
                public = (root / "events.jsonl").read_text()
                self.assertNotIn("privileged simulator object state", public)
                self.assertNotIn('"objects":', public)
                self.assertTrue((root / "private/visual-module-validation.json").is_file())
                self.assertGreater(result["actions"], 0)
