"""验证通用几何、同类候选歧义和持物旋转的具体回归。"""

import itertools
import unittest
from types import SimpleNamespace

import numpy as np

from roz.tools.placement_geometry import placement_region, placement_relation
from roz.tools.surface_grasp import surface_grasps
from roz.tools.surface_payload import HeldSurface
from roz.tools.target_identity import appearance, select_target, verify_target


class TargetIdentityTests(unittest.TestCase):
    def setUp(self):
        data = SimpleNamespace(candidates={}, observations={}, appearances={}, identities={}, outcomes={})
        data.for_planning = data.candidates.__getitem__
        self.events = itertools.count(1)
        self.runtime = SimpleNamespace(measurements=data, scene_revision=0, branch="main",
                                   meta={"instruction": "pick up the blue packet by the mug"},
                                   event=lambda *args, **kw: {"id": next(self.events), **kw})

    def candidate(self, cid, step, point, eef, rgb, opening=.05, group=None):
        self.runtime.scene_revision = step
        m = self.runtime.measurements
        m.candidates[cid] = dict(candidate_id=cid, obs_id=cid, capture_evidence_event=3,
                                 quality={"usable_3d": True}, visible_reference=point,
                                 matches=2, target="packet", measurement_group=group)
        m.observations[cid] = dict(
            branch="main", scene_revision=step, env_step=step, camera="wrist",
            calibration=dict(world_rotation=np.diag([1, -1, -1]).tolist(),
                             world_position=[0, 0, 0], T_base_from_camera=np.eye(4).tolist()),
            proprioception=dict(eef=eef, gripper_qpos=[opening / 2, -opening / 2]),
        )
        m.appearances[cid] = appearance(np.tile(rgb, (36, 1)))

    def test_detects_wrong_lift_and_keeps_ambiguity_unknown(self):
        blue, red = (30, 90, 190), (200, 26, 30)
        self.candidate("initial", 0, [0, 0, .04], [0, 0, .05], blue)
        target = select_target(self.runtime, "initial", "blue packet by the mug", "blue packet beside mug")["target_id"]
        compare = lambda ref, cid, phase: verify_target(self.runtime, target, ref, cid, phase)["status"]
        self.assertEqual(compare("initial", "initial", "before_grasp"), "PASS")
        self.candidate("wrong", 5, [0, 0, .1], [0, 0, .11], red)
        self.assertEqual(compare("initial", "wrong", "after_lift"), "FAIL")
        self.candidate("correct", 6, [0, 0, .1], [0, 0, .11], blue, group="pair")
        self.candidate("similar", 6, [.012, 0, .103], [0, 0, .11], blue, group="pair")
        self.assertEqual(compare("initial", "correct", "after_lift"), "UNKNOWN")
        self.candidate("final_view", 7, [0, 0, .1], [0, 0, .11], blue, group="new")
        self.assertEqual(compare("initial", "final_view", "after_lift"), "PASS")
        self.candidate("released", 13, [0, 0, .085], [0, 0, .13], blue, opening=.08)
        self.assertEqual(compare("final_view", "released", "after_release"), "PASS")
        self.runtime.branch = "alternate"
        self.assertEqual(compare("final_view", "released", "after_release"), "UNKNOWN")


class GeometricGeneralizationTests(unittest.TestCase):
    def test_rectangular_grasp_without_cylindrical_model(self):
        z = np.linspace(.04, .10, 14)
        x = np.linspace(-.02, .02, 24)
        y = np.linspace(-.031, .031, 24)
        cloud = np.array(list(itertools.product([-.02, .02], y, z)) +
                         list(itertools.product(x, [-.031, .031], z)))
        fit, poses = surface_grasps(cloud, {"closing_axis": "grip site local X",
                                          "maximum_opening_m": .08,
                                          "assumed_top_insertion_m": .015,
                                          "approach_offset_m": .1})
        self.assertEqual(fit["geometry"], "surface")
        self.assertTrue(any(.045 < p["required_opening_m"] < .055 for p in poses))

    def test_placement_distinguishes_circle_container_and_flat_support(self):
        theta = np.linspace(0, 2*np.pi, 240, endpoint=False)
        rim = np.column_stack((.09*np.cos(theta), .09*np.sin(theta), np.full(len(theta), .1)))
        floor = np.column_stack((.045*np.cos(theta), .045*np.sin(theta), np.full(len(theta), .035)))
        region = placement_region(np.vstack([rim, floor]), "inside")
        obj = np.array(list(itertools.product(np.linspace(-.02, .02, 10), [-.02, .02], [.07, .08])))
        self.assertEqual(placement_relation(obj, region), "inside")
        with self.assertRaises(ValueError):
            placement_region(np.vstack([rim[50:], floor]), "inside")
        with self.assertRaises(ValueError):
            placement_region(rim, "inside")
        surface = np.array(list(itertools.product(np.linspace(-.08, .08, 25),
                                                 np.linspace(-.08, .08, 25), [.066])))
        region = placement_region(surface, "on")
        self.assertEqual(placement_relation(obj, region), "on")
        self.assertEqual(placement_relation(obj + [0, 0, .06], region), "above")

    def test_carried_surface_uses_rigid_pose_and_retains_static_obstacles(self):
        sample = np.array(list(itertools.product(np.linspace(-.02, .02, 15), [-.01, .01], [.02, .04])))
        data = SimpleNamespace(site_xpos=np.array([[0., 0., .30]]), site_xmat=np.eye(3).reshape(1, 9))
        hardware = SimpleNamespace(site=0, data=data, evaluate=lambda q: (data.site_xpos[0], np.eye(3), None))
        points = np.vstack((sample + data.site_xpos[0], [.18, 0, .33]))
        world = SimpleNamespace(points=points, uncertainty=np.full(len(points), .003), hardware=hardware)
        model = SimpleNamespace(world=world, hardware=hardware, support={"height_m": .09}, current_q=None)
        envelope = HeldSurface(model, {"opening_m": .05, "points_gripper_m": sample,
                                       "min_gripper_m": [-.025, -.015, .015],
                                       "max_gripper_m": [.025, .015, .045]}, .05)
        self.assertFalse(envelope.carried[-1])
        self.assertEqual(envelope.collisions(), [])
        data.site_xmat[0] = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]]).ravel()
        data.site_xpos[0, 0] = .18
        self.assertTrue(np.allclose(envelope.transformed()[:, 0].min(), .17))
        self.assertTrue(envelope.collisions())
