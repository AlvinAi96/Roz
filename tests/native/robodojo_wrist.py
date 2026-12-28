"""仅加载真实 X5 的结构和腕部零件。无需显卡、仿真场景或策略模型。"""

import os
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
from scipy.spatial.transform import Rotation

from roz.functions.kinematics.hardware_fk import fk
from roz.robots.x5 import jaw_center, wrist_overlap


class WristGeometryTests(unittest.TestCase):
    def test_last_joint_rotates_about_tool_x_through_the_jaw_center(self):
        urdf = Path(os.environ["ASSETS"]) / "Robots/x5/X5A.urdf"
        for bend, roll in [(0.0, 0.4), (0.7, -0.8), (-1.2, 0.3)]:
            with self.subTest(bend=bend, roll=roll):
                start, end = (
                    fk(urdf, "link4", "link6", {"joint5": bend, "joint6": angle})
                    for angle in (0.0, roll)
                )
                np.testing.assert_allclose(jaw_center(end), jaw_center(start), atol=1e-9)
                change = Rotation.from_matrix(end[:3, :3] @ start[:3, :3].T)
                np.testing.assert_allclose(change.as_rotvec(), roll * start[:3, 0], atol=1e-9)

    def test_static_hardware_only(self):
        urdf = Path(os.environ["ASSETS"]) / "Robots/x5/X5A.urdf"
        for sign in (-1, 1):
            for bend, roll, overlap in [(90, 0, False), (92, 0, False), (100, 0, True)]:
                with self.subTest(sign=sign, bend=bend):
                    q = np.deg2rad([0, 0, 0, 0, sign * bend, roll])
                    self.assertEqual(wrist_overlap(urdf, q), overlap)

    def test_roll_changes_clearance_and_result_is_repeatable(self):
        urdf = Path(os.environ["ASSETS"]) / "Robots/x5/X5A.urdf"
        with patch("numpy.random.random", side_effect=AssertionError("unexpected random ray")):
            for _ in range(2):
                self.assertFalse(wrist_overlap(urdf, np.deg2rad([0, 0, 0, 0, 92, 0])))
                self.assertTrue(wrist_overlap(urdf, np.deg2rad([0, 0, 0, 0, 92, -90])))
                # 这一姿态只有前臂的顶点进入外壳，单向检查会漏掉。
                self.assertTrue(wrist_overlap(urdf, np.deg2rad([0, 0, 0, 0, 93, -25])))
                self.assertTrue(wrist_overlap(urdf, np.deg2rad([0, 0, 0, 0, -93, -10])))
