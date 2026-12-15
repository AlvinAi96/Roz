# Explicit legacy oracle regression; default boundary tests are in test_access.py.
import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime


@unittest.skipUnless(os.environ.get("ROZ_TEST_ROBOSUITE") == "1", "opt-in native simulation")
class NativeProfileTests(unittest.TestCase):
    def test_six_joint_arm_and_multiobject_task_preserve_native_contracts(self):
        import numpy as np

        from roz.envs import create_backend

        for name, joints, object_names in [
            ("robosuite-ur5e-lift-joint", 6, {"cube"}),
            ("robosuite-stack-joint", 7, {"cubeA", "cubeB"}),
        ]:
            with self.subTest(backend=name), tempfile.TemporaryDirectory() as temp:
                backend = create_backend(name, 3, 500)
                try:
                    r = Runtime(
                        Path(temp) / "run",
                        backend,
                        Limits(500, 3, 120, 50),
                        access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
                    )
                    initial = backend.snapshot()
                    obs = backend.observe()
                    self.assertEqual(len(obs["joints"]), joints)
                    self.assertEqual(obs["action_dim"], joints + 1)
                    self.assertEqual(set(obs["objects"]), object_names)
                    self.assertEqual(obs["gripper_model"], "PandaGripper")
                    self.assertEqual(r.check({"kind": "task_success"}, "task")["status"], "FAIL")
                    for key in object_names:
                        position = obs["objects"][key]["position"]
                        self.assertEqual(
                            r.check({"kind": "object_at", "object": key, "position": position})[
                                "status"
                            ],
                            "PASS",
                        )
                        self.assertEqual(
                            r.check({"kind": "object_lifted", "object": key})["status"], "FAIL"
                        )
                    self.assertEqual(
                        r.check({"kind": "grasped", "object": "nonexistent"})["status"], "UNKNOWN"
                    )
                    self.assertEqual(r.tool("check_collision", {})["status"], "PASS")
                    target = obs["eef"].copy()
                    target[2] += 0.02
                    ik = r.tool("solve_ik", {"position": target})
                    self.assertEqual(ik["status"], "PASS", ik)
                    self.assertEqual(len(ik["joints"]), joints)
                    plan = r.tool("plan_joint_path", {"joints": ik["joints"]})
                    self.assertEqual(plan["status"], "PASS", plan)
                    self.assertEqual(backend.snapshot(), initial)
                    checkpoint = r.checkpoint()["checkpoint"]
                    executed = r.tool(
                        "execute_joint_path", {"plan_id": plan["plan_id"], "max_steps": 100}
                    )
                    self.assertEqual(executed["status"], "PASS", executed)
                    np.testing.assert_allclose(executed["actual"]["eef"], target, atol=0.008)
                    spent = r.actions
                    r.restore(checkpoint, "native profile replay contract")
                    self.assertEqual(backend.snapshot(), initial)
                    self.assertEqual((r.actions, r.actions_confirmed), (spent, spent))
                    self.assertEqual(r.check({"kind": "trajectory_complete"})["status"], "UNKNOWN")
                finally:
                    backend.close()
