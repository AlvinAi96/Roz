import importlib.util
import tempfile
import unittest
from pathlib import Path

from roz.envs.tabletop import Tabletop
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime

NUMERIC = all(importlib.util.find_spec(x) is not None for x in ("numpy", "PIL"))


@unittest.skipUnless(NUMERIC, "requires NumPy/Pillow sensor environment")
class SensorBoundaryTests(unittest.TestCase):
    def fixture(self, root, sensors="rgbd"):
        import numpy as np

        class Camera(Tabletop):
            def capture_rgbd(self, camera):
                rgb = np.zeros((32, 32, 3), dtype=np.uint8)
                rgb[10:22, 10:22] = [100, 140, 80]
                depth = np.ones((32, 32)) * 0.5
                calibration = {
                    "width": 32,
                    "height": 32,
                    "intrinsics": [[20, 0, 16], [0, 20, 16], [0, 0, 1]],
                    "world_rotation": np.eye(3).tolist(),
                    "world_position": [0, 0, 1],
                    "camera_convention": "mujoco_opengl",
                    "image_origin": "top_left",
                }
                return rgb, depth, calibration, 0.0

        return Runtime(root, Camera(1, 30), access=AccessPolicy(sensors=sensors))

    def test_image_selected_surface_then_motion_invalidates(self):
        import numpy as np

        with tempfile.TemporaryDirectory() as tmp:
            r = self.fixture(Path(tmp) / "run")
            c = r.tool("capture", {})
            m = r.tool(
                "measure_region",
                {"capture_id": c["capture_id"], "bbox_xyxy": [8, 8, 24, 24], "seed_xy": [16, 16]},
            )
            self.assertEqual(m["status"], "PASS")
            self.assertEqual(m["quality"]["valid_depth_points"], 144)
            np.testing.assert_allclose(m["surface"]["median_world"], [0, 0, 0.5], atol=1e-10)
            self.assertTrue((r.records.root / m["artifacts"]["points_world"]).is_file())
            r.step([0, 0, 0, -1])
            self.assertEqual(
                r.tool(
                    "measure_region", {"capture_id": c["capture_id"], "bbox_xyxy": [8, 8, 24, 24]}
                )["status"],
                "UNKNOWN",
            )

    def test_rgb_mode_stores_no_downloadable_depth(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.fixture(Path(tmp) / "run", "rgb")
            c = r.tool("capture", {})
            self.assertEqual(set(c["artifacts"]), {"rgb", "calibration"})
            import json

            calibration = json.loads((r.records.root / c["artifacts"]["calibration"]).read_text())
            self.assertEqual(calibration, c["calibration"])
            self.assertFalse(any("depth" in key for key in calibration))
            self.assertIsNone(r.sensing.captures[c["obs_id"]]["depth"])
            self.assertFalse(list((r.records.root / "artifacts/sensing").rglob("*.npy")))
            self.assertEqual(
                r.tool("measure_color", {"capture_id": c["capture_id"]})["status"], "UNKNOWN"
            )
            self.assertEqual(
                r.tool(
                    "measure_region", {"capture_id": c["capture_id"], "bbox_xyxy": [8, 8, 24, 24]}
                )["status"],
                "UNKNOWN",
            )

    def test_depth_quality_and_bad_roi_cannot_silently_pass(self):
        import numpy as np

        from roz.tools.perception.common.perception import measure_region

        with tempfile.TemporaryDirectory() as tmp:
            r = self.fixture(Path(tmp) / "run")
            rgb, depth, k, _ = r.backend.capture_rgbd("agentview")
            depth[:] = np.nan
            result, _, _ = measure_region(rgb, depth, k, [8, 8, 24, 24])
            self.assertEqual(result["status"], "UNKNOWN")
            for box in [[-1, 0, 10, 10], [8, 8, 33, 30], [8, 8, 8, 24], [True, 0, 10, 10]]:
                with self.assertRaises(ValueError):
                    measure_region(rgb, depth, k, box)


if __name__ == "__main__":
    unittest.main()
