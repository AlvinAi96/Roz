import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.envs import create_backend
from roz.runtime.session import Runtime


@unittest.skipUnless(os.environ.get("ROZ_TEST_ROBOSUITE") == "1", "opt-in native hardware model")
class RobotOnlyNativeTests(unittest.TestCase):
    def test_current_depth_joint_path_tracks_actual_motion_without_native_scene_planner(self):
        backend = create_backend("robosuite-lift-joint", 4, 150)
        with tempfile.TemporaryDirectory() as tmp:
            try:
                r = Runtime(Path(tmp) / "run", backend, Limits(150, 3, 150, 15))
                r.step([0] * 7 + [-1], repeat=15)
                for camera in ("agentview", "robot0_eye_in_hand"):
                    r.tool("capture", {"camera": camera})
                q = r.observe()["observation"]["joints"].copy()
                q[0] += 0.02
                backend._executor.submit(
                    lambda: setattr(
                        backend._backend,
                        "kinematic_model",
                        lambda: (_ for _ in ()).throw(
                            AssertionError("native scene model forbidden")
                        ),
                    )
                ).result()
                plan = r.tool("plan_joint_path", {"joints": q})
                self.assertEqual(plan["status"], "PASS", plan)
                result = r.tool("execute_joint_path", {"plan_id": plan["plan_id"], "max_steps": 50})
                self.assertEqual(result["status"], "PASS", result)
                self.assertGreater(result["actual_steps"], 0)
                self.assertEqual(r.actions, r.actions_confirmed)
                self.assertNotIn("objects", result["actual"])
                self.assertLessEqual(result["final_joint_error_rad"], 0.012)
                self.assertIn("UNKNOWN", result["scope"])
                self.assertIn("whole moving robot", result["scope"])
                self.assertGreater(plan["observed_cells"], 0)
            finally:
                backend.close()

    def test_robot_fk_ik_without_native_scene_contact_or_grasp_access(self):
        import numpy as np

        from roz.envs.robot_kinematics import RobotKinematics

        for name in ("robosuite-lift", "robosuite-ur5e-lift-joint"):
            with self.subTest(backend=name), tempfile.TemporaryDirectory() as tmp:
                backend = create_backend(name, 4, 100)
                try:
                    runtime = Runtime(Path(tmp) / "run", backend, Limits(100, 3, 90, 10))
                    description = backend.robot_description()
                    hardware = RobotKinematics(description)
                    observed = runtime.observe()["observation"]
                    actual, rotation, jacobian = hardware.evaluate(hardware.current_q)
                    np.testing.assert_allclose(actual, observed["eef"], atol=1e-10)
                    self.assertEqual(jacobian.shape, (6, len(observed["joints"])))
                    self.assertNotIn("cube", description["xml"])
                    self.assertFalse(hardware.payload)
                    # Any fallback into the full scene model becomes a test failure.
                    backend._executor.submit(
                        lambda: setattr(
                            backend._backend.env,
                            "_check_grasp",
                            lambda *a, **k: (_ for _ in ()).throw(
                                AssertionError("native grasp access forbidden")
                            ),
                        )
                    ).result()
                    backend._executor.submit(
                        lambda: setattr(
                            backend._backend,
                            "kinematic_model",
                            lambda: (_ for _ in ()).throw(
                                AssertionError("full scene model forbidden")
                            ),
                        )
                    ).result()
                    result = runtime.tool("solve_ik", {"position": observed["eef"]})
                    self.assertEqual(result["status"], "PASS", result)
                    self.assertEqual(result["scene_collision_status"], "NOT_CHECKED")
                    target = (actual + np.array([0.01, 0, 0.01])).tolist()
                    reached = runtime.tool("solve_ik", {"position": target})
                    self.assertEqual(reached["status"], "PASS", reached)
                    endpoint = RobotKinematics(backend.robot_description()).evaluate(
                        reached["joints"]
                    )[0]
                    np.testing.assert_allclose(endpoint, target, atol=0.003)
                    np.testing.assert_allclose(
                        runtime.observe()["observation"]["joints"], observed["joints"], atol=1e-10
                    )
                finally:
                    backend.close()


if __name__ == "__main__":
    unittest.main()
