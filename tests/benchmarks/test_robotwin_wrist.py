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

    def downward(self):
        # 手腕能通过，斜着下探时指尖会扫过两指中间的凸起。
        self.q["left"][2] = 0.64
        self.camera["depth"][:] = 1200
        self.camera["depth"][90:111, 90:111] = 1060
        return dict(left=[0, 0, 0.516, 0, 1], right=[])

    def test_sweep_reroutes_before_execution_and_rechecks_budget(self):
        import numpy as np
        from roz.benchmarks.robotwin.episode import Episode

        goals = self.downward()
        direct = self.control.plan(goals)
        preview = self.control.preview([goals], self.camera)[0]
        self.assertEqual(preview["via_xyz"], [0, 0, 0.576])
        self.assertGreater(preview["waypoints"], len(direct))
        camera = dict(
            self.camera, reward=object(), pose=object(), contact=object(), task_id=object()
        )
        self.assertEqual(preview, self.control.preview([goals], camera)[0])
        sent = []

        def submit(action):
            sent.append(action)
            self.q.update(zip(("left", "right"), np.split(action, 2)))

        port = SimpleNamespace(
            control=self.control,
            remaining_steps=len(direct),
            steps=0,
            submit=submit,
            capture=lambda: self.camera,
        )
        with TemporaryDirectory() as d:
            ep = Episode(port, Path(d))
            ep.camera = self.camera
            op = dict(op="move", **goals)
            _, short = ep.handle("dual", op)
            self.assertEqual(short["incident"]["code"], "REQUEST_TOO_LONG")
            self.assertEqual(sent, [])
            port.remaining_steps = preview["waypoints"]
            _, full = ep.handle("dual", op)
        self.assertEqual(full["via_xyz"], preview["via_xyz"])
        self.assertEqual(len(sent), preview["waypoints"])
        self.assertTrue(any(np.allclose(p[:3], preview["via_xyz"]) for p in sent))
        np.testing.assert_allclose(sent[-1], direct[-1])
        for p in sent:
            self.assertEqual(p[6], 1)
            np.testing.assert_equal(p[7:], direct[0][7:])

    def test_sweep_does_not_redirect_other_actions(self):
        pair = self.downward()
        targets = [
            dict(pair, right=[0.39, 0.21, 0.52, 0, 1]),
            dict(pair, left=[0, 0, 0.516, 0, 0]),
            dict(pair, left=[0, 0, 0.516, 0, 1, 15]),
        ]
        for goals, path in zip(targets, self.control.preview(targets, self.camera)):
            self.assertEqual(path["waypoints"], len(self.control.plan(goals)))
            self.assertNotIn("via_xyz", path)
        for camera in (None, {}, dict(self.camera, depth=self.camera["depth"] * 0)):
            self.assertNotIn("via_xyz", self.control.preview([pair], camera)[0])

    def test_tilted_entry_advances_along_requested_axis_with_the_other_hand_open(self):
        import numpy as np
        from roz.benchmarks.robotwin.control import approach

        # 左手斜着接近凸起，右手向空处移动。两个目标都给定了开度和倾角。
        sin, cos = np.sin(np.deg2rad(60)), np.cos(np.deg2rad(60))
        rotation = np.array([[0, 1, 0], [sin, 0, -cos], [-cos, 0, -sin]])
        self.control.arms["left"].fk = lambda q: (q[:3], rotation)
        self.q["left"][:3] = [-0.17, -0.218, 0.646]
        pair = dict(left=[0, 0, 0.516, 0, 1, 60], right=[0.32, 0.16, 0.506, 0, 1, 0])
        depth = self.camera["depth"]
        depth[:] = 1200
        depth[99:112, 90:111] = 1060
        direct = self.control.plan(pair)
        for noise in (-2, 0, 2):
            camera = dict(self.camera, depth=depth.astype(float) + noise)
            planned = self.control.preview([pair], camera)[0]
            path, event, route = approach(self.control, camera, pair, direct)
            self.assertIsNone(event)
            self.assertEqual(planned["via_arm"], "left")
            self.assertEqual(planned["via_xyz"], route["via_xyz"])
            self.assertEqual(planned["waypoints"], len(path))
            delta = np.subtract(pair["left"][:3], route["via_xyz"])
            np.testing.assert_allclose(delta / np.linalg.norm(delta), rotation[:, 0], atol=0.002)
            via = next(i for i, p in enumerate(path) if np.allclose(p[:3], route["via_xyz"]))
            self.assertLess(via, len(path) - 1)
            for q in path[via:]:
                np.testing.assert_array_equal(q[7:], direct[-1][7:])
            np.testing.assert_allclose(path[-1], direct[-1])
            self.assertTrue(all(q[6] == q[-1] == 1 for q in path))

        # 另一只手在携物或准备改变开度时，保持原同步动作。
        for current, target in ((0, 0), (0, 1), (1, 0)):
            self.q["right"][-1] = current
            pair["right"][4] = target
            planned = self.control.preview([pair], self.camera)[0]
            self.assertNotIn("via_xyz", planned)
            self.assertEqual(planned["waypoints"], len(self.control.plan(pair)))

    def test_sweep_detour_unreachable_or_blocked_stays_put(self):
        from unittest.mock import patch

        goals = self.downward()
        arm = self.control.arms["left"]
        with patch.object(arm, "in_workspace", side_effect=lambda p: p[2] < 0.56):
            event = self.probe(self.camera, goals)
        self.assertEqual(event["code"], "VISIBLE_FINGER_SWEEP")
        self.assertEqual(event["executed_steps"], 0)
        # 中转路径上还有一个独立凸起，会挡住腕部。
        self.camera["depth"][90:111, 42:57] = 906
        self.assertEqual(self.probe(self.camera, goals), event)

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
