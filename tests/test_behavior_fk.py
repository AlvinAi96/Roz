"""只提供关节、相机和伺服指令，检查不能读取缺失的场景对象和世界坐标。"""

import os
from pathlib import Path
from types import SimpleNamespace
import unittest


@unittest.skipUnless(os.environ.get("ROZ_TEST_BEHAVIOR") == "1", "opt-in R1 Pro hardware")
class LocalFrameTests(unittest.TestCase):
    def test_no_simulator_pose_or_map(self):
        import numpy as np
        from behavior.single_env import Adapter, CAMERA_LINKS
        from cap_harness.behavior.codec import BehaviorActionCodec

        obj = Adapter.__new__(Adapter)
        q = np.zeros(28)
        sides = {"left": np.arange(10, 17), "right": np.arange(17, 24)}
        obj._layout = SimpleNamespace(
            arms=sides, trunk=np.arange(6, 10), base_xy_yaw=np.array([0, 1, 5])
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
        obj._capture_frames()
        self.assertTrue(Path(obj._urdf).is_file())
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
