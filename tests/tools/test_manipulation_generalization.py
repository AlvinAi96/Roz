"""验证通用几何、同类候选歧义和持物旋转的具体回归。"""

import itertools
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from roz.functions.evidence.manipulation_evidence import static_destination
from roz.tools.planning.common.placement_geometry import placement_region, placement_relation
from roz.tools.planning.single.surface_grasp import fit_local_support, surface_grasps
from roz.functions.geometry.surface_payload import HeldSurface
from roz.tools.perception.common.target_identity import appearance, select_target, verify_target


class TargetIdentityTests(unittest.TestCase):
    def setUp(self):
        data = SimpleNamespace(
            candidates={}, observations={}, appearances={}, identities={}, outcomes={}
        )
        data.for_planning = data.candidates.__getitem__
        self.events = itertools.count(1)
        self.runtime = SimpleNamespace(
            measurements=data,
            scene_revision=0,
            branch="main",
            backend=SimpleNamespace(grasp_prior={"maximum_opening_m": 0.08}),
            meta={"instruction": "pick up the blue packet by the mug"},
            event=lambda *args, **kw: {"id": next(self.events), **kw},
        )

    def candidate(self, cid, step, point, eef, rgb, opening=0.05, group=None):
        self.runtime.scene_revision = step
        m = self.runtime.measurements
        m.candidates[cid] = dict(
            candidate_id=cid,
            obs_id=cid,
            capture_evidence_event=3,
            quality={"usable_3d": True},
            visible_reference=point,
            matches=2,
            target="packet",
            measurement_group=group,
        )
        m.observations[cid] = dict(
            branch="main",
            scene_revision=step,
            env_step=step,
            camera="wrist",
            calibration=dict(
                world_rotation=np.diag([1, -1, -1]).tolist(),
                world_position=[0, 0, 0],
                T_base_from_camera=np.eye(4).tolist(),
            ),
            proprioception=dict(eef=eef, gripper_qpos=[opening / 2, -opening / 2]),
        )
        m.appearances[cid] = appearance(np.tile(rgb, (36, 1)))

    def test_detects_wrong_lift_and_keeps_ambiguity_unknown(self):
        blue, red = (30, 90, 190), (200, 26, 30)
        self.candidate("initial", 0, [0, 0, 0.04], [0, 0, 0.05], blue)
        target = select_target(
            self.runtime, "initial", "blue packet by the mug", "blue packet beside mug"
        )["target_id"]

        def compare(ref, cid, phase):
            return verify_target(self.runtime, target, ref, cid, phase)["status"]

        self.assertEqual(compare("initial", "initial", "before_grasp"), "PASS")
        self.candidate("wrong", 5, [0, 0, 0.1], [0, 0, 0.11], red)
        self.assertEqual(compare("initial", "wrong", "after_lift"), "FAIL")
        self.candidate("correct", 6, [0, 0, 0.1], [0, 0, 0.11], blue, group="pair")
        self.candidate("similar", 6, [0.012, 0, 0.103], [0, 0, 0.11], blue, group="pair")
        self.assertEqual(compare("initial", "correct", "after_lift"), "UNKNOWN")
        self.candidate(
            "final_view", 7, [0, 0, 0.1], [0, 0, 0.11], blue, opening=0.0048, group="new"
        )
        self.assertEqual(compare("initial", "final_view", "after_lift"), "PASS")
        self.candidate("during_transfer", 10, [0, 0, 0.29], [0, 0, 0.30], blue, opening=0.0048)
        self.assertEqual(compare("final_view", "during_transfer", "while_held"), "PASS")
        self.candidate("released", 13, [0, 0, 0.085], [0, 0, 0.30], blue, opening=0.08)
        self.assertEqual(compare("during_transfer", "released", "after_release"), "PASS")
        self.runtime.branch = "alternate"
        self.assertEqual(compare("final_view", "released", "after_release"), "UNKNOWN")

    def test_stationary_shared_surface_handles_distorted_visible_height(self):
        color = (30, 90, 190)
        self.candidate("pre", 0, [0, 0, 0.07], [0, 0, 0.1], color, opening=0.08)
        target = select_target(self.runtime, "pre", "blue packet", "blue packet")["target_id"]
        self.candidate("near", 1, [0.006, 0, 0.047], [0, 0, 0.07], color, opening=0.08)
        x, y = np.meshgrid(np.linspace(-0.02, 0.02, 14), np.linspace(-0.017, 0.017, 14))
        shared = np.column_stack((x.ravel(), y.ravel(), np.full(x.size, 0.05)))
        clouds = {"pre": shared, "near": shared + [0.002, 0, 0]}
        with patch(
            "roz.tools.perception.common.measurement.read_points",
            side_effect=lambda _, item: clouds[item["candidate_id"]],
        ):
            result = verify_target(self.runtime, target, "pre", "near", "before_grasp")
            self.assertEqual(result["status"], "PASS")
            self.assertGreaterEqual(result["candidate"]["shared_stationary_surface"], 0.40)
            clouds["near"] = shared + [0, 0, -0.022]
            result = verify_target(self.runtime, target, "pre", "near", "before_grasp")
            self.assertEqual(result["status"], "UNKNOWN")

    def test_release_does_not_confirm_preexisting_lookalike_at_landing(self):
        blue = (30, 90, 190)
        self.candidate("initial", 0, [0, 0, 0.04], [0, 0, 0.05], blue)
        target = select_target(self.runtime, "initial", "blue packet", "blue near the mug")[
            "target_id"
        ]
        verify_target(self.runtime, target, "initial", "initial", "before_grasp")
        self.candidate("lifted", 5, [0, 0, 0.19], [0, 0, 0.2], blue, group="held")
        self.candidate("decoy", 5, [0, 0, 0.04], [0, 0, 0.2], blue, group="held")
        self.assertEqual(
            verify_target(self.runtime, target, "initial", "lifted", "after_lift")["status"], "PASS"
        )
        self.candidate("landed", 9, [0, 0, 0.04], [0, 0, 0.2], blue, opening=0.08)
        check = verify_target(self.runtime, target, "lifted", "landed", "after_release")
        self.assertEqual(check["status"], "UNKNOWN")
        self.assertEqual(check["preexisting_at_landing"], ["decoy"])

    def test_static_destination_uses_overlapping_surface_when_partly_occluded(self):
        grid = itertools.product(np.linspace(-0.14, 0.14, 65), np.linspace(-0.04, 0.04, 24), [0.03])
        original = np.array(list(grid))
        visible = original[original[:, 0] > 0.035]
        displaced = visible + [0, 0.10, 0]
        color = (240, 220, 200)
        points = {"original": original, "visible": visible, "displaced": displaced}
        for i, (cid, cloud) in enumerate(points.items()):
            self.candidate(cid, min(i, 1), np.median(cloud, axis=0).tolist(), [0, 0, 0.2], color)
        with patch(
            "roz.tools.perception.common.measurement.read_points",
            side_effect=lambda _, item: points[item["candidate_id"]],
        ):
            self.assertEqual(
                static_destination(self.runtime, "original", ["visible", "displaced"]), "visible"
            )
            with self.assertRaisesRegex(ValueError, "未确认唯一"):
                static_destination(self.runtime, "original", ["displaced"])


