import importlib.util
import tempfile
import unittest
from pathlib import Path

from roz.envs.tabletop import Tabletop
from roz.runtime.session import Runtime


@unittest.skipUnless(
    all(importlib.util.find_spec(x) for x in ("numpy", "PIL")), "camera extras required"
)
class CaptureResolutionTests(unittest.TestCase):
    def test_unsupported_resolution_is_not_silently_replaced_by_a_low_resolution_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Runtime(Path(tmp) / "run", Tabletop(1, 100))
            calls = []
            r.backend.capture_rgbd = lambda camera: calls.append(camera)
            result = r.tool("capture", {"resolution": 512})
            self.assertEqual(result["status"], "UNKNOWN")
            self.assertEqual(calls, [])
            self.assertEqual(r.actions, 0)
            for invalid in (True, 0, 1024, 256.0, "512"):
                with (
                    self.subTest(invalid=invalid),
                    self.assertRaisesRegex(RuntimeError, "ValueError"),
                ):
                    r.tool("capture", {"resolution": invalid})
            self.assertEqual(calls, [])
