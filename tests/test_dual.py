"""独立双臂边界。无可选依赖时仍可运行单臂测试。"""

import importlib.util
import unittest

from roz_dual.backend import start, TASKS


class DualTests(unittest.TestCase):
    def test_reject_unknown_before_native_import(self):
        with self.assertRaises(ValueError):
            start("not-a-task", 0)
        self.assertEqual(len(TASKS), 4)

    @unittest.skipUnless(
        all(importlib.util.find_spec(x) for x in ("numpy", "scipy")), "双臂数值依赖"
    )
    def test_pixel_to_world(self):
        import numpy as np
        from roz_dual.control import measure

        camera = dict(
            depth=np.array([[1000, 0], [500, 2000]]), intrinsic_cv=np.eye(3), extrinsic_cv=np.eye(4)
        )
        self.assertEqual(measure(camera, [[1, 1], [1, 0]]), [[2, 2, 2], None])
        with self.assertRaises(ValueError):
            measure(camera, [[-1, 0]])
