"""在独立环境测试，不启动 Isaac 或模型服务。"""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import Mock, patch

import numpy as np
from cap_harness.contracts import Observation, Pose
from episode import Witness, policy
from roz.benchmarks.behavior.bridge import Bridge, CAMERAS, pixels, command
from roz.benchmarks.behavior.backend import (
    Adapter,
    SingleEnv,
    configure_controllers,
)
from roz.benchmarks.behavior.planner import ArmPlanner
from roz.robots.r1_pro import base_velocity, controller_command
from protocol import plan, compare, TASKS
from run import arguments


class Tests(unittest.TestCase):
    def test_load_compares_physics_and_skips_only_derived_bounds(self):
        import torch
        from roz.benchmarks.behavior.checkpoint import _physical_state

        class Sim:
            @staticmethod
            def deserialize(data):
                body = dict(joints=data[:2], non_kin={"AABB": {"aabb": data[2:]}})
                return {0: dict(registry={"object_registry": {"body": body}})}, data.numel()

            @staticmethod
            def serialize(tree):
                body = tree[0]["registry"]["object_registry"]["body"]
                return torch.cat((body["joints"], body["non_kin"]["AABB"]["aabb"]))

        original = torch.arange(8.0)
        packed = _physical_state(Sim(), original)
        self.assertEqual(original.tolist(), list(range(8)))
        updated = original.clone()
        updated[2:] += 1
        self.assertTrue(torch.equal(packed, _physical_state(Sim(), updated)))
        updated[0] += 1
        self.assertFalse(torch.equal(packed, _physical_state(Sim(), updated)))

    def test_arm_planner_uses_local_joints_and_no_object_state(self):
        import torch

        joints = torch.tensor([8.0, 9.0, 2.5, 0.1, 0.4])
        planner = object.__new__(ArmPlanner)
        planner._adapter = Obj(
            robot=Obj(get_joint_positions=lambda: joints),
            layout=Obj(base=np.array([0, 1, 2])),
        )
        self.assertEqual(planner._plan_exclusions(None, None), [])
        self.assertEqual(planner._held_objects(), [])
        self.assertIsNone(planner._attached_object("left"))
        with self.assertRaises(RuntimeError):
            planner.plan_base()
        torch.testing.assert_close(
            planner._initial_joints(), torch.tensor([0.0, 0.0, 0.0, 0.1, 0.4])
        )
        self.assertEqual(joints[:3].tolist(), [8.0, 9.0, 2.5])

    def test_physical_position_commands(self):
        config = {"robots": [dict(action_normalize=False, controller_config={"base": {}})]}
        configure_controllers(config)
        robot = config["robots"][0]
        self.assertEqual(robot["grasping_mode"], "physical")
        self.assertEqual(robot["controller_config"]["base"]["motor_type"], "velocity")
        self.assertIsNone(robot["controller_config"]["base"]["command_input_limits"])
        for side in ("left", "right"):
            name = f"gripper_{side}"
            cfg = robot["controller_config"][name]
            self.assertEqual(cfg["name"], "MultiFingerGripperController")
            self.assertEqual(cfg["mode"], "smooth")
            self.assertIsNone(cfg["command_input_limits"])
            for width in (0.0, 0.017, 0.04):
                q = np.array([width, width])
                np.testing.assert_allclose(controller_command(name, q), [width])
        q = np.arange(7)
        np.testing.assert_array_equal(controller_command("arm_left", q), q)

    def test_body_velocity_integrates_only_sent_commands(self):
        start = np.array([0, 0, np.pi / 2])
        goal = np.array([0, 0.02, -1.5 * np.pi + 0.01])
        v, first = base_velocity(start, goal, 1 / 30)
        np.testing.assert_allclose(v, [0.6, 0, 0.3], atol=1e-10)
        v, limited = base_velocity(first, first + [0.3, 0.4, -0.1], 1 / 30)
        self.assertAlmostEqual(np.linalg.norm(v[:2]), 0.75)
        self.assertAlmostEqual(v[2], -1)
        np.testing.assert_allclose(limited - first, [0.015, 0.02, -1 / 30])
        v, held = base_velocity(limited, limited, 1 / 30)
        np.testing.assert_array_equal(v, np.zeros(3))
        np.testing.assert_array_equal(held, limited)

    def test_formal_prefix(self):
        from contextlib import redirect_stderr
        from io import StringIO

        self.assertEqual(arguments(["formal", "--max-cases", "2"]).max_cases, 2)
        self.assertIsNone(arguments(["formal"]).max_cases)
        with redirect_stderr(StringIO()):
            for args in (
                ["dev", "--max-cases", "1"],
                ["formal", "--max-cases", "0"],
                ["formal", "--max-cases", "-1"],
                ["formal", "--task", next(iter(TASKS))],
            ):
                self.assertRaises(SystemExit, arguments, args)

    def test_observe_before_action(self):
        bridge = Bridge(None, Obj(error=None), None)
        for op, code in [('{"base":[1,0,0]}', "OBSERVE_FIRST"), ('{"hidden":1}', "ACCESS_DENIED")]:
            reply, data = bridge.handle("robot", dict(program=op, goal="测试"))
            self.assertFalse(reply["success"])
            self.assertEqual(data["code"], code)
            self.assertEqual(bridge.calls, 0)

    def test_gripper_hold_matches_skill(self):
        from cap_harness.behavior.adapter import GRIPPER_STEPS
        from roz.benchmarks.behavior.adapter import PROFILE

        self.assertIn(f"{GRIPPER_STEPS} 个控制步", PROFILE.skill)

    def test_arm_motion_keeps_gripper_target_and_measured_start(self):
        state = Obj(gripper_positions={"primary": 0.76, "secondary": 0.88})
        targets = {"primary": 1.0, "secondary": 0.0}
        robot = Mock(_q_target=targets)
        robot.get_robot_state.return_value = state
        robot._require_codec.return_value.gripper_position.side_effect = lambda q, arm: q[arm]
        robot.commanded_opening.side_effect = lambda arm: Adapter.commanded_opening(robot, arm)
        plan = robot.planner.return_value.plan_to_pose
        plan.return_value = Obj(ok=True, trajectory=object())
        for key, arm in (("right", "secondary"), ("left", "primary")):
            command(robot, key, [0, 0, 0, 1, 0, 0, 0])()
            self.assertIs(plan.call_args.args[0], state)
            self.assertEqual(plan.call_args.kwargs, dict(arm=arm, gripper_position=targets[arm]))
            robot.execute_trajectory.assert_called_with(plan.return_value.trajectory)
        self.assertEqual(state.gripper_positions, {"primary": 0.76, "secondary": 0.88})
        robot._q_target = None
        with self.assertRaisesRegex(RuntimeError, "初始化"):
            robot.commanded_opening("primary")

    def test_single_env(self):
        task = Obj(object_scopes=[{"x": 1}])
        native = Obj(
            num_envs=1,
            robots=[["robot"]],
            task=task,
            reset=lambda: ([{"rgb": 2}], {}),
            step=lambda x: ([x], [0], [False], [True], [{}]),
        )
        one = SingleEnv(native)
        self.assertEqual(one.task.object_scope, {"x": 1})
        self.assertEqual(one.robots, ["robot"])
        self.assertEqual(one.reset()[0], {"rgb": 2})
        self.assertEqual(one.step(3), (3, 0, False, True, {}))
        native.num_envs = 2
        self.assertRaises(ValueError, SingleEnv, native)

    def test_two_tasks(self):
        cases = plan()["cases"]
        self.assertEqual(len(cases), 50)
        self.assertEqual(
            {(c["task"], c["seed"]) for c in cases}, {(t, s) for t in TASKS for s in range(1, 26)}
        )
        rows = [dict(case=c, success=c["seed"] <= 16, status="completed") for c in cases]
        self.assertEqual(
            compare(rows)["overall"],
            dict(roz_pct=64, completed=50, wins=32),
        )
        self.assertNotIn("overall", compare(rows[:-1]))
        self.assertRaises(ValueError, compare, rows + rows[:1])
        rows[0]["case"]["seed"] = 26
        self.assertRaises(ValueError, compare, rows)

    def test_pixels(self):
        pose = Pose(np.array([1.0, 0.0, 0.0]), np.array([1.0, 0.0, 0.0, 0.0]), "odom")
        cam = Obj(depth_m=np.array([[0.0, 2.0]]), intrinsics=np.eye(3), camera_pose=pose)
        result = pixels(cam, np.array([[0, 0], [1, 0]]))
        self.assertTrue(np.isnan(result[0]).all())
        np.testing.assert_allclose(result[1], [3, 0, 2])

    def test_commands(self):
        for key, x in [("left", [0] * 7), ("right", True), ("base", [0, 0, np.nan]), ("reward", 0)]:
            self.assertRaises(ValueError, command, None, key, x)

    def test_latch(self):
        grasp = False
        z = 0.0
        obj = Obj(get_position_orientation=lambda: ([0, 0, z], None))
        robot = Obj(arm_names=["left"], is_grasping=lambda **kw: grasp)
        w = Witness(
            "a", Obj(robots=[robot], task=Obj(object_scope={"target": obj})), target_scope="target"
        )
        for grasp, z, expected in [
            (True, 0.004, False),
            (False, 0.009, False),
            (True, 0.005, True),
            (False, 0, True),
        ]:
            w.after_step(None, Obj(ok=True))
            self.assertIs(w.success, expected)
        self.assertEqual(w.success_step, 3)


