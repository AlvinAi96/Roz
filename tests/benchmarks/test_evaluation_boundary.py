import unittest

from roz.eval.plan import evaluation_access
from roz.benchmarks.robotwin.backend import RobotPort, score_final


class SensorBoundaryTests(unittest.TestCase):
    def test_benchmark_defaults_and_rejection(self):
        spec = {"cases": [{"backend": "libero"}]}
        access = evaluation_access(spec)
        self.assertFalse(access.privileged or access.task_prior or access.trusted_code)
        for key in ("privileged", "task_prior"):
            with self.assertRaises(ValueError):
                evaluation_access(dict(spec, information_access={key: True}))

    def test_only_score_after_closing(self):
        class Env:
            step_lim = 2
            take_action_cnt = 0
            checks = 0

            def check_success(self):
                self.checks += 1
                return self.take_action_cnt == 1

            def take_action(self, action, action_type):
                self.take_action_cnt += 1
                if self.check_success():
                    raise AssertionError("提前停机")
                if action == "error":
                    raise RuntimeError

        port = RobotPort.__new__(RobotPort)
        env = port._env = Env()
        self.assertFalse(port.submit("move"))
        with self.assertRaises(ValueError):
            score_final(env, None)
        self.assertEqual(env.checks, 0)
        self.assertTrue(port.submit("move"))
        self.assertEqual(score_final(env, "step_limit"), "FAIL")
        self.assertEqual(env.checks, 1)
        env.take_action_cnt = 0
        with self.assertRaises(RuntimeError):
            port.submit("error")
        self.assertEqual(env.checks, 1)
        self.assertEqual(score_final(env, "model_finish"), "PASS")

    def test_benchmark_cannot_bypass_filter_by_label(self):
        with self.assertRaises(ValueError):
            evaluation_access(
                {
                    "cases": [{"backend": "libero-tomato"}],
                    "policy": {"kind": "scripted_reference"},
                    "information_access": {"privileged": True},
                }
            )

    def test_transient_contact_is_only_seen_by_judge(self):
        class click_bell:
            take_action_cnt = 0
            step_lim = 3
            stage_success_tag = False

            def check_success(self):
                self.stage_success_tag |= self.touched
                return self.stage_success_tag

            def take_action(self, action, action_type):
                self.take_action_cnt += 1
                # 模拟同一动作内按下再松开，判定不得截断动作。
                # 裁判读取共享的物理传感器。
                self.sensor[0] = True
                if self.check_success():
                    raise AssertionError("判分改变了动作")
                self.sensor[0] = False

            @property
            def touched(self):
                return self.sensor[0]

        port = RobotPort.__new__(RobotPort)
        env = port._env = click_bell()
        env.sensor = [False]
        self.assertFalse(port.submit("press"))
        self.assertFalse(env.stage_success_tag)
        self.assertEqual(score_final(env, "model_finish"), "PASS")

    def test_no_fixed_table_or_single_ray(self):
        import sys
        from pathlib import Path
        from unittest.mock import patch
        import numpy as np
        from roz.benchmarks.robotwin.kinematics import AlohaArm

        self.assertTrue(AlohaArm.in_workspace([0, 0, 0.61]))
        root = Path(__file__).resolve().parents[2] / "scripts/robodojo"
        with patch.object(sys, "path", [str(root), *sys.path]):
            from roz.benchmarks.robodojo.joint.geometry import locate
            from roz.benchmarks.robodojo.joint.planner import INTERFACE
            from roz.runtime.policy import Policy

            instructions = Policy(INTERFACE, None, root).instructions
        for prior in ("0.765", "0.773", "桌面z"):
            self.assertNotIn(prior, instructions)
        cal = {"cam_head": [np.diag([200, 200, 1]), np.eye(4)]}
        with self.assertRaises(ValueError):
            locate(cal, [[0, 120, 140], 0.765])

    def test_dojo_does_not_call_online_grader(self):
        import sys
        from pathlib import Path
        from unittest.mock import patch
        from types import SimpleNamespace

        root = Path(__file__).resolve().parents[2] / "scripts/robodojo"
        with patch.object(sys, "path", [str(root), *sys.path]):
            from roz.benchmarks.robodojo.joint import deploy

        def native():
            raise AssertionError("读取了原生奖励")

        env = SimpleNamespace(num_envs=1, take_action_cnt=[0], step_lim=2, is_episode_end=native)

        def episode(host, client):
            for step in range(3):
                host.take_action_cnt[0] = step
                self.assertEqual(host.is_episode_end(), step == 2)

        with patch.object(deploy, "_run", new=episode):
            deploy.eval_one_episode(env, None)
        self.assertIs(env.is_episode_end, native)

    def test_fk_robot_only_and_missing_encoder(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import numpy as np
        from roz.functions.kinematics.hardware_fk import fk

        with TemporaryDirectory() as d:
            path = Path(d) / "test.urdf"
            path.write_text("""<robot>
                <joint name="j" type="revolute"><parent link="base"/><child link="arm"/>
                <axis xyz="0 0 1"/></joint>
                <joint name="camera" type="fixed"><parent link="arm"/><child link="cam"/>
                <origin xyz="1 0 0"/></joint></robot>""")
            result = fk(path, "base", "cam", {"j": np.pi / 2})
            np.testing.assert_allclose(result[:3, 3], [0, 1, 0], atol=1e-7)
            with self.assertRaises(KeyError):
                fk(path, "base", "cam", {})