class GeometricGeneralizationTests(unittest.TestCase):
    def test_visible_contact_geometry_fits_an_observed_protrusion(self):
        import numpy as np

        from roz.tools.perception.common.contact_alignment import contact_geometry

        face = np.array(
            [(x, 0, z) for x in np.linspace(-0.06, 0.06, 10) for z in np.linspace(-0.05, 0.05, 8)]
        )
        part = np.array(
            [
                (x, 0.024, z)
                for x in np.linspace(-0.035, 0.035, 12)
                for z in np.linspace(-0.008, 0.008, 6)
            ]
        )
        center, normal, axis = contact_geometry(part, face)
        np.testing.assert_allclose(center, [0, 0.024, 0], atol=1e-12)
        np.testing.assert_allclose(normal, [0, 1, 0], atol=1e-12)
        np.testing.assert_allclose(np.abs(axis), [1, 0, 0], atol=1e-12)
        with self.assertRaises(ValueError):
            contact_geometry(part - [0, 0.024, 0], face)

    def test_contact_engagement_uses_current_wrist_and_preserves_approach_candidates(self):
        from roz.tools.perception.common.contact_alignment import propose_contact_alignment

        face = np.array(
            [(x, 0, z) for x in np.linspace(-0.06, 0.06, 9) for z in np.linspace(-0.06, 0.06, 9)]
        )
        part = np.array(
            [
                (x, 0.028, z)
                for x in np.linspace(-0.037, 0.037, 11)
                for z in np.linspace(-0.006, 0.006, 5)
            ]
        )
        runtime = SimpleNamespace(
            access=SimpleNamespace(privileged=False, sensors="rgbd"),
            backend=SimpleNamespace(grasp_prior={"maximum_opening_m": 0.080}),
            event=lambda *args, **kwargs: {"id": 3},
        )
        measurement = {"capture_id": "camera", "proprioception": {}}
        samples = {1: (measurement, part), 2: (measurement, face)}
        with patch(
            "roz.tools.planning.single.approach.read_current_region",
            side_effect=lambda _, key: samples[key],
        ):
            approach = propose_contact_alignment(runtime, 1, 2)
            self.assertEqual(len(approach["candidates"]), 6)
            self.assertNotIn("suggested_opening_m", approach)
            self.assertEqual(
                propose_contact_alignment(runtime, 1, 2, "engage")["status"], "UNKNOWN"
            )
            measurement["proprioception"]["eef_quaternion_wxyz"] = approach["candidates"][2][
                "approach_pose"
            ]["quaternion_wxyz"]
            result = propose_contact_alignment(runtime, 1, 2, "engage")
        self.assertEqual(result["status"], "PASS")
        self.assertEqual({item["tilt_degrees"] for item in result["candidates"]}, {17.5, 25})
        self.assertEqual(len(result["candidates"]), 6)
        self.assertGreater(
            result["suggested_opening_m"], result["candidates"][0]["visible_jaw_span_m"]
        )

    def test_rim_ranking_prefers_opposing_observed_support(self):
        from roz.tools.action.single.closed_grasp import rank_grasps
        from roz.tools.planning.single.surface_grasp import _rim_bilateral_span

        tangent = np.arange(-0.009, 0.010, 0.002)
        left = np.column_stack((np.zeros_like(tangent), tangent))
        right = np.column_stack((np.full_like(tangent, 0.012), tangent))
        paired = _rim_bilateral_span(np.vstack((left, right)), 0, 0.012)
        separate = _rim_bilateral_span(np.vstack((left[:5], right[5:])), 0, 0.012)
        self.assertGreaterEqual(paired, 0.018)
        self.assertEqual(separate, 0)

        def choice(x, support):
            return {
                "grasp_pose": {"position": [x, 0, 0.05], "quaternion_wxyz": [1, 0, 0, 0]},
                "contact_evidence": "visible_local_rim",
                "bilateral_support_m": support,
            }

        near, distant = choice(0.002, separate), choice(0.020, paired)
        observation = {"eef": [0, 0, 0.15], "rotation": np.eye(3)}
        aligned, ranked = rank_grasps([near, distant], observation)
        self.assertEqual(ranked, [distant, near])
        self.assertEqual(aligned, [near])

    def test_rectangular_grasp_without_cylindrical_model(self):
        z = np.linspace(0.04, 0.10, 14)
        x = np.linspace(-0.02, 0.02, 24)
        y = np.linspace(-0.031, 0.031, 24)
        cloud = np.array(
            list(itertools.product([-0.02, 0.02], y, z))
            + list(itertools.product(x, [-0.031, 0.031], z))
        )
        fit, poses = surface_grasps(
            cloud,
            {
                "closing_axis": "grip site local X",
                "maximum_opening_m": 0.08,
                "assumed_top_insertion_m": 0.015,
                "approach_offset_m": 0.1,
            },
        )
        self.assertEqual(fit["geometry"], "surface")
        self.assertTrue(any(0.045 < p["required_opening_m"] < 0.055 for p in poses))

    def test_wide_open_shape_proposes_local_rim_without_closing_across_opening(self):
        theta = np.linspace(0, 2 * np.pi, 300, endpoint=False)
        xy = np.column_stack((np.cos(theta), np.sin(theta)))
        strips = [
            np.column_stack((xy * radius, np.full(len(xy), z)))
            for radius, z in itertools.product(np.linspace(0.076, 0.089, 9), [0.04, 0.078])
        ]
        _, poses = surface_grasps(
            np.vstack(strips),
            {
                "closing_axis": "grip site local X",
                "maximum_opening_m": 0.08,
                "assumed_top_insertion_m": 0.015,
                "approach_offset_m": 0.1,
            },
        )
        self.assertTrue(all(p["contact_evidence"] == "visible_local_rim" for p in poses))
        self.assertTrue(all(p["required_opening_m"] < 0.04 for p in poses))

    def test_thin_object_uses_surrounding_support_within_visible_depth(self):
        target = np.array(
            list(
                itertools.product(
                    np.linspace(-0.035, 0.035, 20), np.linspace(-0.02, 0.02, 16), [0.018]
                )
            )
        )
        nearby = np.array(
            list(
                itertools.product(np.linspace(-0.07, 0.07, 32), np.linspace(-0.05, 0.05, 33), [0.0])
            )
        )
        clear = (np.abs(nearby[:, 0]) >= 0.036) | (np.abs(nearby[:, 1]) >= 0.021)
        support = fit_local_support(nearby[clear], target)
        self.assertAlmostEqual(support, 0.0)
        gripper = {
            "closing_axis": "grip site local X",
            "maximum_opening_m": 0.08,
            "assumed_top_insertion_m": 0.015,
            "approach_offset_m": 0.1,
        }
        with self.assertRaises(ValueError):
            surface_grasps(target, gripper)
        fit, poses = surface_grasps(target, gripper, support)
        self.assertEqual(fit["support_clearance_m"], 0.018)
        self.assertEqual(
            {p["contact_evidence"] for p in poses},
            {"visible_top_outline", "supported_edge_clearance"},
        )

    def test_placement_distinguishes_circle_container_and_flat_support(self):
        theta = np.linspace(0, 2 * np.pi, 240, endpoint=False)
        rim = np.column_stack(
            (0.09 * np.cos(theta), 0.09 * np.sin(theta), np.full(len(theta), 0.1))
        )
        floor = np.column_stack(
            (0.045 * np.cos(theta), 0.045 * np.sin(theta), np.full(len(theta), 0.035))
        )
        region = placement_region(np.vstack([rim, floor]), "inside")
        obj = np.array(
            list(itertools.product(np.linspace(-0.02, 0.02, 10), [-0.02, 0.02], [0.07, 0.08]))
        )
        self.assertEqual(placement_relation(obj, region), "inside")
        with self.assertRaises(ValueError):
            placement_region(np.vstack([rim[50:], floor]), "inside")
        with self.assertRaises(ValueError):
            placement_region(rim, "inside")
        surface = np.array(
            list(
                itertools.product(
                    np.linspace(-0.08, 0.08, 25), np.linspace(-0.08, 0.08, 25), [0.066]
                )
            )
        )
        region = placement_region(surface, "on")
        self.assertEqual(placement_relation(obj, region), "on")
        self.assertEqual(placement_relation(obj + [0, 0, 0.06], region), "above")
        # 顶部外伸的物体由其窄底接触支撑面，顶部越出支撑边缘不等于物体掉落。
        overhang = np.array(
            list(itertools.product(np.linspace(-0.14, 0.14, 22), [-0.10, 0.10], [0.10]))
        )
        self.assertEqual(placement_relation(np.vstack((obj, overhang)), region), "on")

    def test_carried_surface_uses_rigid_pose_and_retains_static_obstacles(self):
        sample = np.array(
            list(itertools.product(np.linspace(-0.02, 0.02, 15), [-0.01, 0.01], [0.02, 0.04]))
        )
        data = SimpleNamespace(
            site_xpos=np.array([[0.0, 0.0, 0.30]]), site_xmat=np.eye(3).reshape(1, 9)
        )
        hardware = SimpleNamespace(
            site=0, data=data, evaluate=lambda q: (data.site_xpos[0], np.eye(3), None)
        )
        points = np.vstack((sample + data.site_xpos[0], [0.18, 0, 0.33]))
        world = SimpleNamespace(
            points=points, uncertainty=np.full(len(points), 0.003), hardware=hardware
        )
        model = SimpleNamespace(
            world=world, hardware=hardware, support={"height_m": 0.09}, current_q=None
        )
        envelope = HeldSurface(
            model,
            {
                "opening_m": 0.05,
                "points_gripper_m": sample,
                "min_gripper_m": [-0.025, -0.015, 0.015],
                "max_gripper_m": [0.025, 0.015, 0.045],
            },
            0.05,
        )
        self.assertFalse(envelope.carried[-1])
        self.assertEqual(envelope.collisions(), [])
        data.site_xmat[0] = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]]).ravel()
        data.site_xpos[0, 0] = 0.18
        self.assertTrue(np.allclose(envelope.transformed()[:, 0].min(), 0.17))
        self.assertTrue(envelope.collisions())
