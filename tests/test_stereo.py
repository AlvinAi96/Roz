import importlib.util
import tempfile
import unittest
from pathlib import Path

from roz.envs.tabletop import Tabletop
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime


@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy extra required")
class StereoTests(unittest.TestCase):
    def calibration(self, position):
        import numpy as np

        return {
            "width": 256,
            "height": 256,
            "intrinsics": [[200, 0, 128], [0, 200, 128], [0, 0, 1]],
            "world_position": position,
            "world_rotation": np.eye(3).tolist(),
            "camera_convention": "mujoco_opengl",
            "image_origin": "top_left",
        }

    def test_known_rgb_correspondence_triangulates_without_any_depth_input(self):
        import numpy as np

        from roz.functions.geometry.stereo import triangulate

        # Point [0,0,0], cameras at +/-.2 along X and Z=1.
        a, b = self.calibration([-0.2, 0, 1]), self.calibration([0.2, 0, 1])
        result = triangulate(a, [167.5, 127.5], b, [87.5, 127.5])
        self.assertEqual(result["status"], "PASS", result)
        np.testing.assert_allclose(result["point_world"], [0, 0, 0], atol=1e-10)
        self.assertEqual(triangulate(a, [167.5, 127.5], a, [167.5, 127.5])["status"], "UNKNOWN")
        self.assertEqual(triangulate(a, [167.5, 80.5], b, [87.5, 180.5])["status"], "UNKNOWN")
        with self.assertRaises(ValueError):
            triangulate(a, [-1, 0], b, [1, 1])

    def test_rgb_host_stereo_uses_only_capture_calibration_and_expires_after_motion(self):
        import numpy as np

        with tempfile.TemporaryDirectory() as tmp:
            r = Runtime(Path(tmp) / "run", Tabletop(1, 100), access=AccessPolicy(sensors="rgb"))
            # No depth key exists at all. Any accidental depth lookup is fatal.
            for name, position in (("a", [-0.2, 0, 1]), ("b", [0.2, 0, 1])):
                r.sensing.captures[name] = {
                    "metadata": {
                        "capture_id": name,
                        "scene_revision": 0,
                        "branch": "main",
                        "calibration": self.calibration(position),
                        "proprioception": {"eef": [0, 0, 0.3]},
                    }
                }
                (r.records.root / "artifacts/sensing" / name).mkdir(parents=True)
            args = {
                "capture_id_a": "a",
                "pixel_xy_a": [167.5, 127.5],
                "capture_id_b": "b",
                "pixel_xy_b": [87.5, 127.5],
            }
            result = r.tool("triangulate", args)
            self.assertEqual(result["status"], "PASS")
            self.assertEqual(
                r.check({"kind": "stereo_valid", "measurement_event": result["evidence_event"]})[
                    "status"
                ],
                "PASS",
            )
            r.step([0, 0, 0, -1])
            self.assertEqual(r.tool("triangulate", args)["status"], "UNKNOWN")
