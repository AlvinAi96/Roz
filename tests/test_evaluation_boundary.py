import unittest

from roz.eval.plan import evaluation_access
from roz_dual.backend import RobotPort, score_final


class SensorBoundaryTests(unittest.TestCase):
    def test_benchmark_defaults_and_rejection(self):
        spec = {"cases": [{"backend": "libero_pro"}]}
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
