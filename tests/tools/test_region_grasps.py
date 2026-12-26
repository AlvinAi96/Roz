import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.envs.tabletop import Tabletop
from roz.runtime.session import Runtime

NUMERIC = all(importlib.util.find_spec(x) is not None for x in ("numpy", "PIL"))


@unittest.skipUnless(NUMERIC, "requires NumPy/Pillow")
class RegionGraspTests(unittest.TestCase):
    def runtime(self, root):
        import numpy as np

        class Camera(Tabletop):
            grasp_prior = {
                "gripper": "declared parallel jaw fixture",
                "closing_axis": "grip site local X",
                "maximum_opening_m": 0.08,
                "assumed_top_insertion_m": 0.015,
                "approach_offset_m": 0.12,
            }
            invalid_depth = False

            def kinematic_model(self):
                raise AssertionError("scene truth must not be queried for candidates")

            def capture_rgbd(self, camera):
                rgb = np.zeros((32, 32, 3), dtype=np.uint8)
                rgb[8:24, 10:22] = 110  # gray surface, absent from the color segmenter
                depth = np.full((32, 32), np.nan if self.invalid_depth else 0.5)
                k = {
                    "width": 32,
                    "height": 32,
                    "intrinsics": [[200, 0, 16], [0, 200, 16], [0, 0, 1]],
                    "world_rotation": np.eye(3).tolist(),
                    "world_position": [0, 0, 1],
                    "camera_convention": "mujoco_opengl",
                    "image_origin": "top_left",
                }
                return rgb, depth, k, 0.0

        return Runtime(root, Camera(1, 100), Limits(100, 3, 60, 10))

    def region(self, r, box=None):
        c = r.tool("capture", {})
        return r.tool(
            "measure_region",
            {
                "capture_id": c["capture_id"],
                "bbox_xyxy": box or [9, 7, 23, 25],
                "seed_xy": [16, 16],
            },
        )

    def test_non_color_region_generates_candidates_without_truth_or_actions(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            m = self.region(r)
            # Candidate construction needs only the declared gripper/method,
            # not even the presence of a privileged scene-model API.
            r.backend.kinematic_model = None
            self.assertEqual(m["status"], "PASS")
            self.assertEqual(
                r.tool("propose_grasps", {"capture_id": m["capture_id"]})["status"], "UNKNOWN"
            )
            g = r.tool("propose_grasps", {"measurement_event": m["evidence_event"]})
            self.assertEqual(g["status"], "PASS")
            self.assertTrue(g["candidates"])
            self.assertEqual(g["measurement_event"], m["evidence_event"])
            self.assertEqual(g["capture_id"], m["capture_id"])
            self.assertTrue(all(x["grasp_status"] == "NOT_CHECKED" for x in g["candidates"]))
            self.assertIn("gripper", g["priors"])
            self.assertEqual(r.actions, 0)

    def test_motion_and_branch_restore_do_not_revive_old_region(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            m = self.region(r)
            cp = r.checkpoint()["checkpoint"]
            r.step([0, 0, 0, -1])
            self.assertEqual(
                r.tool("propose_grasps", {"measurement_event": m["evidence_event"]})["status"],
                "UNKNOWN",
            )
            r.restore(cp, "test branch freshness")
            self.assertEqual(
                r.tool("propose_grasps", {"measurement_event": m["evidence_event"]})["status"],
                "UNKNOWN",
            )
            fresh = self.region(r)
            self.assertEqual(
                r.tool("propose_grasps", {"measurement_event": fresh["evidence_event"]})["status"],
                "PASS",
            )

    def test_invalid_missing_and_low_quality_evidence_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            m = self.region(r)
            for args in (
                {},
                {"measurement_event": True},
                {"measurement_event": "1"},
                {"measurement_event": m["evidence_event"], "capture_id": m["capture_id"]},
            ):
                with self.assertRaises(RuntimeError):
                    r.tool("propose_grasps", args)
            self.assertEqual(
                r.tool("propose_grasps", {"measurement_event": 999999})["status"], "UNKNOWN"
            )
            r.backend.invalid_depth = True
            bad = self.region(r)
            self.assertEqual(bad["status"], "UNKNOWN")
            self.assertEqual(
                r.tool("propose_grasps", {"measurement_event": bad["evidence_event"]})["status"],
                "UNKNOWN",
            )

    def test_restricted_program_can_reuse_region_evidence(self):
        from roz.runtime.segments.runner import execute
        from roz.runtime.transport import make_server, start_thread

        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            r.set_plan([{"id": "candidate", "goal": "inspect gray visible surface"}])
            server = make_server(r)
            start_thread(server)
            try:
                code = "v=capture()\nm=measure_region(v['capture_id'],[9,7,23,25],[16,16])\ng=propose_grasps(measurement_event=m['evidence_event'])\nassert_true(g['status']=='PASS')\nassert_true(g['candidates'][0]['grasp_status']=='NOT_CHECKED')"
                result = execute(
                    r,
                    {
                        "id": "candidate",
                        "code": code,
                        "preconditions": [],
                        "postconditions": [
                            {"kind": "eef_at", "position": r.observe()["observation"]["eef"]}
                        ],
                        "estimated_actions": 0,
                        "timeout_s": 10,
                    },
                )
                self.assertEqual(result["program"]["status"], "PASS", result)
                self.assertEqual(result["subtask"]["status"], "PASS", result)
                self.assertEqual(r.actions, 0)
            finally:
                server.shutdown()
                server.server_close()


@unittest.skipUnless(os.environ.get("ROZ_TEST_ROBOSUITE") == "1", "opt-in native Robosuite")
class NativeRegionGraspTests(unittest.TestCase):
    def test_native_image_selected_region_and_default_rpc_candidate_generation(self):
        import numpy as np

        from roz.envs import create_backend
        from roz.runtime.segments.runner import execute
        from roz.runtime.transport import make_server, start_thread
        from roz.tools.perception.common.perception import components

        backend = create_backend("robosuite-lift", 4, 80)

        def forbidden(*args, **kwargs):
            raise AssertionError("native scene/grasp/predicate access is forbidden")

        backend.kinematic_model = forbidden
        backend.check = forbidden
        try:
            with tempfile.TemporaryDirectory() as tmp:
                r = Runtime(Path(tmp) / "run", backend, Limits(80, 3, 90, 10))
                view = r.tool("capture", {})
                rgb = r.sensing.captures[view["capture_id"]]["rgb"].astype(float)
                # A declared red-patch module fixture, selected solely in real RGB.
                mask = (rgb[:, :, 0] > 45) & (
                    rgb[:, :, 0] > 1.4 * np.maximum(rgb[:, :, 1], rgb[:, :, 2])
                )
                groups = components(mask)
                self.assertTrue(groups)
                rows, cols = np.array(groups[0]).T
                box = [int(cols.min()), int(rows.min()), int(cols.max() + 1), int(rows.max() + 1)]
                seed = [int(cols[len(cols) // 2]), int(rows[len(rows) // 2])]
                m = r.tool(
                    "measure_region",
                    {"capture_id": view["capture_id"], "bbox_xyxy": box, "seed_xy": seed},
                )
                self.assertEqual(m["status"], "PASS", m)
                r.set_plan(
                    [
                        {
                            "id": "candidates",
                            "goal": "generate candidates from an image-selected patch",
                        }
                    ]
                )
                server = make_server(r)
                start_thread(server)
                try:
                    result = execute(
                        r,
                        {
                            "id": "candidates",
                            "code": f"g=propose_grasps(measurement_event={m['evidence_event']})\nassert_true(g['status']=='PASS')\nassert_true(g['candidates'][0]['grasp_status']=='NOT_CHECKED')",
                            "estimated_actions": 0,
                            "timeout_s": 20,
                            "preconditions": [],
                            "postconditions": [
                                {"kind": "region_valid", "measurement_event": m["evidence_event"]}
                            ],
                        },
                    )
                    self.assertEqual(result["program"]["status"], "PASS", result)
                    self.assertEqual(result["subtask"]["status"], "PASS", result)
                    self.assertEqual(r.actions, 0)
                    self.assertFalse(r.access.privileged)
                    self.assertFalse(r.access.task_prior)
                finally:
                    server.shutdown()
                    server.server_close()
        finally:
            backend.close()


if __name__ == "__main__":
    unittest.main()
