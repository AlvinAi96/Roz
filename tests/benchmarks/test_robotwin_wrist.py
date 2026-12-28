"""用合成深度图和已知腕部轨迹测试移动前检查。"""

import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy", "scipy")), "双臂数值依赖")
class WristTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from roz.robots.aloha import AlohaArm
        from roz.benchmarks.robotwin.control import Control

        class Arm(AlohaArm):
            def __init__(self):
                self.bias = 0.12

            def fk(self, q):
                return q[:3], np.array([[0, 1, 0], [0, 0, -1], [-1, 0, 0]], float)

            def solve(self, target, current, tilt):
                return np.r_[target[:3], 0, 0, 0]

            def inverse(self, point, rotation, current):
                return np.r_[point, 0, 0, 0]

        self.q = {
            "left": np.array([-0.23, 0, 0.516, 0, 0, 0, 1]),
            "right": np.array([0.38, 0.2, 0.516, 0, 0, 0, 1]),
        }
        self.control = Control({s: Arm() for s in self.q}, self.q.__getitem__)
        # 头部相机朝下。台面高 0.4 m，画面中央的凸起正好挡在腕部而非指尖。
        self.camera = dict(
            rgb=np.zeros((201, 201, 3), dtype=np.uint8),
            depth=np.full((201, 201), 1200, dtype=np.uint16),
            intrinsic_cv=np.array([[500, 0, 100], [0, 500, 100], [0, 0, 1]]),
            extrinsic_cv=np.array([[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, 1.6]]),
        )
        self.camera["depth"][90:111, 80:121] = 1000
        self.pair = dict(left=[0.11, 0, 0.516, 0, 1], right=[])

    def probe(self, camera, pair=None):
        return self.control.preview([pair or self.pair], camera)[0].get("rejected")

    def test_preview_invariant_to_private_fields_and_depth_rounding(self):
        event = self.probe(self.camera)
        self.assertEqual(event["code"], "VISIBLE_WRIST_PATH")
        self.assertEqual((event["arm"], event["executed_steps"]), ("left", 0))
        self.assertAlmostEqual(event["wrist_xyz"][2], 0.6)
        for offset in (-2, 0, 2):
            # 不访问、也不回传这些字段。
            camera = dict(self.camera, depth=self.camera["depth"].astype(float) + offset)
            camera.update(task_id=object(), reward=object(), contact=object(), pose=object())
            self.assertEqual(self.probe(camera), event)
        self.assertEqual(
            self.probe(self.camera, dict(self.pair, left=[0.11, 0, 0.516, 0, 0])), event
        )
        self.assertEqual(self.q["left"][0], -0.23)

    def test_ignore_missing_edge_noise_finger_contact_and_carry(self):
        import numpy as np

        self.assertIsNone(self.probe(None))
        self.assertIsNone(self.probe({}))
        self.assertIsNone(self.probe(dict(self.camera, intrinsic_cv=np.zeros((3, 3)))))
        for z in (0, 1084):
            depth = np.full((201, 201), z, float)
            depth[100, :] = 1000
            self.assertIsNone(self.probe(dict(self.camera, depth=depth)))
        self.q["left"][-1] = 0
        self.assertIsNone(self.probe(self.camera))

    def test_ignore_initial_hand_and_allow_detour(self):
        self.q["right"][:3] = [0, 0, 0.516]
        self.assertIsNone(self.probe(self.camera))
        self.q["right"][:3] = [0.38, 0.2, 0.516]
        alternate = dict(left=[0.11, 0, 0.75, 0, 1])
        paths = self.control.preview([self.pair, alternate], self.camera)
        self.assertIn("rejected", paths[0])
        self.assertIn("waypoints", paths[1])

    def test_budget_first_then_stop_both_arms_and_program(self):
        from roz.benchmarks.robotwin.adapter import INTERFACE
        from roz.benchmarks.robotwin.episode import Episode
        from roz.runtime.policy import Policy

        sent = []
        port = SimpleNamespace(
            control=self.control,
            remaining_steps=1,
            steps=0,
            submit=sent.append,
            capture=lambda: self.camera,
        )
        op = dict(op="move", left=self.pair["left"], right=[0.39, 0.22, 0.56, 0, 1])
        with TemporaryDirectory() as d:
            ep = Episode(port, Path(d))
            policy = Policy(INTERFACE, ep.handle, Path(d), "hybrid")
            policy.handle("robot", dict(command="observe", payload={}))
            _, r = ep.handle("dual", op)
            self.assertEqual(r["incident"]["code"], "REQUEST_TOO_LONG")
            port.remaining_steps = 100
            _, paths = ep.handle("dual", dict(op="preview", candidates=[self.pair]))
            code = f"call({op})\ncall({{'op':'open','side':'right'}})"
            _, r = policy.handle("robot", dict(command="execute", payload={"code": code}))
            self.assertTrue(r["stopped"])
            self.assertEqual(r["calls"], 1)
            self.assertEqual(r["last"]["incident"], paths["paths"][0]["rejected"])
            self.assertEqual(r["last"]["executed_steps"], 0)
            self.assertEqual(sent, [])
            self.assertFalse(ep.closed)
