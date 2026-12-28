"""独立双臂边界。无可选依赖时仍可运行单臂测试。"""

import importlib.util
import unittest

from roz.benchmarks.robotwin.backend import start, task_names


class DualTests(unittest.TestCase):
    def test_reject_unknown_before_native_import(self):
        with self.assertRaises(ValueError):
            start("not-a-task", 0)

    def test_catalog_requires_both_files(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in (
                "envs",
                "description/task_instruction",
                "env_cfg/task_config",
            ):
                (root / folder).mkdir(parents=True)
            (root / "env_cfg/task_config/_eval_step_limit.yml").write_text(
                "alpha: 1\nbeta: 2\n../unsafe: 3\n"
            )
            (root / "envs/alpha.py").touch()
            (root / "description/task_instruction/alpha.json").touch()
            (root / "envs/beta.py").touch()
            self.assertEqual(task_names(root), ("alpha",))

    @unittest.skipUnless(
        all(importlib.util.find_spec(x) for x in ("numpy", "scipy")), "双臂数值依赖"
    )
    def test_pixel_to_world(self):
        import numpy as np
        from roz.benchmarks.robotwin.control import measure

        camera = dict(
            depth=np.array([[1000, 0], [500, 2000]]),
            intrinsic_cv=np.eye(3),
            extrinsic_cv=np.eye(4),
        )
        self.assertEqual(measure(camera, [[1, 1], [1, 0]]), [[2, 2, 2], None])
        with self.assertRaises(ValueError):
            measure(camera, [[-1, 0]])


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy", "scipy")), "双臂数值依赖")
class FeedbackTests(unittest.TestCase):
    def setUp(self):
        from roz.benchmarks.robotwin.control import Control
        import numpy as np

        class GenericArm:
            def in_workspace(self, point):
                return np.linalg.norm(point) < 2

            def fk(self, q):
                return q[:3], np.eye(3)

            def solve(self, target, current, tilt):
                return np.array(target[:3])

            def inverse(self, point, rotation, current):
                return point

        self.q = {
            "left": np.array([0.2, 0.0, 0.5, 1.0]),
            "right": np.array([0.4, 0.0, 0.6, 0.0]),
        }
        self.control = Control({s: GenericArm() for s in self.q}, self.q.__getitem__)

    def test_measured_origin_and_hold(self):
        import numpy as np

        cmds = self.control.plan({"left": [0.3, 0, 0.5, 0, 0], "right": []})
        self.assertGreater(len(cmds), 1)
        self.assertLessEqual(cmds[0][0], 0.226)
        for row in cmds:
            np.testing.assert_allclose(row[4:], self.q["right"])
        self.assertAlmostEqual(self.q["left"][0], 0.2)
        report, stop = self.control.tracking(cmds[-1])
        self.assertTrue(stop)
        self.assertEqual(report["left"]["error_mm"], 100)
        self.q["left"] = cmds[-1][:4]
        self.assertFalse(self.control.tracking(cmds[-1])[1])

    def test_reject_invalid_target(self):
        for bad in (
            [0, 0, 0, 0, 0, 90],
            [float("nan"), 0, 1, 0, 1],
            [4, 0, 1, 0, 1],
            [0.4, 0, 0.6, "horizontal", 1],
            None,
            0,
            [[1]] * 5,
            [0.4, 0, 0.6, 0, True],
        ):
            with self.assertRaises(ValueError):
                self.control.plan({"left": [0.3, 0, 0.5, 0, 1], "right": bad})
            self.assertIn("rejected", self.control.preview([{"right": bad}])[0])

    def test_instruction_is_only_official_text(self):
        import json
        from unittest.mock import patch
        from roz.benchmarks.robotwin.backend import instruction

        with patch(
            "pathlib.Path.read_text",
            return_value=json.dumps(
                dict(full_description="public", schema="hidden", seen=["other"])
            ),
        ):
            with patch("roz.benchmarks.robotwin.backend.task_names", return_value=("example",)):
                self.assertEqual(instruction("example"), "public")

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "图像依赖")
    def test_stop_remaining_steps(self):
        from roz.benchmarks.robotwin.episode import Episode
        from types import SimpleNamespace
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import numpy as np

        sent = []
        port = SimpleNamespace(
            control=self.control,
            steps=0,
            remaining_steps=1000,
            capture=lambda: dict(rgb=np.zeros((8, 8, 3), dtype=np.uint8)),
            submit=lambda x: sent.append(x),
        )
        with TemporaryDirectory() as d:
            episode = Episode(port, Path(d))
            _, info = episode.handle("dual", {"op": "move", "left": [0.45, 0, 0.5, 0, 0]})
            self.assertTrue(info["tracking_stop"])
            self.assertEqual(len(sent), 2)
            self.assertEqual(info["incident"]["code"], "TRACKING_ERROR")
            self.assertEqual(info["incident"]["executed_steps"], len(sent))
            self.assertNotIn("limits", info["incident"])
            port.remaining_steps = 1
            _, info = episode.handle("dual", {"op": "move", "left": [0.45, 0, 0.5, 0, 0]})
            self.assertEqual(info["incident"]["code"], "REQUEST_TOO_LONG")
            self.assertEqual(len(sent), 2)
            self.assertNotIn("native", info)

            # 用同一个控制器走策略入口，验证中断时后一条指令没有下发。
            from roz.runtime.policy import Policy
            from roz.benchmarks.robotwin.adapter import INTERFACE

            port.remaining_steps = 1000
            policy = Policy(INTERFACE, episode.handle, Path(d), "hybrid")
            policy.handle("robot", dict(command="observe", payload={}))
            # 读同一帧做批量检查，不再抓图或发运动指令。
            from unittest.mock import Mock

            episode.objects.inspect = Mock(return_value=[])
            camera = episode.camera
            before = len(sent)
            query = {"op": "inspect", "queries": [{"pixel": [2, 3]}]}
            response, output = policy.handle(
                "robot", dict(command="batch", payload={"calls": [query, query]})
            )
            self.assertEqual(len(output["results"]), 2)
            self.assertEqual(len(response["contentItems"]), 1)
            self.assertIs(episode.camera, camera)
            self.assertEqual(len(sent), before)
            move = "call({'op':'move','left':[0.45,0,0.5,0,0]})"
            _, output = policy.handle(
                "robot", dict(command="execute", payload={"code": move + "\n" + move})
            )
            self.assertTrue(output["stopped"])
            self.assertEqual(output["calls"], 1)
            self.assertEqual(output["last"]["incident"]["code"], "TRACKING_ERROR")
            self.assertEqual(len(sent), 4)

    def test_handover_guard(self):
        with self.assertRaises(ValueError):
            self.control.release("right")
        self.q["left"][-1] = 0
        (cmd,) = self.control.release("right")
        self.assertEqual((cmd[3], cmd[7]), (0, 1))
        self.assertEqual(self.q["right"][-1], 0)

    def test_preview_and_delayed_release(self):
        pair = {"right": [0.3, 0, 0.6, 0, 1]}
        results = self.control.preview([{"left": [6, 0, 0, 0, 1]}, pair])
        self.assertIn("rejected", results[0])
        path = self.control.plan(dict(pair, left=[]))
        self.assertEqual(len(path), results[1]["waypoints"])
        self.assertTrue(all(c[-1] == 0 for c in path[:-1]))
        self.assertEqual(path[-1][-1], 1)
        self.assertEqual(self.q["right"][-1], 0)

    def test_level_yaw_gives_horizontal_fingers_and_survives_wrist_flip(self):
        import numpy as np
        from roz.robots.aloha import AlohaArm, jaw_angles

        arm = AlohaArm.__new__(AlohaArm)
        arm.origin = np.eye(4)
        arm.chain = [(np.zeros(3), np.eye(3), None)]
        for point in ([0.3, 0.4, 0.7], [0.2, -0.5, 0.4], [-0.8, 0.1, 1]):
            self.assertIsNone(jaw_angles(arm.frame([*point, 0], 0)))
            for tilt in (15, 45, 75, 89, 91, 110, 120):
                rotation = arm.frame([*point, 35], tilt)
                self.assertAlmostEqual(rotation[2, 0], -np.cos(np.deg2rad(tilt)))
                self.assertGreater(np.dot(rotation[:2, 0], point[:2]), 0)
                self.assertAlmostEqual(np.linalg.det(rotation), 1)
                angles = jaw_angles(rotation)
                self.assertEqual(angles, jaw_angles(rotation @ np.diag([1, -1, -1])))
                level = arm.frame([*point, angles["level_yaw_deg"]], tilt)
                self.assertLess(abs(level[2, 1]), 0.004)
                np.testing.assert_allclose(rotation[:, 0], level[:, 0])

    def test_large_tilt_only_with_unchanged_closed_grip(self):
        import numpy as np

        before = self.q["right"].copy()
        for tilt in (76, 89, 91, 120):
            move = dict(left=[], right=[0.42, 0, 0.6, 0, 0, tilt])
            path = self.control.plan(move)
            self.assertEqual(len(path), self.control.preview([move])[0]["waypoints"])
            self.assertTrue(all(row[-1] == 0 for row in path))
        for side, grip, tilt in (
            ("left", 1, 105),
            ("left", 0, 105),
            ("right", 1, 105),
            ("right", 0.2, 105),
            ("right", 0, 89.9),
            ("right", 0, 90),
            ("right", 0, 90.1),
            ("right", 0, 121),
        ):
            target = {"left": [], "right": [], side: [0.4, 0, 0.6, 0, grip, tilt]}
            with self.assertRaises(ValueError):
                self.control.plan(target)
            self.assertIn("rejected", self.control.preview([target])[0])
        np.testing.assert_array_equal(self.q["right"], before)

    def test_shift_keeps_upward_tilt_and_singular_targets_are_rejected(self):
        import numpy as np
        from roz.functions.geometry.object_pose import level_target
        from roz.robots.aloha import AlohaArm

        arm = AlohaArm.__new__(AlohaArm)
        arm.origin = np.eye(4)
        arm.chain = [(np.zeros(3), np.eye(3), None)]
        rot = arm.frame([0.4, 0, 0.6, 20], 110)
        self.assertEqual(level_target(arm, rot, [0, 0.4, 0.6])[1], 75)
        yaw, tilt = level_target(arm, rot, [0, 0.4, 0.6], max_tilt=120)
        self.assertAlmostEqual(tilt, 110)
        self.assertAlmostEqual(yaw, 110)
        np.testing.assert_allclose(arm.frame([0, 0.4, 0.6, yaw], tilt)[2], rot[2])
        with self.assertRaises(ValueError):
            arm.frame([0, 0, 0.6, 0], 110)
        with self.assertRaises(ValueError):
            arm.frame([0.4, 0, 0.6, 10], 90)

    def test_level_holds_measured_roll_near_horizontal(self):
        import numpy as np
        from scipy.spatial.transform import Rotation
        from roz.functions.geometry.object_pose import level_target
        from roz.robots.aloha import AlohaArm

        arm = AlohaArm.__new__(AlohaArm)
        arm.origin = np.eye(4)
        arm.chain = [(np.zeros(3), np.eye(3), None)]
        for angle, safe in [(89.7, 89), (90.3, 91), (90, 89)]:
            # 从水平朝前的夹爪出发，保留明显的滚转。新目标在左侧。
            rot = Rotation.from_euler("y", 90 - angle, degrees=True).as_matrix()
            rot = rot @ Rotation.from_euler("x", 62, degrees=True).as_matrix()
            yaw, tilt = level_target(arm, rot, [0, 0.4, 0.6], max_tilt=120)
            self.assertEqual(tilt, safe)
            actual = arm.frame([0, 0.4, 0.6, yaw], tilt)
            expected = Rotation.from_euler("z", 90, degrees=True).as_matrix() @ rot
            error = np.degrees(Rotation.from_matrix(expected.T @ actual).magnitude())
            self.assertAlmostEqual(error, abs(safe - angle))
            self.assertEqual(level_target(arm, rot, [0, 0.4, 0.6])[1], 75)

    def test_preview_reports_only_requested_arm_and_preserves_joint_state(self):
        import numpy as np
        from scipy.spatial.transform import Rotation

        rot = Rotation.from_euler("x", 30, degrees=True).as_matrix()
        arm = self.control.arms["right"]
        arm.fk = lambda q: (q[:3], rot)
        before = self.q["right"].copy()
        pair = {"right": [0.4, 0, 0.6, 0, 1]}
        rejected, result = self.control.preview([{"right": [6, 0, 0, 0, 1]}, pair])
        self.assertEqual(set(rejected), {"rejected"})
        self.assertEqual(result["jaw"], {"right": {"slope_deg": 30, "level_yaw_deg": -90}})
        np.testing.assert_array_equal(self.q["right"], before)

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "图像依赖")
    def test_open_move_reports_measured_jaw_without_idle_arm(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        import numpy as np
        from scipy.spatial.transform import Rotation
        from roz.benchmarks.robotwin.episode import Episode

        self.q["right"][-1] = 1
        for side, arm in self.control.arms.items():
            arm.fk = lambda q: (
                q[:3],
                Rotation.from_euler("x", q[0] * 100, degrees=True).as_matrix(),
            )
        port = SimpleNamespace(
            control=self.control,
            steps=0,
            remaining_steps=100,
            capture=lambda: dict(rgb=np.zeros((8, 8, 3), dtype=np.uint8)),
            submit=lambda _: False,  # 关节仍在原位
        )
        with TemporaryDirectory() as tmp:
            response, _ = Episode(port, Path(tmp)).handle(
                "dual", {"op": "move", "left": [0.21, 0, 0.5, 0, 1]}
            )
        feedback = json.loads(response["contentItems"][0]["text"])["feedback"]
        self.assertEqual(feedback["left"]["jaw"]["slope_deg"], 20)
        self.assertNotIn("jaw", feedback["right"])

    def test_rotation_during_carry(self):
        import numpy as np
        from scipy.spatial.transform import Rotation
        from roz.benchmarks.robotwin.control import Control

        class Arm:
            def in_workspace(self, p):
                return True

            def fk(self, q):
                return q[:3], Rotation.from_euler("z", q[-1], degrees=True).as_matrix()

            def solve(self, target, q, tilt):
                return np.array(target)

            def inverse(self, p, r, q):
                return np.r_[p, Rotation.from_matrix(r).as_euler("xyz", degrees=True)[2]]

        c = Control({"left": Arm(), "right": Arm()}, lambda s: np.zeros(5))
        path = np.array(c.plan({"left": [0.12, 0, 0, 60, 0], "right": []}))
        self.assertGreaterEqual(len(path), 6)
        self.assertLessEqual(np.max(np.diff(path[:, 3])), 10.001)
        np.testing.assert_allclose(path[-1, :4], [0.12, 0, 0, 60])

    @unittest.skipUnless(importlib.util.find_spec("cv2"), "光流依赖")
    def test_visible_track_and_missing_depth(self):
        import numpy as np
        from roz.benchmarks.robotwin.vision import follow

        rgb = np.random.default_rng(7).integers(0, 256, (100, 100, 3), dtype=np.uint8)
        a = dict(
            rgb=rgb,
            depth=np.full((100, 100), 1000),
            intrinsic_cv=np.diag([100, 100, 1]),
            extrinsic_cv=np.eye(4),
        )
        b = dict(a, rgb=np.roll(rgb, 3, axis=1))
        result = follow(a, b, [[50, 50]])[0]
        self.assertEqual(result["pixel"], [53, 50])
        self.assertEqual(result["delta"], [0.03, 0, 0])
        self.assertEqual(follow(a, dict(b, depth=np.zeros((100, 100))), [[50, 50]]), [None])


class InitialStateTests(unittest.TestCase):
    def test_first_stable_only(self):
        from unittest.mock import patch
        from roz.benchmarks.robotwin.backend import UnstableSetup, first_stable

        skipped = []
        env = object()
        with patch(
            "roz.benchmarks.robotwin.backend.start", side_effect=[UnstableSetup("motion"), env]
        ) as start:
            self.assertEqual(first_stable("task", 8, skipped), (env, 9))
            self.assertEqual([c.args for c in start.call_args_list], [("task", 8), ("task", 9)])
        self.assertEqual(skipped, [{"seed": 8, "reason": "motion"}])

    def test_stop_on_other_error_or_exhaustion(self):
        from unittest.mock import patch
        from roz.benchmarks.robotwin.backend import UnstableSetup, first_stable

        for error, expected in [(RuntimeError("asset"), 1), (UnstableSetup("motion"), 50)]:
            skipped = []
            with (
                patch("roz.benchmarks.robotwin.backend.start", side_effect=error) as start,
                patch("gc.collect"),
                patch("builtins.print"),
            ):
                with self.assertRaises(RuntimeError):
                    first_stable("task", 2, skipped)
                self.assertEqual(start.call_count, expected)
                self.assertEqual(len(skipped), 0 if expected == 1 else 50)
