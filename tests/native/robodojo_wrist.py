"""仅加载真实 X5 的结构和腕部零件。无需显卡、仿真场景或策略模型。"""

import os
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

from roz.robots.x5 import wrist_overlap


class WristGeometryTests(unittest.TestCase):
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
