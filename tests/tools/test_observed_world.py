import importlib.util
import unittest
from types import SimpleNamespace

AVAILABLE = all(importlib.util.find_spec(k) for k in ("numpy", "mujoco"))


@unittest.skipUnless(AVAILABLE, "MuJoCo/NumPy geometry extras required")
class ObservedWorldTests(unittest.TestCase):
    def hardware(self):
        from roz.envs.robot_kinematics import RobotKinematics

        xml = """<mujoco><compiler angle="radian"/><worldbody><body name="robot_test_base">
        <body name="robot_link1" pos="0 0 .4"><joint name="j" type="hinge" axis="0 0 1" range="-1 1"/>
        <geom name="arm_collision" type="box" pos=".3 0 0" size=".25 .03 .03" group="0"/>
        <geom name="arm_visual" type="box" pos=".3 0 0" size=".25 .03 .03" group="1" contype="0" conaffinity="0"/>
        <site name="eef" pos=".55 0 0" size=".005"/></body></body></worldbody></mujoco>"""
        return RobotKinematics(
            {"xml": xml, "arm_joints": ["j"], "eef_site": "eef", "joint_positions": {"j": 0.0}}
        )

    def test_mid_arm_obstacle_is_found_even_with_distant_tcp(self):
        import numpy as np

        from roz.tools.planning.common.obstacles import ObservedCollisionWorld

        hardware = self.hardware()
        point = np.array([[0.3, 0, 0.4]])
        scene = SimpleNamespace(points=point, uncertainty=np.array([0.001]))
        world = ObservedCollisionWorld(hardware, scene)
        self.assertGreater(np.linalg.norm(hardware.evaluate([0.0])[0] - point[0]), 0.2)
        collision = world.collisions([0.0])
        self.assertTrue(collision)
        self.assertEqual(collision[0]["robot_geom"], "arm_collision")
        self.assertEqual(world.collisions([0.8]), [])
        self.assertEqual(world.model.nq, hardware.model.nq)

    def test_known_current_robot_volume_is_filtered_without_scene_labels(self):
        import numpy as np

        hardware = self.hardware()
        hardware.evaluate([0.8])
        mask = hardware.visible_self_mask(
            np.array([[0.3, 0, 0.4], [0, 0.5, 0.4]]), np.array([1.0, 1.0, 1.0])
        )
        np.testing.assert_array_equal(mask, [True, False])

    def test_nearby_voxel_refined_to_measured_surface(self):
        import numpy as np

        from roz.tools.planning.common.obstacles import ObservedCollisionWorld

        # 两点在同一粗体素中，只有后者的不确定范围真正触及机械臂。
        for y, expected in [(0.047, False), (0.031, True)]:
            scene = SimpleNamespace(points=np.array([[0.3, y, 0.4]]), uncertainty=np.array([0.002]))
            world = ObservedCollisionWorld(self.hardware(), scene)
            self.assertEqual(bool(world.collisions([0.0])), expected)

    def test_adaptive_cells_cover_all_input_points(self):
        import numpy as np

        from roz.tools.planning.common.obstacles import ObservedCollisionWorld

        points = np.random.default_rng(1).uniform(-0.2, 0.2, (500, 3))
        world = ObservedCollisionWorld(
            self.hardware(), SimpleNamespace(points=points, uncertainty=np.zeros(500)), max_cells=10
        )
        self.assertLessEqual(len(world.centers), 10)
        for point in points:
            self.assertTrue(
                np.any(
                    np.all(
                        np.abs(world.centers - point) <= world.half_sizes[:, None] + 1e-10, axis=1
                    )
                )
            )

    def test_cell_index_preserves_order_and_uncertainty_at_box_corners(self):
        import numpy as np

        from roz.tools.planning.common.obstacles import ObservedCollisionWorld

        rng = np.random.default_rng(7)
        points = rng.uniform(-0.5, 0.5, (3000, 3))
        world = ObservedCollisionWorld(
            self.hardware(),
            SimpleNamespace(points=points, uncertainty=rng.uniform(0, 0.03, len(points))),
        )
        centers = np.vstack(
            (rng.uniform(-0.6, 0.6, (40, 3)), world.centers[0] + world.half_sizes[0])
        )
        extents = np.vstack((rng.uniform(0.03, 0.25, (40, 3)), [0, 0, 0]))
        for center, extent in zip(centers, extents, strict=True):
            expected = np.flatnonzero(
                (np.abs(world.centers - center) <= extent + world.half_sizes[:, None]).all(axis=1)
            )
            np.testing.assert_array_equal(world.intersecting_cells(center, extent), expected)
