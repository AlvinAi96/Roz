"""用可控的路径和传感器回执验证 X5 的动作边界，不启动仿真器。"""

import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

from roz.benchmarks.robodojo.joint.motion import (
    ARMS,
    CAP,
    Motion,
    low_progress,
    resample,
    sweep_violation,
    transit_ticks,
)
from roz.functions.kinematics.hardware_fk import from_pose
from roz.robots.x5 import jaw_center, shift


def pose(x=0, y=0, z=0):
    return [x, y, z, 1, 0, 0, 0]


class SweepTests(unittest.TestCase):
    def test_every_transit_preserves_edges_and_joint_step_limit(self):
        for count in range(1, 251):
            ticks = transit_ticks(count)
            self.assertLessEqual(len(ticks), count)
            self.assertEqual(ticks[-1], count)
            steps = np.diff(np.r_[0, ticks]) * 0.05
            self.assertTrue((steps > 0).all())
            self.assertLessEqual(max(steps), 0.08 + 1e-9)
            np.testing.assert_allclose(steps[:2], 0.05)
            np.testing.assert_allclose(steps[-2:], 0.05)

    def test_same_transit_clock_preserves_two_arm_timing(self):
        a = np.zeros((3, 6))
        a[:, 3] = [0, 0.4, 0.8]
        arms = {"left": a, "right": -a / 2}
        n, slow = resample(arms)
        k, fast = resample(arms, transit=True)
        self.assertEqual((n, k), (16, 12))
        np.testing.assert_allclose(fast["right"], -fast["left"] / 2)
        for s in ARMS:
            np.testing.assert_allclose(fast[s][:2], slow[s][:2])
            np.testing.assert_allclose(fast[s][-3:], slow[s][-3:])
        self.assertEqual(resample({}), (0, {}))
        with self.assertRaisesRegex(ValueError, "path_too_long"):
            resample({"left": a * 20}, transit=True)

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
                urdf_path="X5A.urdf",
                arm_joint_indices=0,
                gripper_scale=(-0.01, 0.044),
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
        self.solve(
            "left", *[[0, 0, 0, q, 0, 0] for q in (0.4, 0.8, 1.2, 1.6)], [0, 0, -0.2, 1.6, 0, 0]
        )
        feedback = self.execute(left=pose(0.05), left_grip=0)
        self.assertEqual((feedback["status"], feedback["executed"]), ("partial", CAP))
        self.assertTrue(all(s["action"]["left_ee_joint_state"] == [1] for s in self.log))

    def test_faster_prefix_includes_newly_reachable_hazard(self):
        self.solve("left", *[[0, 0, 0, q, 0, 0] for q in (0.4, 0.8, 1.2)], [0, 0, -0.2, 1.2, 0, 0])
        self.assertEqual(self.execute(left=pose(0.05))["status"], "path_rejected")
        self.env.take_action.assert_not_called()

    def test_faster_interval_checks_midpoint(self):
        def link(side, name, q):
            return from_pose(pose(z=-0.04 if 0.08 < q[3] < 0.10 else 0))

        self.motion.link = link
        path = np.zeros((2, 6))
        path[:, 3] = [0.05, 0.13]
        risk = self.motion.check_prefix("left", pose(), pose(), path)
        self.assertEqual(risk["dip_mm"], 40)

    def test_wrist_overlap_rejects_preview_and_motion_without_moving_either_arm(self):
        self.joints["right"][4] = 1.5
        self.solve("left", [0.05, 0, 0, 0, 0, 0])
        self.solve("right", [0.05, 0, 0, 0, 1.8, 0])
        request = dict(left=pose(0.05), right=pose(0.05), left_grip=0)
        with patch(
            "roz.benchmarks.robodojo.joint.motion.wrist_overlap",
            side_effect=lambda path, q: q[4] > 1.7,
        ):
            preview = self.motion.preview([request], self.state)
            self.assertEqual(
                preview, [dict(status="path_rejected", arm="right", wrist_overlap=True)]
            )
            self.assertIsNone(self.motion.grip)
            report = self.execute(**request)
        self.assertEqual(report, dict(**preview[0], executed=0))
        self.assertEqual(self.log, [])
        self.env.take_action.assert_not_called()

    def test_wrist_midpoint_and_prefix_boundary(self):
        path = np.zeros((CAP + 1, 6))
        path[:, 4] = 1.6
        path[1, 4] = 1.68
        path[-1, 4] = 1.9
        with patch(
            "roz.benchmarks.robodojo.joint.motion.wrist_overlap",
            side_effect=lambda urdf, q: 1.63 < q[4] < 1.65,
        ):
            risk = self.motion.check_prefix("left", pose(), pose(), path)
            self.assertEqual(risk, {"wrist_overlap": True})
            path[1, 4] = 1.6
            self.assertIsNone(self.motion.check_prefix("left", pose(), pose(), path))

    def test_transit_requires_command_and_measurement_on_each_moving_arm(self):
        for s in ARMS:
            self.solve(s, [0, 0, 0, 0.4, 0, 0], [0, 0, 0, 0.8, 0, 0])
        pair = {"left": pose(), "right": pose(), "right_grip": 0}
        actions, report = self.motion.plan(pair, self.state)
        self.assertEqual((report["arm_steps"], report["grip_steps"]), (12, 6))
        self.assertTrue(all(a["right_ee_joint_state"] == [1] for a in actions[:12]))
        self.assertTrue(all(a["right_ee_joint_state"] == [0] for a in actions[12:]))
        self.motion.grip["left"] = 0.8
        self.assertEqual(self.motion.plan(pair, self.state)[1]["arm_steps"], 16)
        self.motion.grip["left"] = 1
        self.motion.fingers = lambda: {"left": [0.044, 0.02], "right": [0.044, 0.044]}
        self.assertEqual(self.motion.plan(pair, self.state)[1]["arm_steps"], 16)
        self.assertEqual(self.motion.plan({"right": pose()}, self.state)[1]["arm_steps"], 12)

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

    def test_turn_drift_stops_both_arms_before_any_grip_change(self):
        self.state["left_ee_joint_state"] = [0.2]
        turn = [0, 0, 0, *np.sqrt([0.5, 0.5]), 0, 0]
        self.solve("left", [0, 0, 0, 0.25, 0, 0])
        self.solve("right", [0.06, 0, 0, 0, 0, 0])

        def readings():
            # 两个路点实测分别偏离 4、8 毫米。第二个路点之后禁止继续转腕。
            return dict(left=pose(0, 0.004 * self.env.take_action.call_count), right=pose())

        self.motion.feedback = readings
        report = self.execute(left=turn, right=pose(0.06), left_grip=1, right_grip=0)
        self.assertEqual(report["status"], "tracking_error")
        self.assertEqual((report["arm"], report["turn_error_mm"]), ("left", 8))
        self.assertEqual((report["executed"], report["jaw_steps_done"]), (2, 0))
        self.assertEqual(self.env.take_action.call_count, len(self.log))
        self.assertEqual(report["grip_commands"], {"left": 0.2, "right": 1})

    def test_turn_check_excludes_open_hands_and_translations(self):
        self.motion.grip = {"left": 0.2, "right": 1}
        turn = [0, 0, 0, *np.sqrt([0.5, 0.5]), 0, 0]
        for side, target in (
            ("right", turn),
            ("left", pose(0.004)),
            ("left", [0.05, *turn[1:]]),
        ):
            with self.subTest(side=side, target=target):
                self.assertFalse(list(self.motion._turning_arms({side: target}, self.state)))

    def test_turn_check_compares_each_waypoint_not_the_final_pose(self):
        self.state["right_ee_joint_state"] = [0.3]
        turn = [0, 0, 0, *np.sqrt([0.5, 0.5]), 0, 0]
        self.solve("right", [0.02, 0, 0, 0.12, 0, 0], [0, 0, 0, 0.24, 0, 0])
        self.motion.feedback = lambda: dict(
            left=pose(),
            right=pose(*self.env.take_action.call_args.args[0]["right_arm_joint_state"][:3]),
        )
        report = self.execute(right=turn)
        self.assertEqual(report["executed"], report["planned"])
        self.assertNotIn("turn_error_mm", report)
        # 位置跟上了，最终朝向仍有误差，原来的终点检查也要保留。
        self.assertEqual(report["status"], "tracking_error")

    def test_preview_has_no_motion_or_first_action_side_effect(self):
        self.solve("left", [0.1, 0, 0, 0, 0, 0])
        self.solve("right", [0, 0, -0.1, 0, 0, 0], [0.1, 0, 0, 0, 0, 0])
        targets = [{"left": pose(0.1), "left_grip": 0}, {"right": pose(0.1)}]
        a, b = self.motion.preview(targets, self.state)
        self.assertEqual(
            a, dict(status="planned", planned=8, arm_steps=2, grip_steps=6, prefix_steps=8)
        )
        self.assertEqual(b["status"], "path_rejected")
        self.assertNotIn("prefix_steps", b)
        self.assertIsNone(self.motion.grip)
        self.assertFalse(hasattr(self.motion, "home"))
        self.assertEqual(self.motion.departure, {})
        self.env.take_action.assert_not_called()
        self.assertEqual(len(self.motion.plan(targets[0], self.state)[0]), a["prefix_steps"])

    def test_preview_shows_prefix_limit_and_excludes_private_plan(self):
        self.solve("left", *[[0, 0, 0, q, 0, 0] for q in (0.4, 0.8, 1.2, 1.6)])
        self.planners["left"].plan_path.return_value["scene"] = "hidden"
        (result,) = self.motion.preview([{"left": pose()}], self.state)
        self.assertGreater(result["planned"], CAP)
        self.assertEqual(result["prefix_steps"], CAP)
        self.assertNotIn("scene", result)
        self.assertNotIn("position", result)
        self.env.take_action.assert_not_called()

    def test_return_only_for_explicit_empty_home_and_non_dipping_detour(self):
        m = self.motion
        m.plan({"hold": 1}, self.state)
        self.joints["left"][0] = 0.15
        first = {s: pose(0.15 if s == "left" else 0) for s in ARMS}
        m._remember_departure(
            {"left": pose(0.15)}, dict(status="complete", jaw_steps_done=0), {"pose": first}
        )
        self.joints["left"][0] = 0.25
        self.state["left_ee_pose"] = pose(0.25)
        self.motion.feedback = lambda: first

        def test_path(start, target):
            mid = [0.14, 0.24, 0, 0, 0, 0] if target[0] == 0 else target
            return dict(status="Success", position=[mid, target])

        planner = self.planners["left"]
        planner.plan_joint.side_effect = test_path
        cmd = {"left": pose(), "right": pose()}
        self.solve("right", [0] * 6)
        self.assertEqual(m.preview([cmd], self.state)[0]["via_departure"], "left")
        self.assertFalse(self.env.take_action.called)
        info = self.execute(**cmd)
        self.assertEqual(info["status"], "partial")
        self.assertEqual(info["via_departure"], "left")
        self.assertTrue(all(not any(s["action"]["right_arm_joint_state"]) for s in self.log))
        self.assertTrue(all(s["action"]["left_ee_joint_state"] == [1] for s in self.log))
        self.assertEqual(m.plan({**cmd, "left_grip": 1}, self.state)[1]["status"], "path_rejected")
        self.assertEqual(
            m.plan({**cmd, "right": pose(0.2)}, self.state)[1]["status"], "path_rejected"
        )
        with patch.object(
            m, "fingers", return_value={"left": [0.044, 0.044], "right": [0.01, 0.01]}
        ):
            self.assertEqual(m.plan(cmd, self.state)[1]["status"], "path_rejected")
        with patch.object(m, "check_prefix", return_value=dict(dip_mm=45, detour_mm=240)):
            planner.plan_joint.reset_mock()
            self.assertEqual(m.plan(cmd, self.state)[1]["status"], "path_rejected")
            self.assertEqual(planner.plan_joint.call_count, 1)

    def test_departure_cannot_be_learned_after_closing(self):
        m = self.motion
        m.plan({"hold": 1}, self.state)
        m._remember_departure({"left_grip": 0}, dict(status="complete", jaw_steps_done=1), {})
        m._remember_departure({"left": pose()}, dict(status="complete", jaw_steps_done=0), {})
        self.assertEqual(m.departure, {})
