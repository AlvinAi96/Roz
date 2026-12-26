# 显式开启对照权限。默认权限的拒绝路径见 tests/agent/test_access.py。
import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime


@unittest.skipUnless(os.environ.get("ROZ_TEST_ROBOSUITE") == "1", "opt-in native simulation")
class NativeMotionTests(unittest.TestCase):
    def test_ik_collision_plan_track_and_checkpoint_replay(self):
        import numpy as np

        from roz.envs.robosuite import RobosuiteManipulation

        b = RobosuiteManipulation(1, 500, controller="JOINT_POSITION")
        try:
            with tempfile.TemporaryDirectory() as folder:
                r = Runtime(
                    Path(folder) / "run",
                    b,
                    Limits(500, 3, 120, 50),
                    access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
                )
                initial = b.snapshot()
                obs = b.observe()
                target = [obs["eef"][0] + 0.02, obs["eef"][1], obs["eef"][2] + 0.025]
                self.assertEqual(r.tool("check_collision", {})["status"], "PASS")
                ik = r.tool("solve_ik", {"position": target})
                self.assertEqual(ik["status"], "PASS", ik)
                plan = r.tool("plan_joint_path", {"joints": ik["joints"]})
                self.assertEqual(plan["status"], "PASS", plan)
                # Planning must preserve the complete integration/controller/RNG state.
                self.assertEqual(initial, b.snapshot())
                self.assertEqual(r.actions, 0)
                collision_model = b.kinematic_model()
                rng = np.random.default_rng(7)
                colliding = None
                for _ in range(100):
                    q = rng.uniform(collision_model.limits[:, 0], collision_model.limits[:, 1])
                    if collision_model.collisions(q):
                        colliding = q.tolist()
                        break
                self.assertIsNotNone(colliding, "test must exercise a real colliding configuration")
                rejected = r.tool("plan_joint_path", {"joints": colliding})
                self.assertEqual(rejected["status"], "FAIL")
                self.assertTrue(rejected["contacts"])
                self.assertEqual(initial, b.snapshot())
                checkpoint = r.checkpoint()["checkpoint"]
                result = r.tool(
                    "execute_joint_path", {"plan_id": plan["plan_id"], "max_steps": 100}
                )
                self.assertEqual(result["status"], "PASS", result)
                np.testing.assert_allclose(b.observe()["eef"], target, atol=0.008)
                self.assertEqual(r.actions, result["actual_steps"])
                self.assertEqual(r.check({"kind": "trajectory_complete"})["status"], "PASS")
                self.assertEqual(
                    r.tool("execute_joint_path", {"plan_id": plan["plan_id"]})["status"], "UNKNOWN"
                )
                used = r.actions
                r.restore(checkpoint, "native joint-controller replay test")
                self.assertEqual(r.actions, used)
                self.assertEqual(r.check({"kind": "trajectory_complete"})["status"], "UNKNOWN")
                new_plan = r.tool("plan_joint_path", {"joints": ik["joints"]})
                replay = r.tool(
                    "execute_joint_path", {"plan_id": new_plan["plan_id"], "max_steps": 100}
                )
                self.assertEqual(replay["status"], "PASS", replay)
                self.assertEqual(replay["actual_steps"], used)
                np.testing.assert_allclose(
                    replay["actual"]["joints"], result["actual"]["joints"], atol=1e-10, rtol=1e-10
                )
                # All physical motion, including replay, remains charged.
                self.assertEqual(r.actions, 2 * used)
                home = r.tool("go_home", {})
                self.assertEqual(home["status"], "PASS", home)
                np.testing.assert_allclose(b.observe()["joints"], b.home_joints, atol=0.012)
        finally:
            b.close()
