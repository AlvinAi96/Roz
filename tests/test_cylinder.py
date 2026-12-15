"""几何法只给出可尝试的抓取位姿，物理验证另行记录。"""

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from roz.tools.cylinder import fit_rim, top_grasps

GRIPPER = dict(closing_axis="grip site local X", maximum_opening_m=0.08, approach_offset_m=0.12)


def circle(radius=0.03, angle=2 * np.pi):
    theta = np.linspace(0, angle, 96, endpoint=False)
    ring = np.column_stack(
        (0.3 + radius * np.cos(theta), -0.2 + radius * np.sin(theta), np.full(96, 0.06))
    )
    return np.vstack((ring, ring - [0, 0, 0.05]))


class CylinderTests(unittest.TestCase):
    def test_four_poses(self):
        fit = fit_rim(circle())
        np.testing.assert_allclose(fit["center_base_m"], [0.3, -0.2, 0.06])
        poses = top_grasps(fit, GRIPPER)
        self.assertEqual([p["yaw_deg"] for p in poses], [0, 45, 90, 135])
        for p in poses:
            self.assertAlmostEqual(p["required_opening_m"], 0.066)
            self.assertEqual(p["grasp_pose"]["frame"], "base")
            self.assertAlmostEqual(np.linalg.norm(p["grasp_pose"]["quaternion_wxyz"]), 1.0)
            self.assertGreater(p["approach_pose"]["position"][2], 0.06)
            self.assertTrue(0.035 <= p["grasp_pose"]["position"][2] < 0.06)

    def test_unsupported_rim_and_clearance(self):
        with self.assertRaisesRegex(ValueError, "圆弧"):
            fit_rim(circle(angle=np.pi / 2))
        with self.assertRaisesRegex(ValueError, "开口"):
            top_grasps(fit_rim(circle(radius=0.04)), GRIPPER)
        with self.assertRaisesRegex(ValueError, "高度"):
            top_grasps(fit_rim(circle()[:96]), GRIPPER)
        with self.assertRaises(ValueError):
            fit_rim(np.zeros((40, 3)))

    @unittest.skipUnless(
        os.getenv("ROZ_SAM3_SOCKET") and os.getenv("ROZ_TEST_LIBERO") == "1",
        "需要 LIBERO-PRO 和 SAM 3",
    )
    def test_two_views_no_actions_and_expired_candidate(self):
        from roz.envs import create_backend
        from roz.runtime.session import Runtime
        from roz.tools.sam3 import Sam3

        env = create_backend("libero-swap-can", 0, 100)
        self.addCleanup(env.close)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        session = Runtime(
            Path(tmp.name) / "run", env, segmenter=Sam3(os.environ["ROZ_SAM3_SOCKET"])
        )
        centers = []
        for camera, target in [("agentview", "blue can"), ("robot0_eye_in_hand", "can")]:
            obs = session.tool("capture", dict(camera=camera, resolution=512))
            result = session.tool("measure", dict(obs_id=obs["obs_id"], target=target))
            self.assertEqual(result["status"], "PASS", result)
            self.assertEqual(len(result["candidates"]), 1)
            args = dict(candidate_id=result["candidates"][0]["candidate_id"])
            proposal = session.tool("grasp_candidates", args)
            self.assertEqual(proposal["status"], "PASS", proposal)
            self.assertEqual(len(proposal["candidates"]), 4)
            centers.append(proposal["fit"]["center_base_m"])
        self.assertEqual(session.actions, 0)
        error = np.linalg.norm(np.subtract(*centers))
        print("双视角罐顶中心差（米）", error)
        self.assertLess(error, 0.003)
        session.step([0, 0, 0, 0, 0, 0, -1])
        self.assertEqual(session.tool("grasp_candidates", args)["status"], "UNKNOWN")
        session.seal_grade()
        session.finish()
