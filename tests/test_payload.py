"""持物几何测试不使用仿真物体编号或抓取真值。"""

import unittest
from types import SimpleNamespace

import numpy as np

from roz.tools.payload import HeldCylinder


class PayloadTests(unittest.TestCase):
    def model(self):
        angles = np.linspace(0, 2 * np.pi, 36, endpoint=False)
        ring = np.column_stack(
            (0.03 * np.cos(angles), 0.03 * np.sin(angles), np.full(len(angles), 0.07))
        )
        points = np.vstack((ring, [0.09, 0, 0.07]))
        data = SimpleNamespace(
            site_xpos=np.array([[0.0, 0.0, 0.1]]),
            site_xmat=np.diag([1.0, -1.0, -1.0]).reshape((1, 9)),
        )
        hardware = SimpleNamespace(
            data=data,
            site=0,
            evaluate=lambda q: (data.site_xpos[0], data.site_xmat[0].reshape((3, 3)), None),
        )
        world = SimpleNamespace(
            points=points, uncertainty=np.full(len(points), 0.003), hardware=hardware
        )
        model = SimpleNamespace(
            hardware=hardware, current_q=[0.0], world=world, support=dict(height_m=0.0)
        )
        return model, dict(opening_m=0.06, top_m=-0.015, bottom_m=0.06, radius_m=0.03)

    def test_carry_checks_external_obstacles_floor_and_tilt(self):
        model, profile = self.model()
        held = HeldCylinder(model, profile, 0.06)
        self.assertEqual(held.collisions(), [])
        self.assertFalse(held.carried[-1])
        data = model.hardware.data
        data.site_xpos[0] = [0.08, 0, 0.1]
        self.assertIn("已测障碍", held.collisions()[0]["source"])
        data.site_xpos[0] = [0, 0, 0.05]
        self.assertIn("支撑面", held.collisions()[0]["source"])
        data.site_xmat[0] = np.eye(3).ravel()
        self.assertIn("偏离", held.collisions()[0]["source"])

    def test_changed_opening_and_missing_evidence(self):
        model, profile = self.model()
        with self.assertRaisesRegex(ValueError, "开度"):
            HeldCylinder(model, profile, 0.01)
        model.world.points += 0.3
        with self.assertRaisesRegex(ValueError, "指间表面"):
            HeldCylinder(model, profile, 0.06)

    def test_edge_requires_independent_dense_view_and_enlarges_envelope(self):
        model, profile = self.model()
        points = np.array(
            [
                [0.0364, 0, 0.115],
                [0.0358, 0, 0.115],
                [0.0356, 0.0004, 0.115],
                [0.0356, -0.0004, 0.115],
            ]
        )
        model.world.points = np.vstack((model.world.points, points))
        model.world.uncertainty = np.full(len(model.world.points), 0.008)
        model.scene = SimpleNamespace()
        for other, count, expected in [("main", 3, False), ("wrist", 2, False), ("wrist", 3, True)]:
            model.scene.camera_slices = [("main", slice(0, 38)), (other, slice(38, 38 + count))]
            held = HeldCylinder(model, profile, 0.06)
            self.assertEqual(bool(held.carried[37]), expected)
            self.assertEqual(bool(held.collisions()), not expected)
            if expected:
                self.assertGreaterEqual(held.radius, 0.0364)

    def test_move_surface_with_tool_without_moving_obstacles(self):
        model, profile = self.model()
        original = model.world.points.copy()
        held = HeldCylinder(model, profile, 0.06)
        np.testing.assert_allclose(held.transformed(), original[held.indices])
        delta = np.array([0.008, 0, -0.015])
        model.hardware.data.site_xpos[0] += delta
        np.testing.assert_allclose(held.transformed(), original[held.indices] + delta)
        np.testing.assert_allclose(held.points, original[~held.carried])
        np.testing.assert_allclose(model.world.points, original)

    def test_lift_observations_recover_only_matching_rim_points(self):
        model, profile = self.model()
        points = np.array([[0.0369, 0, 0.115], [-0.0369, 0, 0.115]])
        model.world.points = np.vstack((model.world.points, points))
        model.world.uncertainty = np.full(len(model.world.points), 0.008)
        profile["rim_evidence"] = {
            "points_gripper_m": [[0.037, 0.001, -0.015], [0.037, -0.001, -0.015]]
        }
        held = HeldCylinder(model, profile, 0.06)
        self.assertTrue(held.carried[-2])
        self.assertFalse(held.carried[-1])
        self.assertGreaterEqual(held.radius, 0.0369)
        self.assertEqual(held.collisions()[0]["point_world"], points[-1].tolist())