class InformationBoundaryTests(unittest.TestCase):
    def test_native_reward_and_done_do_not_finish_the_policy(self):
        # 只换宿主判定，保持传感器和请求一致。两次动作都必须执行。
        observer = Mock()
        adapter = Adapter(run_observer=observer)
        adapter._env = Mock()
        adapter._layout = Obj()
        adapter._codec = Obj(apply_action=lambda q, action: q)
        adapter._q_target = np.zeros(28)
        adapter._native_action = lambda: np.zeros(3)
        adapter.get_observation = Mock(return_value=Mock(spec=Observation))
        for success in (False, True):
            adapter._env.step.return_value = ({}, float(success), success, False, {"win": success})
            result = adapter.step(Obj(embodiment="behavior", arms={}))
            self.assertTrue(result.ok)
            self.assertIsNone(result.reward)
            self.assertFalse(result.terminated)
            self.assertNotIn("native_info", result.diagnostics)
            self.assertEqual(observer.after_step.call_args.args[1].reward, float(success))
        self.assertEqual(adapter._env.step.call_count, 2)
        self.assertIsNone(adapter.success_observed_step)

    def test_scene_metadata_and_witness_do_not_change_model_io(self):
        """把隐藏字段换成标记串，检查任务、工具、预算、图像和报错是否完全相同。"""
        import torch
        from episode import MODEL

        def run(secret, success):
            pose = Pose(np.zeros(3), np.array([1.0, 0, 0, 0]), "odom")
            arms = ("primary", "secondary")
            state = Obj(
                end_effector_poses=dict.fromkeys(arms, pose),
                gripper_positions=dict.fromkeys(arms, 0.5),
            )
            frame = Obj(rgb=np.zeros((4, 4, 3), dtype=np.uint8))
            meta = Obj(language="pick up the cup", target_scope=secret, support_prompt=secret)
            obs = Obj(cameras=dict.fromkeys(CAMERAS, frame), robot_state=state, task_context=meta)
            observer = Obj(error=None, count=0, witness=Obj(success=success))
            robot = Obj(
                metadata=meta,
                robot=Obj(get_joint_positions=lambda: torch.zeros(4)),
                layout=Obj(trunk=np.arange(4)),
                get_base_pose=lambda: (0, 0, 0),
                get_observation=lambda: obs,
                navigate_to_pose=Mock(
                    return_value=Obj(
                        ok=False,
                        error=Obj(message=secret + " token=fixture-only-value", details={}),
                    )
                ),
            )
            with TemporaryDirectory() as folder, patch.dict(os.environ, XDG_RUNTIME_DIR=folder):
                with patch("episode.ProductClient") as client:
                    summary = dict(
                        status="completed",
                        error=None,
                        protocol_violation=None,
                        model=MODEL["model"],
                        reasoning_effort=MODEL["model_reasoning_effort"],
                        visible_messages=["Bearer fixture-only-value"],
                    )
                    replies = []

                    def invoke(prompt, instructions, tools, handle, **kwargs):
                        for name, payload in (
                            ("observe", {}),
                            ("tool", {"base": [1, 0, 0]}),
                            ("finish", {}),
                        ):
                            response, _ = handle("robot", dict(command=name, payload=payload))
                            replies.append(response)
                        return summary

                    client.return_value.run.side_effect = invoke
                    with patch(
                        "episode.capture", return_value=(0, 6000, {"physics": secret})
                    ) as save:
                        policy(Bridge(robot, observer, Path(folder)), dict(task=secret, seed=3))
                    save.assert_called_once()
                    self.assertNotIn(secret, (Path(folder) / "policy-events.jsonl").read_text())
                    call = client.return_value.run.call_args
                    prompt, instructions, tools, _ = call.args
                    self.assertEqual(prompt, meta.language)
                    self.assertTrue(replies[0]["success"])
                    # 调用成功返回了状态，运动本身被拒绝。
                    self.assertFalse(json.loads(replies[1]["contentItems"][0]["text"])["accepted"])
                    self.assertTrue(replies[2]["success"])
                    robot.navigate_to_pose.assert_called_once_with(1, 0, 0)
                    diagnostic = (Path(folder) / "motion_errors.jsonl").read_text()
                    self.assertIn(secret, diagnostic)
                    self.assertNotIn("fixture-only-value", diagnostic)
                    self.assertNotIn(
                        "fixture-only-value", (Path(folder) / "policy.json").read_text()
                    )
                    return prompt, instructions, tools, call.kwargs, replies

        first = run("HIDDEN_TARGET_1", False)
        second = run("HIDDEN_TARGET_2", True)
        self.assertEqual(first, second)
        self.assertNotIn("HIDDEN_TARGET", str(first))


if __name__ == "__main__":
    unittest.main()
