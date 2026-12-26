"""用旋转容器与受控点云检查几何边界、时序和观测失效。"""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from roz.tools.perception.common.basket import fit_opening
from roz.tools.verification.common.checks import evaluate
from roz.tools.verification.common.place_check import check_place
from roz.tools.planning.common.placement_geometry import recheck_support_surface


def container():
    a = 0.47
    axes = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    edge = np.linspace(-1, 1, 100)
    side = np.ones_like(edge)
    xy = np.concatenate(
        [
            np.column_stack((u, v))
            for u, v in [(side, edge), (-side, edge), (edge, side), (edge, -side)]
        ]
    )
    xy = (xy * [0.08, 0.06]) @ axes.T + [0.42, 0.3]
    return np.vstack([np.column_stack((xy, np.full(len(xy), z))) for z in (0.14, 0.06)])


class PlaceTests(unittest.TestCase):
    def setUp(self):
        self.basket = container()
        self.target = np.tile([0.42, 0.3, 0.08], (80, 1))
        m = SimpleNamespace(outcomes={}, observations={}, candidates={})
        self.runtime = SimpleNamespace(
            measurements=m, branch="main", scene_revision=10, event=lambda *args, **kw: {"id": 23}
        )
        for name, step in [("a", 2), ("b", 10), ("bin", 10)]:
            m.candidates[name] = dict(
                obs_id=name,
                quality={"usable_3d": True},
                target="basket" if name == "bin" else "can",
                matches=1,
                visible_reference=[0.42, 0.3, 0.08],
            )
            m.observations[name] = dict(
                branch="main",
                env_step=step,
                scene_revision=step,
                camera="front",
                calibration=dict(
                    world_rotation=np.eye(3).tolist(),
                    world_position=[0, 0, 0],
                    T_base_from_camera=np.eye(4).tolist(),
                ),
                proprioception=dict(eef=[0, 0, 0.2], gripper_qpos=[0.04, -0.04]),
            )

    def run_check(self):
        with patch(
            "roz.tools.verification.common.place_check.read_points",
            side_effect=lambda r, i: self.basket if i["target"] == "basket" else self.target,
        ):
            return check_place(self.runtime, "a", "b", "bin")["status"]

    def test_rectangular_rotated_opening_and_occlusion(self):
        self.assertTrue(
            np.allclose(fit_opening(self.basket)["center_base_m"], [0.42, 0.3, 0.14], atol=0.002)
        )
        with self.assertRaises(ValueError):
            fit_opening(self.basket[100:])
        with self.assertRaises(ValueError):
            fit_opening(np.vstack([self.basket, np.tile([0.42, 0.3, 0.14], (200, 1))]))

    def test_inside_outside_and_above(self):
        predicate = {"kind": "place_check"}
        self.assertEqual(evaluate(self.runtime, predicate).status, "NOT_CHECKED")
        self.assertEqual(self.run_check(), "PASS")
        postcondition = evaluate(self.runtime, predicate)
        self.assertEqual(postcondition.status, "PASS")
        self.assertEqual(postcondition.evidence["task_target_identity"], "NOT_CHECKED")
        self.target[:, 2] = 0.16
        self.assertEqual(self.run_check(), "UNKNOWN")
        self.target[:, 0] = 0.6
        self.assertEqual(self.run_check(), "FAIL")
        self.runtime.scene_revision += 1
        self.assertEqual(evaluate(self.runtime, predicate).status, "UNKNOWN")
        self.assertEqual(self.run_check(), "UNKNOWN")

    def test_unsettled_or_closed(self):
        self.runtime.measurements.candidates["a"]["visible_reference"][0] += 0.01
        self.assertEqual(self.run_check(), "UNKNOWN")
        self.runtime.measurements.candidates["a"]["visible_reference"][0] = 0.42
        self.runtime.measurements.observations["b"]["proprioception"]["gripper_qpos"] = [
            0.028,
            -0.028,
        ]
        self.assertEqual(self.run_check(), "UNKNOWN")

    def test_previous_support_requires_visible_points_and_no_contradictory_depth(self):
        calibration = dict(T_base_from_camera=np.eye(4), intrinsics=np.eye(3))
        rows, cols = np.indices((10, 10))
        points = np.column_stack((cols.ravel() + 0.5, rows.ravel() + 0.5, np.ones(100)))
        depth = np.ones((10, 10))
        frame = dict(metadata=dict(calibration=calibration), depth=depth)
        depth[:6] = 0.8
        self.assertEqual(
            recheck_support_surface(points, frame),
            {"confirmed_fraction": 0.4, "occluded_fraction": 0.6},
        )
        depth[0, :3] = 1.02
        self.assertIsNone(recheck_support_surface(points, frame))
        depth[:, :] = 0.8
        self.assertIsNone(recheck_support_surface(points, frame))
