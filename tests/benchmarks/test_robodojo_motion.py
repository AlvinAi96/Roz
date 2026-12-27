"""用可控的路径和传感器回执验证 X5 的动作边界，不启动仿真器。"""

import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

from roz.benchmarks.robodojo.joint.motion import ARMS, CAP, Motion, low_progress, sweep_violation
from roz.functions.kinematics.hardware_fk import from_pose
from roz.robots.x5 import jaw_center, shift


def pose(x=0, y=0, z=0):
    return [x, y, z, 1, 0, 0, 0]


class SweepTests(unittest.TestCase):
    def test_jaws_use_tool_frame_once(self):
        for p in (pose(0.2), [0, 0.1, 0.6, 0.5, -0.5, 0.5, 0.5]):
            np.testing.assert_allclose(jaw_center(from_pose(p)), shift(p)[:3], atol=1e-10)

    def test_intended_descent_and_small_bend_are_allowed(self):
        a = np.array([2, -1, 0.9])
        b = a - [0, 0, 0.3]
        self.assertIsNone(sweep_violation(a, b, np.array([a, (a + b) / 2, b])))
        self.assertIsNone(sweep_violation(a, a, np.array([a - [0, 0, 0.01]])))

    def test_dip_detour_and_overshoot(self):
        a = np.zeros(3)
        b = np.array([0.1, 0, 0])
        for point, field, expected in (
            ([0.05, 0, -0.08], "dip_mm", 80),
            ([0.05, 0.2, 0], "detour_mm", 200),
            ([0.3, 0, 0], "detour_mm", 200),
        ):
            with self.subTest(point=point):
                violation = sweep_violation(a, b, np.array([point, b]))
                self.assertEqual(violation[field], expected)

    def test_progress_counts_forward_travel_only(self):
        goal = pose(0, 0, -0.004)
        alert = low_progress(pose(), goal, pose(0.002, 0, -0.0002))
        self.assertEqual(alert, {"requested_mm": 4, "advanced_mm": 0.2})
        self.assertLess(low_progress(pose(), goal, pose(0, 0, 0.001))["advanced_mm"], 0)
        self.assertIsNone(low_progress(pose(), goal, pose(0.002, 0, -0.001)))
        self.assertIsNone(low_progress(pose(), pose(0.002), pose()))
        self.assertIsNone(low_progress(pose(), pose(0.02), pose()))
        self.assertIsNone(low_progress(pose(), [0.004, 0, 0, 0.5, 0.5, 0.5, 0.5], pose()))


