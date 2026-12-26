"""开发夹具使用合成平面和点云，验证放置估计与实际评分分离。"""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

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
