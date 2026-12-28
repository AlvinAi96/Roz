# 显式开启对照权限。默认权限的拒绝路径见 tests/agent/test_access.py。
import importlib.util
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Check, Limits, Verdict
from roz.envs.tabletop import Tabletop
from roz.runtime.access import AccessPolicy
from roz.runtime.budget import BudgetExceeded
from roz.runtime.session import Runtime

HAS_NUMPY = importlib.util.find_spec("numpy") is not None


@unittest.skipUnless(HAS_NUMPY, "optional numeric planning dependencies")
class PlanningTests(unittest.TestCase):
    def test_link_mesh_distinguishes_solid_from_empty_space_between_parts(self):
        import numpy as np
        from roz.functions.kinematics.link_mesh import LinkMesh

        vertices = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
        faces = np.array([[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]])
        pieces = np.vstack([vertices, vertices + [2, 0, 0]])
        mesh = LinkMesh(pieces, np.vstack([faces, faces + 4]))
        self.assertFalse(mesh.contains_any(np.array([[1.5, 0.1, 0.1], [3.1, 0, 0]])))
        self.assertTrue(mesh.contains_any(np.array([[1.5, 0.1, 0.1], [2.1, 0.1, 0.1]])))
        self.assertTrue(mesh.contains_any(np.array([[0.1, 0.1, 0.1]])))
        self.assertFalse(mesh.contains_any(np.empty((0, 3))))

    def test_collision_rejected_ik_keeps_contacts_without_claiming_unreachable(self):
        import numpy as np

        from roz.functions.kinematics.solver import solve_ik

        class Model:
            current_q = np.zeros(3)
            limits = np.array([[-1, 1]] * 3)

            def evaluate(self, q):
                return q.copy(), np.eye(3), np.vstack((np.eye(3), np.zeros((3, 3))))

            def collisions(self, q):
                return [{"geoms": ["finger", "neighbor"], "penetration_m": 0.001}]

        result = solve_ik(Model(), [0.1, 0, 0], np.eye(3), restarts=1)
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertLess(
            result["converged_goals_rejected_for_contact"][0]["position_error_m"], 0.003
        )
        self.assertEqual(
            result["converged_goals_rejected_for_contact"][0]["contacts"][0]["geoms"],
            ["finger", "neighbor"],
        )

    def test_support_departure_never_licenses_deepening_sliding_or_other_pairs(self):
        from roz.envs.kinematics import support_departure_allowed

        policy = {
            "origin_world": [0, 0, 1.0],
            "contacts": [{"pair": [2, 3], "penetration_m": 0.00003}],
        }
        self.assertTrue(support_departure_allowed(policy, (2, 3), [0, 0, 1], 0.00003))
        self.assertTrue(support_departure_allowed(policy, (3, 2), [0, 0, 1.00001], 0.00001))
        self.assertFalse(support_departure_allowed(policy, (2, 3), [0, 0, 0.99999], 0.00003))
        self.assertFalse(support_departure_allowed(policy, (2, 3), [0.01, 0, 1], 0.00003))
        self.assertFalse(support_departure_allowed(policy, (2, 3), [0, 0, 1], 0.00004))
        self.assertFalse(support_departure_allowed(policy, (2, 4), [0, 0, 1], 0.00003))

    def test_rotation_error_handles_half_turn(self):
        import numpy as np

        from roz.functions.kinematics.solver import rotation_error

        error = rotation_error(np.eye(3), np.diag([1, -1, -1]))
        self.assertAlmostEqual(float(np.linalg.norm(error)), float(np.pi), places=6)

    def test_ik_converges_and_unreachable_is_unknown(self):
        import numpy as np

        from roz.functions.kinematics.solver import solve_ik

        class Model:
            current_q = np.zeros(3)
            limits = np.array([[-1, 1]] * 3)

            def evaluate(self, q):
                return q.copy(), np.eye(3), np.vstack((np.eye(3), np.zeros((3, 3))))

            def collisions(self, q):
                return []

        model = Model()
        result = solve_ik(model, [0.4, -0.3, 0.2], np.eye(3))
        self.assertEqual(result["status"], "PASS")
        np.testing.assert_allclose(result["joints"], [0.4, -0.3, 0.2], atol=0.003)
        np.testing.assert_array_equal(model.current_q, [0, 0, 0])
        result = solve_ik(model, [3, 0, 0], np.eye(3), iterations=50, restarts=1)
        self.assertEqual(result["status"], "UNKNOWN")

    def test_rrt_detours_around_obstacle_and_obeys_joint_limits(self):
        import numpy as np

        from roz.tools.planning.common.joint_path import plan_joint_path

        class Model:
            current_q = np.array([-0.8, 0.0])
            limits = np.array([[-1, 1], [-1, 1]])
            collision_queries = 0

            def collisions(self, q):
                self.collision_queries += 1
                return [{"obstacle": "conservative disk"}] if np.linalg.norm(q) < 0.3 else []

        model = Model()
        result = plan_joint_path(model, [0.8, 0.0], seed=0)
        self.assertEqual(result["status"], "PASS", result)
        self.assertEqual(result["method"], "RRT-Connect")
        path = np.array(result["waypoints"])
        np.testing.assert_allclose(path[0], model.current_q)
        np.testing.assert_allclose(path[-1], [0.8, 0.0])
        self.assertTrue((abs(path) <= 1).all())
        # Independently check the physical disk (r=.25), denser than the planner.
        for a, b in zip(path, path[1:]):
            for w in np.linspace(0, 1, 25):
                self.assertGreater(float(np.linalg.norm(a + (b - a) * w)), 0.25)
        samples = {}
        self.assertEqual(plan_joint_path(model, [0.8, 0.0], sample_cache=samples), result)
        queries = model.collision_queries
        self.assertEqual(plan_joint_path(model, [0.8, 0.0], sample_cache=samples), result)
        self.assertEqual(model.collision_queries - queries, 2)
        rejected = plan_joint_path(model, [0.0, 0.0])
        self.assertEqual(rejected["status"], "FAIL")
        self.assertEqual(plan_joint_path(model, [2.0, 0.0])["status"], "FAIL")

    def test_followup_route_checks_from_planned_endpoint(self):
        import numpy as np

        from roz.tools.planning.common.joint_path import plan_joint_path

        class Model:
            current_q = np.array([-0.8, 0.0])
            limits = np.array([[-1, 1], [-1, 1]])

            def collisions(self, q):
                return [{"obstacle": "disk"}] if np.linalg.norm(q) < 0.3 else []

        model = Model()
        self.assertEqual(plan_joint_path(model, [0.8, 0.0], iterations=0)["status"], "UNKNOWN")
        result = plan_joint_path(model, [0.8, 0.0], iterations=0, start=[0.8, 0.6])
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["waypoints"][0], [0.8, 0.6])
        np.testing.assert_array_equal(model.current_q, [-0.8, 0.0])

    def make_runtime(self, root):
        import numpy as np

        class FakeJoint(Tabletop):
            name = "test-joint-fixture"
            controller_name = "JOINT_POSITION"

            def __init__(self):
                super().__init__(1, 100)
                self.q = np.zeros(3)
                self.home_joints = self.q.copy()

            def observe(self):
                return {**super().observe(), "joints": self.q.tolist(), "action_dim": 4}

            def step(self, action):
                self.q += np.array(action[:3]) * 0.02
                return self.observe()

            def joint_action(self, target, gripper):
                return np.clip((np.array(target) - self.q) / 0.02, -1, 1).tolist() + [gripper]

            def kinematic_model(self):
                class Model:
                    current_q = self.q.copy()
                    limits = np.array([[-1, 1]] * 3)
                    payload = None

                    def collisions(self, q):
                        return []

                return Model()

        return Runtime(
            root,
            FakeJoint(),
            Limits(100, 3, 30, 20),
            access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
        )

    def test_tracking_counts_actual_actions_and_invalidates_stale_plan(self):
        with tempfile.TemporaryDirectory() as temp:
            r = self.make_runtime(Path(temp) / "run")
            plan = r.tool("plan_joint_path", {"joints": [0.1, 0, 0]})
            other = r.tool("plan_joint_path", {"joints": [0.2, 0, 0]})
            self.assertEqual(r.actions, 0)
            result = r.tool("execute_joint_path", {"plan_id": plan["plan_id"], "max_steps": 20})
            self.assertEqual(result["status"], "PASS")
            self.assertEqual(result["actual_steps"], r.actions)
            self.assertGreater(r.actions, 0)
            self.assertEqual(r.check({"kind": "trajectory_complete"})["status"], "PASS")
            self.assertEqual(
                r.tool("execute_joint_path", {"plan_id": other["plan_id"]})["status"], "UNKNOWN"
            )
            r.step([0, 0, 0, -1])
            self.assertEqual(r.check({"kind": "trajectory_complete"})["status"], "UNKNOWN")

    def test_only_home_can_spend_protected_reserve(self):
        with tempfile.TemporaryDirectory() as temp:
            r = self.make_runtime(Path(temp) / "run")
            r.backend.q[0] = 0.1
            for _ in range(80):
                r.usage.debit_action()
                r.usage.confirm_action()
            plan = r.tool("plan_joint_path", {"joints": [0.2, 0, 0]})
            with self.assertRaises(BudgetExceeded):
                r.tool("execute_joint_path", {"plan_id": plan["plan_id"], "max_steps": 10})
            with self.assertRaises(TypeError):
                r.tool("execute_joint_path", {"plan_id": plan["plan_id"], "_home": True})
            result = r.tool("go_home", {"max_steps": 20})
            self.assertEqual(result["status"], "PASS")
            self.assertGreater(r.actions, 80)
            self.assertLessEqual(r.actions, 100)
            r.backend.check = lambda predicate: Check(Verdict.PASS, "payload held")
            self.assertEqual(r.tool("go_home", {"max_steps": 1})["status"], "FAIL")


class UnsupportedPlanningTests(unittest.TestCase):
    def test_backend_without_planner_reports_unknown(self):
        with tempfile.TemporaryDirectory() as temp:
            r = Runtime(
                Path(temp) / "run",
                Tabletop(1, 100),
                access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
            )
            self.assertEqual(r.tool("solve_ik", {"position": [0, 0, 0.1]})["status"], "UNKNOWN")
            self.assertEqual(r.tool("check_collision", {})["status"], "UNKNOWN")
            self.assertEqual(r.tool("plan_joint_path", {"joints": [0]})["status"], "UNKNOWN")
            self.assertEqual(
                r.tool("execute_joint_path", {"plan_id": "missing"})["status"], "UNKNOWN"
            )
