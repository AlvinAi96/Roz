# Explicit legacy oracle regression; default boundary tests are in test_access.py.
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.envs.tabletop import Tabletop
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime

HAS_VISION = (
    importlib.util.find_spec("numpy") is not None and importlib.util.find_spec("PIL") is not None
)


@unittest.skipUnless(HAS_VISION, "requires optional perception dependencies")
class PerceptionTests(unittest.TestCase):
    def setUp(self):
        import numpy as np

        self.np = np
        self.calibration = {
            "width": 16,
            "height": 16,
            "intrinsics": [[16, 0, 8], [0, 16, 8], [0, 0, 1]],
            "world_rotation": np.eye(3).tolist(),
            "world_position": [1, 2, 3],
            "camera_convention": "mujoco_opengl",
            "image_origin": "top_left",
        }
        self.rgb = np.full((16, 16, 3), 128, dtype="uint8")
        self.rgb[4:10, 5:11] = [180, 20, 20]
        self.depth = np.ones((16, 16))

    def measure(self, **kwargs):
        from roz.tools.perception import measure_color

        return measure_color(self.rgb, self.depth, self.calibration, **kwargs)

    def test_world_projection_pixel_centers_and_camera_axes(self):
        from roz.tools.perception import unproject

        mask = self.np.zeros((16, 16), dtype=bool)
        mask[0, 0] = True
        points, pixels = unproject(self.depth, mask, self.calibration)
        self.np.testing.assert_allclose(points[0], [1 - 7.5 / 16, 2 + 7.5 / 16, 2])
        self.assertEqual(pixels.tolist(), [[0, 0]])
        # A 90 degree world rotation must rotate the ray, not the translation.
        self.calibration["world_rotation"] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
        rotated, _ = unproject(self.depth, mask, self.calibration)
        self.np.testing.assert_allclose(rotated[0], [1 - 7.5 / 16, 2 - 7.5 / 16, 2])

    def test_segmentation_and_visible_surface(self):
        result, mask, points = self.measure()
        self.assertEqual(result["status"], "PASS")
        self.assertEqual((int(mask.sum()), len(points)), (36, 36))
        self.assertEqual(result["quality"]["valid_depth_ratio"], 1)
        self.assertEqual(result["surface"]["dimensions_lower_bound"][2], 0)
        self.assertEqual(result["surface"]["median_world"][2], 2)

    def test_no_pixels_unknown_not_fail(self):
        self.rgb[:] = 128
        result, _, points = self.measure()
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertNotIn("surface", result)
        self.assertEqual(len(points), 0)

    def test_ambiguous_components_and_image_boundary(self):
        self.rgb[11:15, 5:11] = [180, 20, 20]
        result, _, _ = self.measure()
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertTrue(result["quality"]["ambiguous"])
        self.rgb[:] = 128
        self.rgb[:5, 4:10] = [180, 20, 20]
        result, _, _ = self.measure()
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertTrue(result["quality"]["touches_image_border"])

    def test_missing_invalid_depth_is_not_confident_measurement(self):
        self.depth[4:7, 5:11] = float("nan")
        result, _, points = self.measure()
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(len(points), 18)
        self.assertTrue(self.np.isfinite(points).all())
        self.depth[:] = 0
        result, _, _ = self.measure()
        self.assertEqual(result["quality"]["valid_depth_points"], 0)
        self.assertNotIn("surface", result)

    def test_rejects_mismatched_or_invalid_calibration(self):
        self.calibration["width"] = 12
        with self.assertRaises(ValueError):
            self.measure()
        self.calibration["width"] = 16
        self.calibration["world_rotation"][0][0] = 2
        with self.assertRaises(ValueError):
            self.measure()

    def test_capture_artifacts_and_staleness_across_motion_and_restore(self):
        with tempfile.TemporaryDirectory() as temp:
            backend = Tabletop(1, 100)
            backend.capture_rgbd = lambda camera: (self.rgb, self.depth, self.calibration, 0.0)
            runtime = Runtime(
                Path(temp) / "run",
                backend,
                Limits(100, 3, 30, 10),
                access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
            )
            checkpoint = runtime.checkpoint()["checkpoint"]
            self.assertEqual(runtime.check({"kind": "measurement_valid"})["status"], "NOT_CHECKED")
            capture = runtime.tool("capture", {})
            capture_id = capture["capture_id"]
            result = runtime.tool("measure_color", {"capture_id": capture_id})
            self.assertEqual(result["status"], "PASS")
            self.assertEqual(runtime.check({"kind": "measurement_valid"})["status"], "PASS")
            for artifact in result["artifacts"].values():
                self.assertTrue((runtime.records.root / artifact).exists())
            runtime.step([0, 0, 0, -1])
            stale = runtime.tool("measure_color", {"capture_id": capture_id})
            self.assertEqual(stale["status"], "UNKNOWN")
            self.assertEqual(runtime.check({"kind": "measurement_valid"})["status"], "UNKNOWN")
            self.assertNotIn("surface", stale)
            runtime.restore(checkpoint, "check that old sensor data is not revived")
            self.assertEqual(runtime.scene_revision, 2)
            self.assertEqual(
                runtime.tool("measure_color", {"capture_id": capture_id})["status"], "UNKNOWN"
            )
            # A new observation after restore is valid and stored with the new branch.
            fresh = runtime.tool("capture", {})
            self.assertEqual(fresh["branch"], runtime.branch)
            self.assertEqual(
                runtime.tool("measure_color", {"capture_id": fresh["capture_id"]})["status"], "PASS"
            )

    def test_grasp_proposals_keep_explicit_priors_and_never_claim_grasp_success(self):
        with tempfile.TemporaryDirectory() as temp:
            self.calibration["intrinsics"][0][0] = 160
            self.calibration["intrinsics"][1][1] = 160
            backend = Tabletop(1, 100)
            backend.kinematic_model = lambda: None  # sensor/geometry contract fixture
            backend.capture_rgbd = lambda camera: (self.rgb, self.depth, self.calibration, 0.0)
            runtime = Runtime(
                Path(temp) / "run",
                backend,
                Limits(100, 3, 30, 10),
                access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
            )
            view = runtime.tool("capture", {})
            self.assertEqual(
                runtime.tool("propose_grasps", {"capture_id": view["capture_id"]})["status"],
                "UNKNOWN",
            )
            backend.grasp_prior = {
                "gripper": "explicit fixture parallel jaw",
                "closing_axis": "grip site local X",
                "maximum_opening_m": 0.08,
                "assumed_top_insertion_m": 0.015,
                "approach_offset_m": 0.12,
            }
            proposed = runtime.tool("propose_grasps", {"capture_id": view["capture_id"]})
            self.assertEqual(proposed["status"], "PASS")
            self.assertTrue(proposed["candidates"])
            for candidate in proposed["candidates"]:
                self.assertEqual(candidate["grasp_status"], "NOT_CHECKED")
                self.assertAlmostEqual(
                    float(self.np.linalg.norm(candidate["quaternion_wxyz"])), 1.0
                )
                self.assertGreater(candidate["approach_position"][2], candidate["position"][2])
            self.assertEqual(runtime.actions, 0)
            runtime.step([0, 0, 0, -1])
            self.assertEqual(
                runtime.tool("propose_grasps", {"capture_id": view["capture_id"]})["status"],
                "UNKNOWN",
            )


class UnsupportedSensingTests(unittest.TestCase):
    def test_core_backend_has_no_synthetic_rgbd(self):
        with tempfile.TemporaryDirectory() as temp:
            runtime = Runtime(
                Path(temp) / "run",
                Tabletop(1, 100),
                access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
            )
            self.assertEqual(runtime.tool("capture", {})["status"], "UNKNOWN")
            self.assertEqual(
                runtime.tool("measure_color", {"capture_id": "missing"})["status"], "UNKNOWN"
            )
