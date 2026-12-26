"""指定目标只能与指面轻触，不能替手掌、指背或其他物体放行。"""

import unittest
from types import SimpleNamespace

import numpy as np

from roz.tools.planning.single.approach import finger_contact


class ContactTests(unittest.TestCase):
    def test_only_selected_points_against_inner_finger(self):
        names = ["gripper0_finger1_pad_collision", "gripper0_hand_collision"]
        hardware = SimpleNamespace(
            site=0,
            data=SimpleNamespace(site_xpos=np.zeros((1, 3)), site_xmat=np.eye(3).reshape(1, 9)),
        )
        world = SimpleNamespace(
            contact_region={"candidate_id": "test"},
            contact_points=[True, False, True],
            points=np.array([[0.03, 0, 0], [0.03, 0, 0], [0.05, 0, 0]]),
            hardware=hardware,
            model=SimpleNamespace(geom=lambda i: SimpleNamespace(name=names[i])),
            data=SimpleNamespace(geom_xpos=np.array([[0.04, 0, 0], [0.05, 0, 0]])),
        )
        self.assertTrue(finger_contact(world, 0, 0, 0.0))
        self.assertFalse(finger_contact(world, 0, 0, -0.002))
        self.assertFalse(finger_contact(world, 0, 1, 0.0))
        self.assertFalse(finger_contact(world, 0, 2, 0.0))
        self.assertFalse(finger_contact(world, 1, 0, 0.0))
        world.points = np.array([[-0.0001, 0, 0], [-0.0001, 0, 0], [-0.002, 0, 0]])
        self.assertFalse(finger_contact(world, 0, 0, 0.007))
        world.contact_region = {"grip_patch_local": [[0, 0, 0]]}
        self.assertTrue(finger_contact(world, 0, 0, 0.007))
        self.assertFalse(finger_contact(world, 0, 0, -0.0001))
        self.assertFalse(finger_contact(world, 0, 1, 0.007))
        self.assertFalse(finger_contact(world, 0, 2, 0.007))
        self.assertFalse(finger_contact(world, 1, 0, 0.007))
        world.contact_region = None
        self.assertFalse(finger_contact(world, 0, 0, 0.0))
