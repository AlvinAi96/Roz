"""核对视觉输入、转换以及分段预算。桩模型不给出真实策略成绩。"""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from scipy.spatial.transform import Rotation

from roz.runtime.budget import BudgetExceeded
from roz.tools.action.single.vla import run_vla
from roz.tools.action.single.vla_action import absolute_pose
from roz.tools.action.single.vla_protocol import (
    action_rows,
    decode_image,
    encode_image,
    proprioception,
)


class VLAProtocolTests(unittest.TestCase):
    def test_policy_inputs_preserve_rgb_and_signed_axis_angle(self):
        rgb = np.zeros((256, 256, 3), "uint8")
        rgb[10, 0] = [12, 45, 190]
        model_input = decode_image(encode_image(rgb))
        np.testing.assert_array_equal(model_input[0, 10, 255], [12, 45, 190])
        result = proprioception(
            dict(
                eef=[1, 0, 0],
                eef_quaternion_wxyz=[-0.5, 0.5**0.5, 0.5, 0],
                gripper_qpos=[0.01, -0.01],
            )
        )
        np.testing.assert_allclose(np.linalg.norm(result[3:6]), 4 * np.pi / 3)
        self.assertEqual(result[6:], [0.01, -0.01])
        with self.assertRaises(ValueError):
            action_rows([[0, 0, 0, 0, 0, 0, float("nan")]])

    def test_world_increment_rotates_on_left_and_handles_rotated_base(self):
        base = Rotation.from_euler("z", 90, degrees=True).as_matrix()
        gripper = Rotation.from_euler("x", 35, degrees=True).as_matrix()
        config = dict(
            input_min=-1,
            input_max=1,
            output_min=[-0.05] * 3 + [-0.5] * 3,
            output_max=[0.05] * 3 + [0.5] * 3,
        )
        result = absolute_pose(
            [1, 0, 0, 0, 0, 0.4, -1],
            np.array([1, 0, 0]),
            gripper,
            np.array([0.5, 0, 0]),
            base,
            config,
        )
        np.testing.assert_allclose(result["position"], [0, -0.55, 0], atol=1e-9)
        w, x, y, z = result["quaternion_wxyz"]
        np.testing.assert_allclose(
            Rotation.from_quat([x, y, z, w]).as_matrix(),
            base.T @ Rotation.from_rotvec([0, 0, 0.2]).as_matrix() @ gripper,
        )


class VLACutoffTests(unittest.TestCase):
    def setUp(self):
        self.steps = 0
        self.cancel_after = None
        self.session = SimpleNamespace(
            vla_socket="/tmp/fixture",
            active="vla",
            backend=SimpleNamespace(name="libero-fixture"),
            event=Mock(return_value={"id": 99}),
            budget=lambda: {},
            healthy=True,
            sealed=False,
            actions_confirmed=0,
            observe=lambda: {"obs_id": "latest"},
        )
        self.session.guard = self.guard
        self.session._step = self.step

    def guard(self, steps):
        if self.steps == self.cancel_after:
            raise BudgetExceeded("停止")

    def step(self, action):
        self.steps += 1
        self.session.actions_confirmed = self.steps

    def run_segment(self, maximum):
        with (
            patch("roz.tools.action.single.vla.check_step_limit", return_value={}),
            patch(
                "roz.tools.action.single.vla.infer", return_value=(88, [[0] * 7] * 5)
            ) as inference,
            patch(
                "roz.tools.action.single.vla.convert", return_value=dict(action=[0] * 7)
            ) as conversion,
        ):
            result = run_vla(self.session, "pick up the can", maximum)
            self.assertEqual(inference.call_count, 1)
            self.assertEqual(conversion.call_count, self.steps)
        return result

    def test_truncates_and_discards_unexecuted_actions(self):
        result = self.run_segment(3)
        self.assertEqual(result["actual_steps"], 3)
        self.assertEqual(result["obs_id"], "latest")

    def test_cancel_after_first_action(self):
        self.cancel_after = 1
        result = self.run_segment(3)
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["actual_steps"], 1)
