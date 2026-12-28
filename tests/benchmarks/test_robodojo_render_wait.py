"""用模拟客户端验证相机同步与动作等待，不启动 GPU 或在线模型。"""

import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from roz.benchmarks.robodojo.joint import deploy
from roz.benchmarks.robodojo.joint.base import verify_capture


class RenderWait(unittest.TestCase):
    def setUp(self):
        self.settings = {
            "/UJITSO/enabled": False,
            "/rtx-transient/hydra/geometrystreaming/active": False,
            "/rtx/hydra/materialSyncLoads": True,
            "/rtx/materialDb/syncLoads": True,
            "/omni.kit.plugin/syncUsdLoads": True,
            "/app/renderer/waitIdle": True,
            "/app/hydraEngine/waitIdle": True,
        }

    def test_reject_missing_or_changed_settings(self):
        verify_capture(self.settings)
        for key, value in self.settings.items():
            for wrong in (not value, None):
                with self.subTest(key=key, value=wrong):
                    settings = dict(self.settings)
                    settings[key] = wrong
                    with self.assertRaisesRegex(RuntimeError, key):
                        verify_capture(settings)

    def exercise(self, commands):
        env = Mock(step_lim=600)
        env.is_episode_end.return_value = False
        env.get_obs.return_value = dict(state={}, vision={})
        client = Mock()
        motion = Mock()
        motion.preview.return_value = [{"status": "plan_rejected"}]
        motion.feedback.return_value = {}
        motion.execute.side_effect = [dict(executed=0), dict(executed=1)]
        commands = iter(commands)

        def call(func_name, **kwargs):
            if func_name == "get_action":
                cmd = next(commands)
                if isinstance(cmd, Exception):
                    raise cmd
                return cmd

        client.call.side_effect = call
        carb = SimpleNamespace(settings=SimpleNamespace(get_settings=lambda: self.settings))
        self.env, self.client, self.motion = env, client, motion
        with (
            tempfile.TemporaryDirectory() as d,
            patch.dict(os.environ, ROZ_DOJO_EPISODE_DIR=d),
            patch.dict(sys.modules, carb=carb),
            patch.object(deploy, "Motion", return_value=motion),
            patch.object(deploy, "calibration", return_value={}),
            patch.object(deploy, "public_observation", side_effect=lambda x: x),
        ):
            deploy._run(env, client)

    def test_capture_only_after_motion(self):
        self.exercise([{"hold": 1}, {"hold": 1}, {"finish": True}])
        self.assertEqual(self.env.get_obs.call_count, 2)
        self.env.render.assert_not_called()
        self.assertEqual(self.motion.execute.call_count, 2)
        self.assertEqual(
            [c.kwargs["func_name"] for c in self.client.call.call_args_list],
            ["reset"] + ["update_obs", "get_action"] * 3 + ["trial_end"],
        )

    def test_timeout_propagates_without_retry(self):
        with self.assertRaisesRegex(TimeoutError, "deadline"):
            self.exercise([TimeoutError("deadline")])
        self.env.render.assert_not_called()
        self.motion.execute.assert_not_called()
        self.assertEqual(self.client.call.call_count, 3)

    def test_preview_does_not_capture_again_or_send_a_control_step(self):
        query = {"preview": [{"left": [0, 0, 0, 1, 0, 0, 0]}]}
        self.exercise([query, query, {"hold": 1}, {"hold": 1}, {"finish": True}])
        self.assertEqual(self.env.get_obs.call_count, 2)
        self.assertEqual(self.motion.execute.call_count, 2)
        self.assertEqual(self.motion.preview.call_count, 2)
        self.assertEqual(
            [
                c.kwargs["obs"]
                for c in self.client.call.call_args_list
                if c.kwargs["func_name"] == "update_preview"
            ],
            [[{"status": "plan_rejected"}]] * 2,
        )
