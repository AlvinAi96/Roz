import importlib.util
import tempfile
import unittest
from pathlib import Path

from roz.envs.tabletop import Tabletop
from roz.runtime.session import Runtime

NUMERIC = all(importlib.util.find_spec(x) is not None for x in ("numpy", "PIL"))


@unittest.skipUnless(NUMERIC, "requires NumPy/Pillow")
class VisualFeedbackTests(unittest.TestCase):
    def runtime(self, root, attached):
        import numpy as np

        class CameraRobot(Tabletop):
            def __init__(self):
                super().__init__(1, 100)
                self.state["eef"] = [0.0, 0.0, 0.4]
                self.object_center = np.array([0.0, 0.0, 0.35])
                self.attached = attached
                self.fingers = [0.02, -0.02]

            def observe(self):
                return {**super().observe(), "gripper_qpos": self.fingers}

            def step(self, action):
                self.state["eef"] = [x + d for x, d in zip(self.state["eef"], action[:3])]
                if self.attached:
                    self.object_center += np.array(action[:3])
                return self.observe()

            def capture_rgbd(self, camera):
                rows, cols = np.indices((128, 128))
                top = self.object_center[2] + 0.025
                axial = 1 - top
                x = (cols + 0.5 - 64) / 100 * axial
                y = -(rows + 0.5 - 64) / 100 * axial
                mask = (abs(x - self.object_center[0]) < 0.04) & (
                    abs(y - self.object_center[1]) < 0.04
                )
                depth = np.ones((128, 128))
                depth[mask] = axial
                rgb = np.zeros((128, 128, 3), dtype=np.uint8)
                rgb[mask] = [180, 50, 70]
                k = {
                    "width": 128,
                    "height": 128,
                    "intrinsics": [[100, 0, 64], [0, 100, 64], [0, 0, 1]],
                    "world_position": [0, 0, 1],
                    "world_rotation": np.eye(3).tolist(),
                    "camera_convention": "mujoco_opengl",
                    "image_origin": "top_left",
                    "hidden_layout": "MUST_NOT_REACH_CAPTURE",
                }
                return rgb, depth, k, 0.0

        r = Runtime(root, CameraRobot())
        r.backend.check = lambda p: (_ for _ in ()).throw(AssertionError("native check forbidden"))
        return r

    def measure(self, r):
        import numpy as np

        c = r.tool("capture", {})
        self.assertNotIn("hidden_layout", c["calibration"])
        image = r.sensing.captures[c["capture_id"]]["rgb"]
        rows, cols = np.nonzero(image[:, :, 0] > 100)
        # All ROI coordinates come from rendered pixels, never object_center.
        box = [int(cols.min()), int(rows.min()), int(cols.max() + 1), int(rows.max() + 1)]
        return r.tool(
            "measure_region",
            {
                "capture_id": c["capture_id"],
                "bbox_xyxy": box,
                "seed_xy": [int(np.median(cols)), int(np.median(rows))],
            },
        )

    def test_visual_following_and_empty_grasp_have_distinct_estimates(self):
        for attached in (False, True):
            with self.subTest(attached=attached), tempfile.TemporaryDirectory() as tmp:
                r = self.runtime(Path(tmp) / "run", attached)
                before = self.measure(r)
                r.step([0, 0, 0.03, 1], repeat=2)
                after = self.measure(r)
                predicate = {
                    "kind": "visual_grasp_estimate",
                    "from_event": before["evidence_event"],
                    "to_event": after["evidence_event"],
                }
                result = r.check(predicate)
                self.assertEqual(result["status"], "PASS" if attached else "FAIL", result)
                self.assertEqual(r.actions, 2)
                self.assertIn("not native", result["evidence"]["scope"])

    def test_relative_motion_keeps_camera_identity_after_capture_eviction(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run", True)

            def fixed_reference(capture_id):
                return r.tool(
                    "measure_region",
                    {
                        "capture_id": capture_id,
                        "bbox_xyxy": [90, 90, 110, 110],
                        "seed_xy": [100, 100],
                    },
                )

            before = self.measure(r)
            fixed_before = fixed_reference(before["capture_id"])
            r.step([0, 0, 0.03, 1], repeat=2)
            after = self.measure(r)
            fixed_after = fixed_reference(after["capture_id"])
            self.assertEqual(before["camera"], after["camera"])
            del r.sensing.captures[before["capture_id"]]
            predicate = {
                "kind": "visual_relative_motion",
                "min_translation": 0.04,
                "object_before": before["evidence_event"],
                "reference_before": fixed_before["evidence_event"],
                "object_after": after["evidence_event"],
                "reference_after": fixed_after["evidence_event"],
            }
            result = r.check(predicate)
            self.assertEqual(result["status"], "PASS", result)
            self.assertAlmostEqual(result["evidence"]["displacement_m"], 0.06)
            r.sensing.measurements[after["evidence_event"]]["camera"] = "different_camera"
            self.assertEqual(r.check(predicate)["status"], "UNKNOWN")

    def test_translation_tracks_fresh_depth_and_rejects_stationary_surface(self):
        import numpy as np

        from roz.tools.planning.single.approach import read_current_region
        from roz.tools.action.single.contact_translation import track_patch

        for attached in (False, True):
            with self.subTest(attached=attached), tempfile.TemporaryDirectory() as tmp:
                runtime = self.runtime(Path(tmp) / "run", attached)
                initial = self.measure(runtime)
                _, points = read_current_region(runtime, initial["evidence_event"])
                runtime.step([0.05, 0.0, 0.0, 1.0])
                after = runtime.tool("capture", {})
                frame = runtime.sensing.captures[after["capture_id"]]
                result = track_patch(
                    points, np.array([1.0, 0.0, 0.0]), 0.0, 0.05, np.array([0.05, 0.0, 0.4]), frame
                )
                if not attached:
                    self.assertIsNone(result)
                else:
                    self.assertIsNotNone(result)
                    displacement, _, _, moved, stationary = result
                    self.assertAlmostEqual(displacement, 0.05, places=2)
                    self.assertGreaterEqual(moved, 2 * stationary)

    def test_stale_other_branch_and_closed_fingers_are_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run", True)
            before = self.measure(r)
            r.step([0, 0, 0.03, 1], repeat=2)
            r.backend.fingers = [0.0, 0.0]
            after = self.measure(r)
            predicate = {
                "kind": "visual_grasp_estimate",
                "from_event": before["evidence_event"],
                "to_event": after["evidence_event"],
            }
            self.assertEqual(r.check(predicate)["status"], "UNKNOWN")
            r.step([0, 0, 0.01, 1])
            self.assertEqual(r.check(predicate)["status"], "UNKNOWN")
            checkpoint = r.checkpoint("分支校验")["checkpoint"]
            r.restore(checkpoint, "旧分支证据不可复用")
            self.assertNotEqual(r.branch, "main")
            self.assertEqual(r.check(predicate)["status"], "UNKNOWN")

    def test_observed_drop_requires_an_earlier_following_estimate(self):
        for dropped in (False, True):
            with self.subTest(dropped=dropped), tempfile.TemporaryDirectory() as tmp:
                r = self.runtime(Path(tmp) / "run", True)
                a = self.measure(r)
                r.step([0, 0, 0.03, 1], repeat=2)
                b = self.measure(r)
                if dropped:
                    r.backend.attached = False
                    r.backend.object_center[2] -= 0.06
                r.step([0, 0, 0.03, 1])
                c = self.measure(r)
                result = r.check(
                    {
                        "kind": "visual_drop_estimate",
                        "grasp_from_event": a["evidence_event"],
                        "grasp_to_event": b["evidence_event"],
                        "current_event": c["evidence_event"],
                    }
                )
                self.assertEqual(result["status"], "PASS" if dropped else "FAIL", result)

    def test_image_selected_surface_relation_is_not_a_native_support_predicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run", True)
            obj = self.measure(r)
            capture = next(iter(r.sensing.captures))
            # Region-growing selects the visible background around the object.
            floor = r.tool(
                "measure_region",
                {"capture_id": capture, "bbox_xyxy": [20, 20, 108, 108], "seed_xy": [24, 24]},
            )
            predicate = {
                "kind": "visible_relation",
                "object_event": obj["evidence_event"],
                "reference_event": floor["evidence_event"],
            }
            self.assertEqual(r.check(predicate)["status"], "PASS")
            self.assertEqual(
                r.check({**predicate, "relation": "near_visible_surface"})["status"], "FAIL"
            )
            self.assertEqual(
                r.check({**predicate, "relation": "within_visible_aabb"})["status"], "UNKNOWN"
            )
            r.step([0, 0, 0.01, 1])
            self.assertEqual(r.check(predicate)["status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
