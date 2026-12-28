"""只读 Aloha 的 URDF 和连杆网格。不加载场景或模型。"""

import os
from pathlib import Path
from types import SimpleNamespace
import unittest

import numpy as np

from roz.robots.aloha import AlohaArm


def arm_for(side):
    parts = Path(os.environ["ROBOTWIN_ROOT"]) / "assets/embodiments/aloha-agilex"
    robot = SimpleNamespace()
    base = SimpleNamespace(to_transformation_matrix=lambda: np.eye(4))
    setattr(robot, side + "_entity_origion_pose", base)
    setattr(robot, side + "_urdf_path", parts / "urdf/arx5_description_isaac.urdf")
    setattr(robot, side + "_move_group", f"f{side[0]}_link6")
    setattr(robot, side + "_gripper_bias", 0.12)
    return AlohaArm(robot, side)


class AlohaWristTests(unittest.TestCase):
    def test_clearance_depends_on_both_axes(self):
        for side in ("left", "right"):
            arm = arm_for(side)
            for bend, roll, overlap in (
                (-90, 0, False),
                (-103, 0, False),
                (-103, 45, True),
                (-107, 90, False),
                (-110, 0, True),
                (110, 0, True),
            ):
                for flip in (0, 180):
                    q = np.deg2rad([0, 0, 0, bend, roll, flip])
                    self.assertEqual(arm.wrist_overlap(q), overlap, (side, bend, roll))

    def test_exact_inverse_still_checks_link_overlap(self):
        for side in ("left", "right"):
            arm = arm_for(side)
            for bend, overlap in ((-85, False), (-110, True)):
                q = np.deg2rad([0, 90, 90, bend, 0, 0])
                before = q.copy()
                solution = arm.inverse(*arm.fk(q), q)
                self.assertEqual(solution is None, overlap)
                np.testing.assert_array_equal(q, before)
