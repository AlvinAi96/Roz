"""验证尺度、证据过期以及双臂隔离。"""

import unittest
import importlib.util
from types import SimpleNamespace


@unittest.skipUnless(importlib.util.find_spec("scipy"), "需要双臂依赖")
class ContactTests(unittest.TestCase):
    def test_plane(self):
        import numpy as np
        from roz_manipulation.contact import table
        from roz_dual.kinematics import AlohaArm

        cam = dict(
            rgb=np.zeros((100, 120, 3)),
            depth=np.full((100, 120), 640),
            extrinsic_cv=np.eye(4),
            intrinsic_cv=np.diag([100, 100, 1]),
        )
        arm = AlohaArm.__new__(AlohaArm)
        self.assertFalse(arm.in_workspace([0, 0, 0.68]))
        arm.calibrate(table(cam))
        self.assertTrue(arm.in_workspace([0, 0, 0.68]))
        self.assertFalse(arm.in_workspace([0, 0, 0.65]))
        cam["depth"][:90] = 0
        self.assertIsNone(table(cam))

    def test_opening(self):
        from roz_manipulation.contact import alignment

        rim = [[-0.02, 0, 0], [0.02, 0, 0], [0, 0.02, 0], [0, -0.02, 0]]
        self.assertTrue(alignment(rim + [[0, 0, 0.01]])["aligned"])
        self.assertFalse(alignment(rim + [[0.02, 0, 0.01]])["aligned"])
        with self.assertRaises(ValueError):
            alignment(rim + [None])

    def test_guard(self):
        from roz_dual.recovery import Recovery

        r = Recovery()
        c = SimpleNamespace(grips=lambda: dict(left=0, right=0))
        r.check(dict(op="move", side="left", relation="insert"), c, 0)
        r.check(dict(op="open", side="right"), c, 1)
        with self.assertRaises(ValueError):
            r.check(dict(op="move", left=[0, 0, 1, 0, 1]), c, 1)
        r.clearance["left"] = 2
        r.check(dict(op="open", side="left"), c, 2)
        with self.assertRaises(ValueError):
            r.check(dict(op="open", side="left"), c, 3)

    def test_local_rank(self):
        import numpy as np
        from roz_manipulation.contact import sections
        from roz_dual.recovery import Recovery

        uv = np.mgrid[-0.09:0.09:0.002, -0.03:0.03:0.002].reshape(2, -1).T
        p = np.column_stack((uv, np.full(len(uv), 0.8)))
        self.assertFalse(sections(p, 0, 0.04))
        rows = sections(p, 0, 0.09)
        r = Recovery()
        pose = r.rank("left", rows, 0.74)[0]["pose"]
        r.tried["left"].append(pose)
        import json

        json.dumps(r.rank("left", rows, 0.74))
        self.assertNotEqual(r.rank("left", rows, 0.74)[0]["pose"], pose)
        self.assertEqual(r.rank("right", rows, 0.74)[0]["pose"], pose)

    def test_guide_translation_and_missing_mark(self):
        import numpy as np
        from roz_dual.recovery import Recovery

        r = Recovery()
        xyz = np.array([0.2, 0.1, 0.8])
        arm = SimpleNamespace(fk=lambda q: (xyz, np.eye(3)))
        c = SimpleNamespace(
            grips=lambda: dict(right=0), arms={"right": arm}, read=lambda s: np.zeros(7)
        )
        with self.assertRaises(ValueError):
            r.guide(c, "right", [])
        r.mark([[0.3, 0.1, 0.8], [0.4, 0.1, 0.8]])
        first = r.guide(c, "right", [[0.22, 0.08, 0.8], [0.22, 0.12, 0.8]])
        self.assertFalse(first["aligned"])
        xyz[:] = first["insert_tcp"]
        self.assertTrue(r.guide(c, "right", [])["aligned"])
        xyz[1] += 0.02
        self.assertFalse(r.guide(c, "right", [])["aligned"])
        with self.assertRaises(ValueError):
            r.mark([[0.3, 0.1, 0.8], None])
        with self.assertRaises(ValueError):
            r.guide(c, "right", [])

    def test_slots_follow_object_heading(self):
        from roz_manipulation.contact import paired_slots

        slots = paired_slots([0, 0, 1], [0.3, 0.2, 0], [-1, 0])
        self.assertEqual(slots["left"], [0, -0.05])
        self.assertEqual(slots["right"], [0, 0.05])
        with self.assertRaises(ValueError):
            paired_slots([0, 0, 1], [0.3, 0.2, 0], [0, 0])

    def test_thread_preflight_holds_inactive_arm(self):
        import numpy as np
        from roz_dual.control import Control
        from roz_dual.recovery import Recovery

        rotation = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, -1.0], [-1.0, 0.0, 0.0]])
        arm = SimpleNamespace(
            fk=lambda q: (q[:3], rotation),
            frame=lambda p, t: rotation.copy(),
            in_workspace=lambda p: True,
            solve=lambda target, q, t: np.asarray(target[:3]),
            inverse=lambda p, r, q: p,
        )
        state = dict(left=np.array([-0.2, 0, 0.9, 1]), right=np.array([0.2, 0.1, 0.8, 0]))
        control = Control({s: arm for s in state}, state.__getitem__)
        r = Recovery()
        r.mark([[0.3, 0.1, 0.8], [0.4, 0.1, 0.8]])
        path, info = r.thread(control, "right", [[0.22, 0.08, 0.8], [0.22, 0.12, 0.8]])
        self.assertGreaterEqual(len(path), info["approach_steps"] + 6)
        for row in path:
            np.testing.assert_allclose(row[:4], state["left"])
            self.assertEqual(row[-1], 0)
        self.assertAlmostEqual(path[-1][4], 0.323)
        np.testing.assert_allclose(state["right"], [0.2, 0.1, 0.8, 0])

    def test_rim_requires_visible_interior_and_boundary(self):
        import numpy as np
        from roz_manipulation.contact import rim_bounds

        m = np.zeros((100, 140), bool)
        m[10:95, 10:130] = True
        d = np.full(m.shape, 800)
        d[15:90, 15:125] = 700
        cam = dict(depth=d, extrinsic_cv=np.eye(4), intrinsic_cv=np.diag([500, 500, 1]))
        obj = dict(span=[0.19, 0.134, 0.1], axis=0.0)
        self.assertIsNotNone(rim_bounds(cam, m, obj))
        d[:] = 800
        self.assertIsNone(rim_bounds(cam, m, obj))

    def test_rest_and_withdraw_preserve_hand(self):
        import numpy as np
        from roz_dual.control import Control
        from roz_dual.recovery import Recovery

        rot = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, -1.0], [-1.0, 0.0, 0.0]])
        arm = SimpleNamespace(
            fk=lambda q: (q[:3], rot),
            in_workspace=lambda p: True,
            solve=lambda target, q, t: np.asarray(target[:3]),
            inverse=lambda p, r, q: p,
        )
        state = dict(left=np.array([-0.2, 0, 0.9, 1]), right=np.array([0.2, 0.1, 0.8, 0]))
        control = Control({s: arm for s in state}, state.__getitem__)
        r = Recovery()
        r.remember(control, "right")
        path = r.rest(control, "right", [0.06, 0.05], 0)
        self.assertAlmostEqual(path[-1][6], 0.804)
        self.assertEqual(path[-1][-1], 0)
        with self.assertRaises(ValueError):
            r.withdraw(control, "right")
        self.assertGreater(r.withdraw(control, "left")[-1][2], 0.95)

    def test_normal_controls_alignment(self):
        import numpy as np
        from roz_dual.recovery import Recovery

        r = Recovery()
        r.mark([[0, 0, 0.8], [0.09, 0, 0.8]])
        c = SimpleNamespace(
            grips=lambda: dict(left=0),
            arms={"left": SimpleNamespace(fk=lambda q: (np.array([0.03, 0, 0.8]), np.eye(3)))},
            read=lambda s: np.zeros(7),
        )
        pair = [[0.03, -0.02, 0.8], [0.03, 0.02, 0.8]]
        aligned = r.guide(c, "left", pair + [[0.03, 0, 0.78], [0.03, 0, 0.82]])
        self.assertTrue(aligned["aligned"])
        tilted = r.guide(c, "left", pair + [[0.01, 0, 0.8], [0.05, 0, 0.8]])
        self.assertFalse(tilted["aligned"])
