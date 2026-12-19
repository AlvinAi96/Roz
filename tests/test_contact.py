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
