"""开发夹具使用合成平面和点云，验证放置估计与实际评分分离。"""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from roz.tools.action.single.closed_place import release_candidates
from roz.tools.planning.common.placement_geometry import placement_candidates


class VisualReleaseTests(unittest.TestCase):
    def test_insufficient_footprint_is_advisory_only_in_visual_mode(self):
        grid = np.linspace(-0.04, 0.04, 21)
        x, y = np.meshgrid(grid, grid)
        surface = np.column_stack((x.ravel(), y.ravel(), np.zeros(x.size)))
        payload = surface * 2 + [0.15, 0.02, 0.12]
        runtime = SimpleNamespace(
            event=Mock(return_value={"id": 9}),
            measurements=SimpleNamespace(for_planning=lambda name: {"id": name}),
        )
        with patch(
            "roz.tools.perception.common.measurement.read_points",
            side_effect=[surface, payload] * 2,
        ):
            strict = placement_candidates(runtime, "ref", "item", "on")
            self.assertEqual(strict["status"], "UNKNOWN")
            runtime.visual_execution = True
            visual = placement_candidates(runtime, "ref", "item", "on")
        self.assertEqual(visual["status"], "PASS")
        self.assertEqual(visual["clearance_status"], "NOT_CHECKED")
        self.assertNotIn("placement_status", visual)
        np.testing.assert_allclose(visual["candidates"][0]["point_base_m"], [0, 0, 0], atol=1e-6)
        np.testing.assert_allclose(visual["footprint_center_base_m"], [0.15, 0.02])

    def test_missing_depth_does_not_invent_a_release_point(self):
        runtime = SimpleNamespace(
            visual_execution=True,
            event=Mock(return_value={"id": 10}),
            measurements=SimpleNamespace(for_planning=lambda name: {"id": name}),
        )
        with patch(
            "roz.tools.perception.common.measurement.read_points", return_value=np.zeros((4, 3))
        ):
            result = placement_candidates(runtime, "ref", "item", "on")
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["candidates"], [])


class RimClearanceTests(unittest.TestCase):
    """偏心夹持时，物体落点和夹爪位置不同。用平面、圆沿和遮挡验证两者。"""

    def setUp(self):
        self.origin = np.array([0.32, -0.19, 0.12])
        self.held = np.array([0.6, 0.3, 0.24])
        self.grip = np.array([0.012, -0.008, 0.01])
        self.proposal = dict(
            relation="on",
            clearance_status="NOT_CHECKED",
            reference_id="support",
            region={"height_m": self.origin[2], "margin_m": 0.006},
            footprint_center_base_m=self.held[:2],
            candidates=[{"point_base_m": self.origin + [0.015, 0, 0]}],
        )
        self.lookup = Mock(return_value={"candidate_id": "support"})
        self.runtime = SimpleNamespace(measurements=SimpleNamespace(for_planning=self.lookup))

    def support(self, angle=2 * np.pi, height=0.05, center=True):
        theta = np.linspace(0, angle, 80, endpoint=False)
        edge = np.column_stack((0.045 * np.cos(theta), 0.045 * np.sin(theta), theta * 0 + height))
        floor = np.tile([0.015, 0, 0], (32, 1))
        if center:
            floor[0] = 0
        return self.origin + np.vstack((edge, floor))

    def release(self, surface):
        with patch(
            "roz.tools.action.single.closed_place.read_points",
            side_effect=[np.tile(self.held, (32, 1)), surface],
        ):
            plans = release_candidates(
                self.runtime,
                {"candidate_id": "held"},
                {"eef": self.held + self.grip, "rotation": np.eye(3)},
                self.proposal,
            )
        return np.array([p["target_pose"]["position"] for p in plans]) - self.origin

    def test_measured_rim_preserves_grip_offset_and_both_clearances(self):
        positions = self.release(self.support())
        self.lookup.assert_called_once_with("support")
        np.testing.assert_allclose(positions, [[0.012, -0.008, 0.068], [0.012, -0.008, 0.080]])

    def test_occluded_center_only_adjusts_height(self):
        positions = self.release(self.support(center=False))
        np.testing.assert_allclose(positions[0], [0.027, -0.008, 0.068])

    def test_shallow_partial_or_off_target_rims_do_not_move_the_goal(self):
        for surface in [
            self.support(height=0),
            self.support(np.pi / 2),
            self.support() + [0.1, 0, 0],
        ]:
            np.testing.assert_allclose(self.release(surface)[0], [0.027, -0.008, 0.028])
        self.grip[2] = 0.075
        np.testing.assert_allclose(self.release(self.support())[0], [0.027, -0.008, 0.093])

    def test_inside_and_clearance_checked_proposals_use_existing_positions(self):
        for relation, status in [("inside", "NOT_CHECKED"), ("on", "PASS")]:
            self.proposal.update(relation=relation, clearance_status=status)
            np.testing.assert_allclose(self.release(self.support())[0], [0.027, -0.008, 0.028])
        self.lookup.assert_not_called()

    def test_stale_or_corrupt_measurement_is_not_treated_as_a_flat_surface(self):
        with self.assertRaisesRegex(ValueError, "digest"):
            self.release(ValueError("digest"))
        self.lookup.side_effect = ValueError("stale")
        with self.assertRaisesRegex(ValueError, "stale"):
            self.release(self.support())