class MotionTests(unittest.TestCase):
    def setUp(self):
        self.joints = {s: np.zeros(6) for s in ARMS}
        robots = [
            SimpleNamespace(
                robot_name=s,
                entity_origin_pose=pose(),
                ee_link_name="tool",
                arm_joint_indices=0,
            )
            for s in ARMS
        ]
        limits = Mock()
        limits.cpu.return_value.numpy.return_value = np.tile([-4, 4], (6, 1))
        self.planners = {s: Mock() for s in ARMS}
        manager = SimpleNamespace(
            get_robot_by_arm_name=dict(zip(["left_arm", "right_arm"], robots)).__getitem__,
            get_joint=lambda r: [self.joints[r.robot_name]],
            robot_list=robots,
            robot_key=[SimpleNamespace(data=SimpleNamespace(joint_pos_limits=[[limits]]))] * 2,
            planner=self.planners,
        )
        self.env = SimpleNamespace(
            robot_manager=manager, take_action=Mock(), is_episode_end=lambda: False
        )
        self.motion = Motion(self.env)
        # 夹持中心随前三个模拟轴平移。后面三轴只影响联合路径的步数。
        self.motion.link = lambda side, name, q: from_pose(pose(*q[:3]))
        self.motion.feedback = lambda: {s: pose() for s in ARMS}
        self.motion.fingers = lambda: {s: [0.04, 0.04] for s in ARMS}
        self.state = {s + "_ee_joint_state": [1] for s in ARMS}
        self.state.update({s + "_ee_pose": pose() for s in ARMS})
        self.log = []

    def solve(self, side, *points):
        self.planners[side].plan_path.return_value = dict(status="Success", position=points)

    def execute(self, **cmd):
        module = SimpleNamespace(validate_action_chunk=Mock())
        with patch.dict(sys.modules, {"XPolicyLab.utils.action_chunks": module}):
            return self.motion.execute(cmd, self.state, self.log)

    def test_one_bad_path_holds_both_arms_and_grippers(self):
        self.solve("left", [0.1, 0, 0, 0, 0, 0])
        self.solve("right", [0, 0, -0.1, 0, 0, 0], [0.1, 0, 0, 0, 0, 0])
        feedback = self.execute(left=pose(0.1), right=pose(0.1), left_grip=0)
        self.assertEqual(feedback["status"], "path_rejected")
        self.assertGreater(feedback["dip_mm"], 30)
        self.assertEqual((feedback["executed"], feedback["arm"], self.log), (0, "right", []))
        self.env.take_action.assert_not_called()
        self.assertEqual(self.motion.grip, dict(left=1, right=1))

    def test_partial_checks_sent_prefix_and_never_closes_early(self):
        self.solve("left", *[[0, 0, 0, q, 0, 0] for q in (0.4, 0.8, 1.2)], [0, 0, -0.2, 1.2, 0, 0])
        feedback = self.execute(left=pose(0.05), left_grip=0)
        self.assertEqual((feedback["status"], feedback["executed"]), ("partial", CAP))
        self.assertTrue(all(s["action"]["left_ee_joint_state"] == [1] for s in self.log))

    def test_reference_is_measured_once_and_only_for_requested_return(self):
        self.joints["right"][0] = 0.25
        self.motion.plan({"hold": 1}, self.state)
        self.joints["right"][0] = 0.15
        self.state["right_ee_pose"][0] = 0.3
        p = self.planners["right"]
        p.plan_joint.return_value = dict(status="Success", position=[[0, 0, 0, 0, 0, 0]])
        self.solve("right", [0.1, 0, 0, 0, 0, 0])
        self.motion.plan({"right": pose(0.1)}, self.state)
        p.plan_joint.assert_not_called()
        self.motion.plan({"right": pose()}, self.state)
        self.assertEqual(p.plan_joint.call_args.args[1][0], 0.25)
        self.assertEqual(p.plan_path.call_count, 1)
        p.plan_joint.return_value = dict(status="Fail")
        self.motion.plan({"right": pose()}, self.state)
        self.assertEqual(p.plan_path.call_count, 2)

    def test_missed_pose_is_not_complete_even_without_grip_command(self):
        self.solve("left", [0.1, 0, 0, 0, 0, 0])
        for extra, status in (({}, "tracking_error"), ({"left_grip": 0}, "jaw_deferred")):
            with self.subTest(status=status):
                feedback = self.execute(left=pose(0.1), **extra)
                self.assertEqual(feedback["status"], status)
                self.assertEqual(feedback["jaw_steps_done"], 0)
                self.assertEqual(feedback["executed"], 2)

    def test_small_translation_pauses_but_deliberate_grip_still_records_execution(self):
        self.solve("right", [0.006, 0, 0, 0, 0, 0])
        info = self.execute(right=pose(0.006))
        self.assertEqual((info["status"], info["arm"]), ("low_progress", "right"))
        self.assertEqual((info["requested_mm"], info["advanced_mm"]), (6, 0))
        self.assertEqual(info["executed"], 1)
        grip = self.execute(right=pose(0.006), right_grip=0)
        self.assertEqual(grip["status"], "complete")
        self.assertEqual(grip["jaw_steps_done"], 6)
        self.assertEqual(self.motion.grip["right"], 0)
