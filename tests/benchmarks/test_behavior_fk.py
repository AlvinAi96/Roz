"""只提供关节、相机和伺服指令，检查不能读取缺失的场景对象和世界坐标。"""

import os
from pathlib import Path
from types import SimpleNamespace
import unittest


@unittest.skipUnless(os.environ.get("ROZ_TEST_BEHAVIOR") == "1", "opt-in R1 Pro hardware")
class LocalFrameTests(unittest.TestCase):
    def test_velocity_action_does_not_read_virtual_pose(self):
        import sys
        from unittest.mock import Mock, patch
        import numpy as np
        # 在替换模块表前加载 torch，避免退出补丁时卸掉它并重复初始化原生扩展。
        import torch
        from roz.benchmarks.behavior.backend import Adapter

        xyz = np.array([0, 1, 5])
        robot = SimpleNamespace(
            controllers={"base": ("drive", 0)},
            action_dim=3,
            get_joint_positions=Mock(side_effect=AssertionError("底盘不允许读仿真坐标")),
        )
        view = SimpleNamespace(
            get_dof_idx=lambda group: xyz,
            reverse_preprocess_command=lambda group, value: value,
        )
        modules = {
            "omnigibson": SimpleNamespace(sim=SimpleNamespace(device="cpu")),
            "omnigibson.controllers.controller_view": SimpleNamespace(ControllerView=view),
        }
        obj = Adapter.__new__(Adapter)
        obj._env = SimpleNamespace(robots=[robot])
        obj.control_period_s = 1 / 30
        obj._layout = SimpleNamespace(base=np.arange(6), base_xy_yaw=xyz)
        with patch.dict(sys.modules, modules):
            for origin in (np.zeros(6), np.arange(6) + 50.0):
                obj._q_target = origin.copy()
                obj._raw_step_settle(0, 0)
                initial = obj._native_action()
                self.assertIsInstance(initial, torch.Tensor)
                np.testing.assert_array_equal(initial, np.zeros(3))
                obj._q_target[xyz] = [0.01, 0, 0.05]
                np.testing.assert_allclose(obj._native_action(), [0.3, 0, 1])
                np.testing.assert_allclose(obj.base_pose_odom(), [0.01, 0, 1 / 30])
                np.testing.assert_array_equal(obj._native_action(), np.zeros(3))
        robot.get_joint_positions.assert_not_called()

    def camera_adapter(self):
        import numpy as np
        from roz.benchmarks.behavior.backend import Adapter, CAMERA_LINKS
        from cap_harness.behavior.codec import BehaviorActionCodec

        obj = Adapter.__new__(Adapter)
        q = np.zeros(28)
        sides = {"left": np.arange(10, 17), "right": np.arange(17, 24)}
        obj._layout = SimpleNamespace(
            arms=sides, trunk=np.arange(6, 10), base=np.arange(6), base_xy_yaw=np.array([0, 1, 5])
        )
        obj._codec = SimpleNamespace(
            native_arm=BehaviorActionCodec.native_arm, gripper_position=lambda q, arm: 0.5
        )
        obj._elapsed_steps = 0
        obj.control_period_s = 1 / 30
        obj._q_target = np.zeros(28)
        obj._q_target[:2] = [15, -8]
        robot = SimpleNamespace(
            name="test",
            get_joint_positions=lambda: q,
            get_joint_velocities=lambda: np.zeros_like(q),
            arm_joint_names={s: [f"j{i}" for i in range(7)] for s in sides},
        )
        obj._env = SimpleNamespace(robots=[robot])
        obj._sensor_names = {k: k for k in CAMERA_LINKS}
        obj._intrinsics = {k: np.eye(3) for k in CAMERA_LINKS}
        frame = {"rgb": np.zeros((4, 4, 3), dtype=np.uint8), "depth_linear": np.ones((4, 4))}
        obj._raw_observation = {"test": {k: frame for k in CAMERA_LINKS}}
        obj._raw_step_settle(0, 0)
        obj._capture_frames()
        self.assertTrue(Path(obj._urdf).is_file())
        return obj, q, frame

    def test_no_simulator_pose_or_map(self):
        import numpy as np
        from roz.benchmarks.behavior.backend import CAMERA_LINKS

        obj, q, _ = self.camera_adapter()
        np.testing.assert_allclose(obj.base_pose_odom(), [0, 0, 0], atol=1e-8)

        def poses():
            tips = obj.get_robot_state().end_effector_poses
            return np.array(
                [s.position for s in tips.values()]
                + [obj._camera_observation(k).camera_pose.position for k in CAMERA_LINKS]
            )

        initial = poses()
        # 故意污染仿真底盘的绝对坐标，对相机、末端与里程估计应无影响。
        q[:6] = np.arange(6) + 101
        np.testing.assert_allclose(poses(), initial)
        obj._q_target[0] += 0.2
        np.testing.assert_allclose(poses(), initial + [0.2, 0, 0], atol=1e-6)
        q[10] += 0.3
        self.assertGreater(np.max(abs(poses() - initial - [0.2, 0, 0])), 1e-4)

    def test_pixel_queries_follow_depth_and_odometry(self):
        import numpy as np
        from roz.benchmarks.behavior.bridge import CAMERAS, measure

        obj, q, frame = self.camera_adapter()
        points = [[i, 0, 0] for i in range(len(CAMERAS))]

        def query():
            cameras = {name: obj._camera_observation(name) for name in CAMERAS}
            return measure(SimpleNamespace(cameras=cameras), "pixels", points)["xyz"]

        # 三路相机共用一张测试深度图，内参为单位阵，像素 (0, 0) 落在光轴上。
        initial = np.array(query())
        q[:6] = np.arange(6) + 101
        np.testing.assert_allclose(query(), initial)
        frame["seg_instance"] = np.full((4, 4), 37)
        np.testing.assert_allclose(query(), initial)
        obj._q_target[0] += 0.2
        translated = np.array(query())
        np.testing.assert_allclose(translated, initial + [0.2, 0, 0], atol=1e-4)

        frame["depth_linear"][0, 0] = 2
        along_ray = np.linalg.norm(np.array(query()) - translated, axis=1)
        np.testing.assert_allclose(along_ray, 1, atol=2e-4)
        frame["depth_linear"][0, 0] = 0
        self.assertEqual(query(), [None] * len(CAMERAS))
