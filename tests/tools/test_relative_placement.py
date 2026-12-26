"""相邻放置只依赖主视图标定、可见足迹和当前深度。"""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from roz.tools.planning.common.relative_placement import (
    centers,
    horizontal_axes,
    propose_relative_placement,
    support_height,
)


class RelativeTests(unittest.TestCase):
    def setUp(self):
        self.ref = (np.array([0.22, 0.18]), np.array([0.07, 0.04]))
        self.held = (np.array([0.05, 0.18]), np.array([0.02, 0.03]))

    def test_edges_and_order(self):
        for relation, axis, sign in (
            ("right_of", 0, 1),
            ("left_of", 0, -1),
            ("in_front_of", 1, 1),
            ("behind", 1, -1),
        ):
            choices = centers(self.ref, self.held, relation)
            previous = self.ref[1][axis] + self.held[1][axis]
            for _, xy in choices:
                self.assertEqual(xy[1 - axis], self.ref[0][1 - axis])
                distance = sign * (xy[axis] - self.ref[0][axis])
                self.assertGreater(distance, previous)
                previous = distance
        self.assertEqual(centers(self.ref, self.held, "next_to")[0][0], "left_of")
        other = (np.array([0.42, 0.22]), self.ref[1])
        mid = centers(self.ref, self.held, "between", other)[0][1]
        np.testing.assert_allclose(mid, [0.32, 0.20])

    def test_rotated_view(self):
        transform = np.eye(4)
        transform[:3, :3] = [[0, 1, 0], [1, 0, 0], [0, 0, -1]]
        axes = horizontal_axes({"T_base_from_camera": transform})
        np.testing.assert_allclose(axes, [[0, 1], [1, 0]])

    def test_surface_support(self):
        points = np.zeros((20, 3))
        points[:4, 2] = 0.4
        self.assertEqual(support_height(points, np.zeros(2)), 0.0)
        self.assertIsNone(support_height(points, np.ones(2)))

    def test_suspended_gripper_does_not_hide_support_in_projection(self):
        cloud = np.zeros((100, 3))
        cloud[20:, 2] = 0.3
        self.assertEqual(support_height(cloud, np.zeros(2), ceiling=0.09), 0.0)
        self.assertIsNone(support_height(cloud[20:], np.zeros(2), ceiling=0.09))

    def test_frame_and_access(self):
        runtime = SimpleNamespace(
            access=SimpleNamespace(privileged=False, sensors="rgbd"),
            event=Mock(return_value={"id": 45}),
            measurements=Mock(),
        )
        runtime.measurements.for_planning.side_effect = lambda k: {"obs_id": k}
        result = propose_relative_placement(runtime, "a", "b", "right_of")
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertFalse(result["candidates"])
        with self.assertRaises(ValueError):
            propose_relative_placement(runtime, "a", "b", "between")
        runtime.access.privileged = True
        with self.assertRaises(ValueError):
            propose_relative_placement(runtime, "a", "b", "left_of")

    def test_synthetic_frame(self):
        calibration = dict(
            width=128,
            height=128,
            intrinsics=[[200, 0, 64], [0, 200, 64], [0, 0, 1]],
            T_base_from_camera=np.eye(4).tolist(),
        )
        frame = dict(
            metadata=dict(camera="agentview", obs_id="one", calibration=calibration),
            depth=np.ones((128, 128)),
        )
        runtime = SimpleNamespace(
            access=SimpleNamespace(privileged=False, sensors="rgbd"),
            event=Mock(return_value={"id": 4}),
            measurements=Mock(),
        )
        runtime.measurements.for_planning.return_value = {"obs_id": "one"}
        runtime.measurements.current.return_value = frame
        cloud = np.array([[x, y, 1] for x in (-0.03, 0.03) for y in np.linspace(-0.03, 0.03, 20)])
        with patch("roz.tools.planning.common.relative_placement.read_points", return_value=cloud):
            result = propose_relative_placement(runtime, "a", "b", "right_of")
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["clearance_status"], "NOT_CHECKED")
        self.assertEqual(len(result["candidates"]), 3)
        self.assertGreater(result["candidates"][0]["point_base_m"][0], 0.06)

    def test_tangent_rotation_compensates_grasp_offset(self):
        from scipy.spatial.transform import Rotation

        from roz.tools.planning.common.relative_placement import tangent_pose

        pose = dict(position=[0.01, 0.0, 0.3], quaternion_wxyz=[0, 1, 0, 0])
        cloud = np.array([[x, y, 0.26] for x in (-0.02, 0.02) for y in (-0.04, 0.04)] * 10)
        proposal = dict(
            footprint_center_base_m=[0.0, 0.0],
            reference_center_base_m=[0.0, 0.0],
            relation="right_of",
        )
        candidate = dict(point_base_m=[0.13, 0.0, 0.0])
        target = tangent_pose(pose, cloud, proposal, candidate, 0.018)
        rotation = Rotation.from_quat(target["quaternion_wxyz"], scalar_first=True)
        jaw = rotation.as_matrix()[:, 0]
        self.assertAlmostEqual(jaw[0], 0.0)
        np.testing.assert_allclose(
            np.array(target["position"]) - jaw * 0.01, [0.15, 0, 0.058], atol=1e-8
        )
        self.assertEqual(candidate["point_base_m"], [0.13, 0.0, 0.0])

    def test_approach_failure_does_not_start_descent(self):
        from roz.tools.planning.common.relative_placement import carry_relative

        state = Mock()
        state.call.return_value = {
            "status": "PASS",
            "plan": {"plan_id": "one"},
            "selected_index": 0,
        }
        state.move.return_value = {"status": "FAIL", "reason": "stopped"}
        result = carry_relative(
            state, [{"target_pose": {"position": [0.1, 0.2, 0.04]}}], {"eef": [0.1, 0, 0.3]}
        )
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(state.call.call_count, 1)
        self.assertEqual(
            state.call.call_args.kwargs["candidates"][0]["target_pose"]["position"][2], 0.3
        )
