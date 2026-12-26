import unittest

from roz.tools.action.single.visual_descent import margin_only_warning


class VisualDescentWarningTests(unittest.TestCase):
    def test_only_shallow_finger_margin_can_reobserve(self):
        reading = {
            "source": "RGB-D 占用体素内实测点",
            "robot_geom": "gripper0_finger1_collision",
            "uncertainty_m": 0.008,
            "penetration_m": 0.0003,
        }
        self.assertTrue(margin_only_warning({"contacts": [reading]}))
        for change in (
            {"penetration_m": 0.003},
            {"penetration_m": 0.0081},
            {"robot_geom": "robot0_link6_collision"},
            {"source": "随动包络与实测障碍相交"},
        ):
            with self.subTest(change=change):
                self.assertFalse(
                    margin_only_warning({"contacts": [reading, {**reading, **change}]})
                )
        self.assertFalse(margin_only_warning({"contacts": []}))
