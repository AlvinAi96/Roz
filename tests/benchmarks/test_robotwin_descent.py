"""用固定相机、合成前景和可控关节验证下降检查。"""

import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy", "scipy")), "双臂数值依赖")
class DescentTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from roz.robots.aloha import AlohaArm
        from roz.benchmarks.robotwin.control import Control

        class VerticalArm(AlohaArm):
            def __init__(self):
                self.rotation = np.array([[0, 1, 0], [0, 0, -1], [-1, 0, 0]], float)

            def fk(self, q):
                return q[:3], self.rotation

            def solve(self, target, current, tilt):
                return np.r_[target[:3], 0, 0, 0]

            def inverse(self, xyz, goal, current):
                return np.r_[xyz, 0, 0, 0]

        self.q = {s: np.array([0, 0, 0.622, 0, 0, 0, 0]) for s in ("left", "right")}
        self.control = Control({s: VerticalArm() for s in self.q}, self.q.__getitem__)
        # 相机朝下。平面高 550 mm，TCP 高 622 mm，指尖多伸出 36 mm。
        self.before = dict(
            depth=np.full((101, 101), 1000, dtype=np.uint16),
            intrinsic_cv=np.array([[500, 0, 50], [0, 500, 50], [0, 0, 1]]),
            extrinsic_cv=np.array([[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, 1.55]]),
            rgb=np.zeros((101, 101, 3), dtype=np.uint8),
        )
        self.now = {k: v.copy() for k, v in self.before.items()}
        self.now["depth"][40:61, 40:61] = 930

    def predict(self, side="left", target=(0, 0, 0.562)):
        from roz.benchmarks.robotwin.checks.descent import limit_descent
        from roz.functions.geometry.object_pose import shift

        path = shift(self.control, side, target)
        return limit_descent(self.control, side, path, self.before, self.now)[1]

    def test_public_surface_only(self):
        import numpy as np
        from roz.functions.geometry.object_pose import shift
        from roz.benchmarks.robotwin.checks.descent import limit_descent

        for side in self.q:
            path = shift(self.control, side, [0, 0, 0.562])
            rows, event = limit_descent(self.control, side, path, self.before, self.now)
            self.assertEqual(
                event.evidence, dict(arm=side, drop_mm=40, clearance_mm=36, executed_steps=2)
            )
            hidden = dict(reward=1, object_pose=object(), contact=object(), task_id="hidden")
            changed, again = limit_descent(
                self.control,
                side,
                path,
                dict(self.before, success=object()),
                dict(self.now, **hidden),
            )
            np.testing.assert_array_equal(rows, changed)
            self.assertEqual(again, event)
        # 只改变公开深度，两帧的支撑面都降低，允许同一路径通过。
        self.before["depth"][:] = 1100
        self.now["depth"][self.now["depth"] == 1000] = 1100
        self.assertIsNone(self.predict())

    def test_non_vertical_and_single_steps_unchanged(self):
        for point in ([0, 0, 0.68], [0, 0, 0.602], [0, 0.03, 0.56]):
            self.assertIsNone(self.predict(target=point))

    def test_isolated_depth_matches_inside_moving_foreground_are_not_support(self):
        # 前景移动时，少数像素刚好读到相似深度。周围的测距都变了。
        for frame in (self.before, self.now):
            frame["depth"][42:60:3, 42:60:3] = 942
        self.assertEqual(self.predict().evidence["clearance_mm"], 36)
        # 同样的距离，若有一整块持续可见的凸起，仍应在运动前拦截。
        for frame in (self.before, self.now):
            frame["depth"][43:58, 71:80] = 942
        hit = self.predict()
        self.assertLess(hit.evidence["clearance_mm"], 0)
        self.assertEqual(hit.evidence["executed_steps"], 0)

    def test_surface_in_finger_sweep_can_stop_before_first_step(self):
        # 模拟仅在张爪行程中会遇到的凸边，始终在画面中可见。
        for frame in (self.before, self.now):
            frame["depth"][43:58, 71:80] = 980
        hit = self.predict()
        self.assertEqual(hit.evidence["clearance_mm"], 16)
        self.assertEqual(hit.evidence["executed_steps"], 0)
        # 拿走这一小片上的深度证据，恢复平面余量。
        self.now["depth"][43:58, 71:80] = 0
        self.assertEqual(self.predict().evidence["clearance_mm"], 36)

    def test_incomplete_or_inconsistent_input_is_unknown(self):
        import numpy as np

        for field, value in [
            ("depth", self.before["depth"]),
            ("depth", np.zeros((101, 101))),
            ("depth", np.full((101, 101), np.nan)),
            ("depth", np.ones((10, 10))),
            ("extrinsic_cv", np.eye(4)),
        ]:
            with patch.dict(self.now, {field: value}):
                self.assertIsNone(self.predict())
        self.before = None
        self.assertIsNone(self.predict())

    def test_exact_threshold_uses_unrounded_values(self):
        from roz.functions.geometry.object_pose import shift
        from roz.benchmarks.robotwin.checks.descent import limit_descent

        path = shift(self.control, "left", [0, 0, 0.562])
        last_drop = float(self.q["left"][2] - path[-1][2])
        for gap, stopped in ((last_drop, False), (last_drop - 1e-8, True)):
            with patch("roz.benchmarks.robotwin.vision.visible_clearance", return_value=gap):
                _, event = limit_descent(self.control, "left", path, self.before, self.now)
                self.assertEqual(bool(event), stopped)

    def test_clipped_step_stays_inside_gap_and_preserves_the_other_arm(self):
        import numpy as np
        from roz.functions.geometry.object_pose import shift
        from roz.benchmarks.robotwin.checks.descent import limit_descent

        for side, start in (("left", 0), ("right", 7)):
            self.q[side][-1] = 0.12
            path = shift(self.control, side, [0, 0, 0.562])
            original = np.array(path)
            first = self.q[side][2] - path[0][start + 2]
            # 首步已越界时原地停。恰好有一个完整路点时不重复该步。
            for gap, count in ((0.016, 0), (first, 1), (0.036, 2), (0.059, 3)):
                with patch("roz.benchmarks.robotwin.vision.visible_clearance", return_value=gap):
                    rows, event = limit_descent(self.control, side, path, self.before, self.now)
                    self.assertEqual(event.evidence["executed_steps"], count)
                    self.assertEqual(len(rows), count)
                    np.testing.assert_array_equal(path, original)
                    if count:
                        drop = self.q[side][2] - rows[-1][start + 2]
                        self.assertLessEqual(drop, gap)
                        self.assertAlmostEqual(drop, gap, delta=0.00001)
                        self.assertEqual(rows[-1][start + 6], 0.12)
                        other = slice(7 - start, 14 - start)
                        np.testing.assert_array_equal(rows[-1][other], original[0][other])

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "图像依赖")
    def test_tracking_failure_supersedes_planned_shortening(self):
        from roz.benchmarks.robotwin.episode import Episode

        sent = []
        port = SimpleNamespace(
            control=self.control,
            steps=0,
            remaining_steps=10,
            submit=sent.append,
            capture=lambda: self.now,
        )
        with TemporaryDirectory() as d:
            episode = Episode(port, Path(d))
            episode.before_motion = self.before
            episode.camera = self.now
            # 不更新编码器，第二步的实测误差超过跟踪阈值。
            _, reply = episode.handle("dual", dict(op="shift", side="left", point=[0, 0, 0.562]))
            self.assertEqual(len(sent), 2)
            self.assertEqual(reply["incident"]["code"], "TRACKING_ERROR")
            self.assertNotIn("DESCENT_CLEARANCE", Path(d, "events.jsonl").read_text())

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "图像依赖")
    def test_program_stops_before_crossing_and_does_not_open(self):
        from roz.benchmarks.robotwin.episode import Episode
        from roz.benchmarks.robotwin.adapter import INTERFACE
        from roz.runtime.policy import Policy

        sent = []

        def submit(row):
            sent.append(row)
            self.q["left"][:] = row[:7]
            self.q["right"][:] = row[7:]
            port.steps += 1
            return False

        port = SimpleNamespace(
            control=self.control,
            steps=0,
            remaining_steps=20,
            submit=submit,
            capture=lambda: self.now if sent else self.before,
        )
        with TemporaryDirectory() as d:
            episode = Episode(port, Path(d))
            policy = Policy(INTERFACE, episode.handle, Path(d), "hybrid")
            policy.handle("robot", dict(command="observe", payload={}))
            self.q["left"][0] = 0.12
            episode.handle("dual", dict(op="shift", side="left", point=[0, 0, 0.622]))
            # 查看同一场景不会丢失刚才运动前的可见表面。
            episode.handle("dual", dict(op="look"))
            start = len(sent)
            motion = dict(op="shift", side="left", point=[0, 0, 0.562])
            port.remaining_steps = 2
            _, reply = episode.handle("dual", motion)
            self.assertEqual(reply["incident"]["code"], "REQUEST_TOO_LONG")
            self.assertEqual(len(sent), start)
            port.remaining_steps = 10
            code = f"call({motion})\ncall({{'op':'open','side':'left'}})"
            _, output = policy.handle("robot", dict(command="execute", payload={"code": code}))
            self.assertTrue(output["stopped"])
            self.assertEqual(output["calls"], 1)
            receipt = output["last"]["incident"]
            self.assertEqual(receipt["code"], "DESCENT_CLEARANCE")
            self.assertEqual(receipt["executed_steps"], 2)
            self.assertEqual(len(sent), start + 2)
            self.assertAlmostEqual(sent[-1][2], 0.586, delta=0.00001)
            self.assertEqual(self.control.grips()["left"], 0)
            self.assertFalse(episode.closed)
