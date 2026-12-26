"""持物几何测试不使用仿真物体编号或抓取真值。"""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from roz.functions.geometry.payload import HeldCylinder


class PayloadTests(unittest.TestCase):
    def test_moved_trial_surface_needs_prior_free_central_ray(self):
        from roz.tools.verification.single.payload_evidence import moved_trial_surface

        depth = np.full((5, 5), 1.10)
        depth[1] = 0.50
        frame = {
            "depth": depth,
            "metadata": {
                "branch": "main",
                "camera": "front",
                "calibration": {
                    "height": 5,
                    "width": 5,
                    "intrinsics": [[100, 0, 2.5], [0, 100, 2.5], [0, 0, 1]],
                    "world_rotation": np.eye(3).tolist(),
                    "world_position": [0, 0, 0],
                    "camera_convention": "mujoco_opengl",
                    "image_origin": "top_left",
                },
            },
        }
        runtime = SimpleNamespace(branch="main", sensing=SimpleNamespace(captures={"old": frame}))
        motion = {"before_obs_id": "old", "surface_gripper_m": [[0, 0, 0], [0.001, 0, 0]]}
        world = SimpleNamespace(points=np.array([[0, 0, -1]]), uncertainty=np.array([0.006]))
        local, pending = np.zeros((1, 3)), np.array([True])
        self.assertTrue(moved_trial_surface(runtime, motion, world, local, pending)[0])
        depth[2, 2] = 0.50
        self.assertFalse(moved_trial_surface(runtime, motion, world, local, pending)[0])
        depth[2:] = 1.011
        intrinsics = np.array(frame["metadata"]["calibration"]["intrinsics"])
        scene = SimpleNamespace(
            camera_slices=[("front", slice(0, 1))],
            views=[(depth.copy(), intrinsics, np.eye(3), np.zeros(3), "new", 0.006)],
        )
        self.assertTrue(moved_trial_surface(runtime, motion, world, local, pending, scene)[0])
        scene.views[0][3][0] = 0.01
        self.assertFalse(moved_trial_surface(runtime, motion, world, local, pending, scene)[0])

    def test_trial_retreat_requires_exterior_points_and_monotone_separation(self):
        from scipy.spatial import cKDTree

        from roz.tools.planning.single.payload_clearance import trial_retreat
        from roz.functions.geometry.surface_payload import HeldSurface

        held = HeldSurface.__new__(HeldSurface)
        position = np.array([0.0, 0.0, 0.1])
        rotation = np.eye(3)
        held._pose = lambda: (position, rotation)
        held.planes = np.column_stack((np.vstack((np.eye(3), -np.eye(3))), np.full(6, -0.05)))
        held.lower, held.upper = np.full(3, -0.056), np.full(3, 0.056)
        held.corners = np.array([[-0.05, -0.05, -0.05], [0.05, 0.05, 0.05]])
        held.padding, held.radius, held.minimum_height = 0.006, 0.11, 0.001
        held.trial_origin = {"position": position.tolist(), "rotation": rotation.tolist()}
        held.trial_retreat, held.clearance = True, None

        def set_points(*xs):
            held.points = np.array([[x, 0, 0.1] for x in xs])
            held.margin = np.full(len(xs), 0.008)
            held.tree = cKDTree(held.points)

        for obstacles in [(0.049,), (0.051, -0.051)]:
            set_points(*obstacles)
            self.assertIsNone(trial_retreat(held))

        set_points(0.051)
        held.clearance = trial_retreat(held)
        self.assertIsNotNone(held.clearance)
        self.assertGreater(held.clearance["direction"][2], 0)
        self.assertEqual(held.collisions(), [])
        position[0] += 0.001
        self.assertTrue(held.collisions())
        position[:] = held.clearance["position"]
        set_points(0.051, 0.052)
        self.assertEqual(held.collisions()[0]["point_world"], [0.052, 0.0, 0.1])
        set_points(0.051)
        position[:] += np.asarray(held.clearance["direction"]) * held.clearance["distance_m"]
        held.clearance = None
        self.assertEqual(held.collisions(), [])

    def test_clearance_motion_only_releases_initial_buffer_points_while_separating(self):
        from scipy.spatial import cKDTree
        from scipy.spatial.transform import Rotation

        from roz.tools.planning.single.payload_clearance import clearance_motion
        from roz.functions.geometry.surface_payload import HeldSurface

        # 只构造已核对凸包及其外侧点，直接复用运行中的包络检查。
        held = HeldSurface.__new__(HeldSurface)
        position = np.array([0.0, 0.0, 0.1])
        rotation = np.eye(3)
        held._pose = lambda: (position, rotation)
        held.planes = np.column_stack((np.vstack((np.eye(3), -np.eye(3))), np.full(6, -0.05)))
        held.lower, held.upper = np.full(3, -0.056), np.full(3, 0.056)
        held.corners = np.array([[-0.05, -0.05, -0.05], [0.05, 0.05, 0.05]])
        held.padding, held.radius, held.minimum_height = 0.006, 0.11, 0.001
        held.trial_origin = held.clearance = None

        def set_points(*xs):
            held.points = np.array([[x, 0, 0.1] for x in xs])
            held.margin = np.full(len(xs), 0.008)
            held.tree = cKDTree(held.points)

        set_points(0.057)
        self.assertIsNone(clearance_motion(held))
        set_points(0.063, -0.063)
        self.assertIsNone(clearance_motion(held))
        set_points(0.063)
        self.assertTrue(held.collisions())
        held.clearance = clearance_motion(held)
        self.assertIsNotNone(held.clearance)
        self.assertEqual(held.collisions(), [])
        position[0] = 0.001
        self.assertTrue(held.collisions())
        position[0] = -0.001
        rotation[:] = Rotation.from_rotvec([0, 0, 0.03]).as_matrix()
        self.assertTrue(held.collisions())
        rotation[:] = np.eye(3)
        self.assertEqual(held.collisions(), [])
        set_points(0.063, 0.062)
        self.assertEqual(held.collisions()[0]["point_world"], [0.062, 0.0, 0.1])
        held.clearance = None
        position[0] = -0.012
        self.assertEqual(held.collisions(), [])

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

    def test_multiview_envelope_still_blocks_near_convex_surface(self):
        from scipy.spatial import ConvexHull

        from roz.functions.geometry.surface_payload import HeldSurface

        model, _ = self.model()
        angles = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        ring = np.column_stack((0.03 * np.cos(angles), 0.03 * np.sin(angles)))
        points = np.vstack(
            [np.column_stack((ring, np.full(len(ring), height))) for height in (-0.02, 0.02)]
        )
        hull = ConvexHull(points)
        position, rotation, _ = model.hardware.evaluate(model.current_q)
        outside = np.array([0.031, 0.031, 0.005]) @ rotation.T + position
        contact = np.array([0.034, 0, 0.005]) @ rotation.T + position
        carried = points @ rotation.T + position
        profile = {
            "opening_m": 0.06,
            "points_gripper_m": points.tolist(),
            "min_gripper_m": [-0.036, -0.036, -0.026],
            "max_gripper_m": [0.036, 0.036, 0.026],
            "convex_hull": {
                "vertices": points[hull.vertices].tolist(),
                "planes": hull.equations.tolist(),
                "margin_m": 0.006,
            },
        }
        model.world.points = np.vstack((carried, outside))
        model.world.uncertainty = np.full(len(model.world.points), 0.002)
        self.assertEqual(HeldSurface(model, profile, 0.06).collisions(), [])
        model.world.points[-1] = contact
        self.assertEqual(
            HeldSurface(model, profile, 0.06).collisions()[0]["point_world"], contact.tolist()
        )
        profile["trial_origin"] = {"position": position.tolist(), "rotation": rotation.tolist()}
        model.world.points[-1] = np.array([0, 0, 0.024]) @ rotation.T + position
        trial = HeldSurface(model, profile, 0.06)
        self.assertEqual(trial.collisions(), [])
        model.hardware.data.site_xpos[0, 2] -= 0.003
        self.assertTrue(trial.collisions())

    def test_lifted_surface_discards_disconnected_background_depth(self):
        from roz.functions.geometry.surface_payload import connected_surface

        xyz = np.meshgrid(*[np.arange(5) * 0.003] * 3)
        held = np.column_stack([axis.ravel() for axis in xyz])
        floor = np.array([[0, 0, -0.05], [0.01, 0, -0.05]])
        points = np.vstack((held, floor))
        near = np.r_[np.ones(len(held), dtype=bool), False, False]
        np.testing.assert_allclose(connected_surface(points, near), held)

    def test_confirmed_lift_never_relabels_a_previously_measured_static_point(self):
        from roz.tools.verification.single.payload_evidence import lift_surface_matches

        frame = {"depth": np.ones((2, 2)), "metadata": {"branch": "main", "calibration": {}}}
        runtime = SimpleNamespace(
            branch="main",
            sensing=SimpleNamespace(captures={"start": frame}),
            measurements=SimpleNamespace(lift_static_reference=None),
        )
        lift = {"before_obs_id": "start", "surface_gripper_m": [[0, 0, 0], [0.001, 0, 0]]}
        world = SimpleNamespace(
            points=np.array([[0.1, 0, 0], [0.2, 0, 0]]), uncertainty=np.array([0.008, 0.008])
        )
        local = np.array([[0.006, 0, 0], [0.006, 0, 0]])
        with patch(
            "roz.tools.verification.single.payload_evidence.unproject",
            return_value=(world.points[:1], None),
        ):
            moved = lift_surface_matches(runtime, lift, world, local, np.ones(2, dtype=bool))
        np.testing.assert_array_equal(moved, [False, True])

    def test_carry_surface_motion_requires_clearance_from_previous_world_points(self):
        from roz.tools.verification.single.payload_evidence import CarrySurfaceHistory

        reference = np.column_stack((np.linspace(-0.03, 0.03, 21), np.zeros((21, 2))))
        lift = {"surface_gripper_m": reference}
        shift = np.array([0, 0.04, 0])
        earlier = SimpleNamespace(
            points=np.vstack((reference, shift)), uncertainty=np.full(22, 0.006)
        )
        current = SimpleNamespace(points=reference + shift, uncertainty=np.full(21, 0.006))
        history = CarrySurfaceHistory()
        self.assertFalse(
            history.corroborate(lift, earlier, earlier.points, np.ones(22, bool), np.zeros(3)).any()
        )
        found = history.corroborate(lift, current, reference, np.ones(21, bool), shift)
        self.assertTrue(found[0])
        self.assertFalse(found[10])
        self.assertTrue(found[-1])

    def test_lift_reference_preserves_fixed_points_after_source_frame_evicts(self):
        from scipy.spatial import cKDTree

        from roz.tools.verification.single.payload_evidence import lift_surface_matches

        tree = cKDTree([[0.1, 0, 0]])
        runtime = SimpleNamespace(
            branch="main",
            sensing=SimpleNamespace(captures={}),
            measurements=SimpleNamespace(lift_static_reference=("main", "start", tree)),
        )
        world = SimpleNamespace(
            points=np.array([[0.1, 0, 0], [0.2, 0, 0]]), uncertainty=np.array([0.008, 0.008])
        )
        lift = {"before_obs_id": "start", "surface_gripper_m": [[0, 0, 0], [0.001, 0, 0]]}
        local = np.array([[0.006, 0, 0], [0.006, 0, 0]])
        pending = np.ones(2, dtype=bool)
        np.testing.assert_array_equal(
            lift_surface_matches(runtime, lift, world, local, pending), [False, True]
        )
        runtime.branch = "fork"
        np.testing.assert_array_equal(
            lift_surface_matches(runtime, lift, world, local, pending), [False, False]
        )

    def test_trial_edge_requires_unoccluded_earlier_depth_neighborhood(self):
        from roz.tools.verification.single.payload_evidence import prior_surface_evidence

        calibration = dict(
            width=8,
            height=8,
            intrinsics=[[8, 0, 4], [0, 8, 4], [0, 0, 1]],
            world_rotation=np.eye(3),
            world_position=np.zeros(3),
            camera_convention="mujoco_opengl",
            image_origin="top_left",
        )
        depth = np.full((8, 8), 1.1)
        frame = {"metadata": {"calibration": calibration}, "depth": depth}
        points = np.array([[0, 0, -1], [0, 0, -1.2], [1, 0, -1]])
        margin = np.full(3, 0.012)
        np.testing.assert_array_equal(
            prior_surface_evidence(points, frame, margin), [True, False, False]
        )
        depth[3, 4] = 0.8
        self.assertFalse(prior_surface_evidence(points, frame, margin)[0])
        depth[3, 4] = np.nan
        self.assertFalse(prior_surface_evidence(points, frame, margin)[0])
        depth[:, :] = 1.003
        mask = np.ones(depth.shape, dtype=bool)
        self.assertTrue(prior_surface_evidence(points, frame, margin, mask)[0])
        mask[3, 4] = False
        self.assertFalse(prior_surface_evidence(points, frame, margin, mask)[0])

    def test_exact_mask_sample_only_counts_in_its_own_capture(self):
        from roz.functions.geometry.surface_payload import HeldSurface

        model, _ = self.model()
        position, rotation, _ = model.hardware.evaluate(model.current_q)
        sample = np.array([0.05, 0, 0.012])
        point = sample @ rotation.T + position
        ring = (model.world.points[:36] - position) @ rotation
        profile = {
            "opening_m": 0.06,
            "points_gripper_m": np.vstack((ring, ring + [0, 0, 0.001], sample)).tolist(),
            "min_gripper_m": [-0.036, -0.036, -0.018],
            "max_gripper_m": [0.052, 0.036, 0.036],
            "observed_capture_ids": ["source"],
        }
        model.world.points[-1] = point
        model.scene = SimpleNamespace(views=[(None, None, None, None, "source", None)])
        self.assertTrue(HeldSurface(model, profile, 0.06).carried[-1])
        prior_only = {**profile, "observed_sample_indices": list(range(2 * len(ring)))}
        self.assertFalse(HeldSurface(model, prior_only, 0.06).carried[-1])
        model.scene.views = [(None, None, None, None, "after-motion", None)]
        self.assertFalse(HeldSurface(model, profile, 0.06).carried[-1])
