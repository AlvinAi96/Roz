import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from roz.tools.action.single.view_adjustment import direct_view_path


class ViewAdjustmentTests(unittest.TestCase):
    def setUp(self):
        joints = np.zeros(7)
        hardware = SimpleNamespace(evaluate=Mock(return_value=(np.zeros(3), np.eye(3), None)))
        self.model = SimpleNamespace(hardware=hardware, current_q=joints)
        self.pose = {"frame": "world", "position": [0.035, 0, 0], "quaternion_wxyz": [1, 0, 0, 0]}

    def test_short_path_uses_one_ik_and_disables_global_search(self):
        checked = {"status": "PASS", "waypoints": [[0] * 7, [0.03] * 7]}
        target = np.array(self.pose["position"])
        with (
            patch(
                "roz.functions.kinematics.pose_ik.world_target",
                return_value=(target, np.eye(3), None),
            ),
            patch(
                "roz.functions.kinematics.pose_ik.inverse_kinematics",
                return_value={"status": "PASS", "joints": [0.03] * 7},
            ) as ik,
            patch(
                "roz.tools.planning.common.joint_path.plan_joint_path", return_value=checked
            ) as plan,
        ):
            result = direct_view_path("ik.sock", self.model, self.pose, Mock())
        self.assertEqual(result["method"], "direct_view_adjustment")
        ik.assert_called_once()
        self.assertEqual(plan.call_args.kwargs["iterations"], 0)

    def test_outside_local_range_does_not_call_ik(self):
        with (
            patch(
                "roz.functions.kinematics.pose_ik.world_target",
                return_value=(np.array([0.061, 0, 0]), np.eye(3), None),
            ),
            patch("roz.functions.kinematics.pose_ik.inverse_kinematics") as ik,
        ):
            result = direct_view_path("ik.sock", self.model, self.pose, Mock())
        self.assertEqual(result["status"], "UNKNOWN")
        ik.assert_not_called()

    def test_large_joint_jump_is_rejected(self):
        target = np.array(self.pose["position"])
        with (
            patch(
                "roz.functions.kinematics.pose_ik.world_target",
                return_value=(target, np.eye(3), None),
            ),
            patch(
                "roz.functions.kinematics.pose_ik.inverse_kinematics",
                return_value={"status": "PASS", "joints": [0.19] * 7},
            ),
            patch("roz.tools.planning.common.joint_path.plan_joint_path") as plan,
        ):
            result = direct_view_path("ik.sock", self.model, self.pose, Mock())
        self.assertEqual(result["status"], "UNKNOWN")
        plan.assert_not_called()


class VisiblePlacementTests(unittest.TestCase):
    def test_protruding_object_requires_substantial_interior_surface(self):
        from roz.tools.planning.common.placement_geometry import placement_relation

        horizontal = np.array(
            [(x, y) for x in np.linspace(-0.018, 0.018, 12) for y in np.linspace(-0.018, 0.018, 12)]
        )
        protruding = np.c_[horizontal, np.full(len(horizontal), 0.027)]
        interior = np.c_[horizontal[:68], np.full(68, -0.028)]
        region = {
            "relation": "inside",
            "height_m": 0.0,
            "margin_m": 0.003,
            "edges": [[1.0, 0.0, -0.06], [-1.0, 0.0, -0.06], [0.0, 1.0, -0.06], [0.0, -1.0, -0.06]],
        }
        self.assertEqual(placement_relation(np.vstack((protruding, interior)), region), "inside")
        self.assertEqual(placement_relation(protruding, region), "uncertain")
        shallow = interior + [0.0, 0.0, 0.020]
        self.assertEqual(placement_relation(np.vstack((protruding, shallow)), region), "uncertain")
