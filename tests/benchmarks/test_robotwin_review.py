import unittest
from unittest.mock import Mock
from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util


@unittest.skipUnless(
    all(importlib.util.find_spec(n) for n in ("scipy", "PIL", "numpy")), "双臂依赖"
)
class ReviewTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from roz.benchmarks.robotwin.episode import Episode

        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.port = Mock(steps=0, remaining_steps=1000)
        self.port.capture.return_value = dict(rgb=np.zeros((8, 8, 3), dtype=np.uint8))
        self.control = self.port.control
        self.control.grips.return_value = dict(left=0.0, right=1.0)
        self.control.state.return_value = dict(left=[-0.3, -0.2, 0.9], right=[0.3, -0.2, 0.9])
        self.control.arms = dict(left=Mock(), right=Mock())
        self.control.read.return_value = np.zeros(7)
        for arm in self.control.arms.values():
            arm.fk.return_value = np.zeros(3), np.diag([1.0, -1.0, -1.0])[:, [2, 1, 0]]
        self.ep = Episode(self.port, Path(self.tmp.name))

    def finish(self):
        return self.ep.handle("dual", {"op": "finish"})[1]

    @unittest.skipUnless(importlib.util.find_spec("cv2"), "视觉依赖")
    def test_rim_measurement_is_read_only_in_all_modes(self):
        import numpy as np
        from roz.benchmarks.robotwin.adapter import INTERFACE
        from roz.runtime.policy import Policy

        v, u = np.indices((161, 161)) - 80
        radius = np.hypot(v, u)
        self.port.capture.return_value = dict(
            rgb=np.zeros((161, 161, 3), np.uint8),
            depth=np.where((radius > 50) & (radius < 55), 900, 1000),
            intrinsic_cv=np.array([[1000, 0, 80], [0, 1000, 80], [0, 0, 1]]),
            extrinsic_cv=np.diag([1, -1, -1, 1]),
        )
        query = dict(op="measure_rim", pixels=[[0, 0], [160, 160]])
        policy = Policy(INTERFACE, self.ep.handle, Path(self.tmp.name), "hybrid")

        def invoke(command, payload):
            return policy.handle("robot", dict(command=command, payload=payload))[1]

        invoke("observe", {})
        one = invoke("tool", query)
        self.assertIn("rim", one)
        self.assertEqual(invoke("batch", dict(calls=[query]))["results"][0]["rim"], one["rim"])
        self.assertEqual(
            invoke("execute", dict(code=f"result=call({query})"))["result"]["rim"], one["rim"]
        )
        self.ep.camera["depth"][:] = 0
        failed = invoke("execute", dict(code=f"call({query})\ncall({{'op':'open','side':'left'}})"))
        self.assertTrue(failed["stopped"])
        self.assertIn("error", failed["last"])
        self.assertEqual(policy.used, 5)
        self.port.capture.assert_called_once()
        self.port.submit.assert_not_called()

    def test_once_no_automatic_motion(self):
        self.assertIn("review", self.finish())
        self.assertFalse(self.ep.closed)
        self.assertNotIn("review", self.finish())
        self.assertTrue(self.ep.closed)
        self.port.submit.assert_not_called()

    def test_no_budget(self):
        self.ep.count = 31
        self.assertNotIn("review", self.finish())
        self.assertTrue(self.ep.closed)

    def test_empty(self):
        self.control.grips.return_value["left"] = 1.0
        self.assertNotIn("review", self.finish())

    def test_sealed(self):
        self.ep.closed = True
        self.assertNotIn("review", self.finish())
        self.port.capture.assert_not_called()

    def test_carry_preflight(self):
        from roz.benchmarks.robotwin.completion import carry

        with self.assertRaises(ValueError):
            carry(self.control, self.ep.review.home, "both")
        self.control.grips.return_value["right"] = 0.0
        self.control.plan.side_effect = [ValueError(), [1]]
        self.assertEqual(carry(self.control, self.ep.review.home, "both"), [1])
        goals = self.control.plan.call_args.args[0]
        self.assertLess(goals["left"][0], goals["right"][0])
        self.assertEqual([goals[s][4] for s in goals], [0.0, 0.0])

    def test_carry_uses_only_calibration_and_keeps_both_hands_in_view(self):
        import numpy as np
        from roz.benchmarks.robotwin.completion import carry

        class Camera(dict):
            def __getitem__(self, key):
                if key not in {"rgb", "intrinsic_cv", "extrinsic_cv"}:
                    raise AssertionError(key)
                return super().__getitem__(key)

        camera = Camera(
            rgb=np.zeros((401, 401, 3), np.uint8),
            intrinsic_cv=np.array([[1000, 0, 200], [0, 1000, 200], [0, 0, 1]]),
            extrinsic_cv=np.eye(4)[:3],
        )
        home = dict(left=[-0.72, 0, 1], right=[0.36, 0, 1])
        self.control.state.return_value = dict(left=[0, 0, 1], right=[0, 0, 1])
        self.control.grips.return_value = dict(left=0.123, right=0.123)
        self.control.read.return_value[-1] = 0.123456
        for arm in self.control.arms.values():
            arm.open_half_span = 0.06

        def targets():
            carry(self.control, home, "both", camera)
            return self.control.plan.call_args.args[0]

        # 左手靠近画面边缘，双臂共用较短的行程。保留未舍入的开度。
        short = targets()
        self.assertAlmostEqual(short["left"][0], -0.12)
        self.assertAlmostEqual(short["right"][0], 0.06)
        self.assertEqual(short["left"][4], 0.123456)
        camera["privileged"] = object()
        self.assertEqual(targets(), short)
        # 视野变宽，完整收回优先。首选不可达时仍有更短的候选。
        camera["intrinsic_cv"][:2, :2] //= 2
        self.assertAlmostEqual(targets()["left"][0], -0.24)
        self.control.plan.side_effect = [ValueError(), [1]]
        self.assertAlmostEqual(targets()["left"][0], -0.24 * 0.85)
        self.port.submit.assert_not_called()

    def test_replan(self):
        review = self.ep.review
        review.feedback({"tracking_stop": True})
        event = {"rejected": "blocked"}
        review.feedback(event)
        self.assertIn("replan", event)
        review.feedback({"feedback": {}})
        self.assertEqual(review.blocked, 0)

    def test_alignment_signed_distance(self):
        import numpy as np
        from roz.benchmarks.robotwin.completion import alignment

        camera = dict(
            depth=np.full((12, 12), 1000),
            intrinsic_cv=np.diag([100, 100, 1]),
            extrinsic_cv=np.eye(4),
        )
        report = alignment(camera, [[1, 3], [5, 3], [9, 6]])
        self.assertEqual(report["gap"], 0.04)
        self.assertEqual(report["tip_correction"], [0, 0.03, 0])
        self.assertLess(alignment(camera, [[5, 3], [3, 3], [9, 6]])["gap"], 0)
        with self.assertRaises(ValueError):
            alignment(camera, [[1, 3], [1, 3], [9, 6]])
        camera["depth"][3, 1] = 0
        with self.assertRaises(ValueError):
            alignment(camera, [[1, 3], [5, 3], [9, 6]])

    def test_missed_deposit_keeps_hand_closed(self):
        from unittest.mock import patch
        import numpy as np

        cmd = np.zeros(14)
        self.port.submit.return_value = False
        self.control.tracking.return_value = ({}, False)
        with patch("roz.benchmarks.robotwin.episode.deposit", return_value=[cmd, cmd.copy()]):
            _, info = self.ep.handle(
                "dual", dict(op="deposit", side="left", point=[-0.3, -0.2, 0.8])
            )
        self.assertIn("release_blocked", info)
        self.assertEqual(self.port.submit.call_count, 1)

    def test_deposit_preflight_and_grips(self):
        from roz.benchmarks.robotwin.completion import deposit
        import numpy as np

        p = np.array([-0.3, -0.2, 0.9])
        self.control.arms["left"].fk.return_value = (
            p,
            np.diag([1.0, -1.0, -1.0])[:, [2, 1, 0]],
        )
        with self.assertRaises(ValueError):
            deposit(self.control, "left", [-0.3, -0.2, 1.1])
        self.control.plan.side_effect = [[np.zeros(14)], ValueError("cannot descend")]
        with self.assertRaises(ValueError):
            deposit(self.control, "left", [-0.2, -0.2, 0.8])
        self.assertEqual(self.control.plan.call_count, 2)
        path = deposit(self.control, "left", p)
        self.assertEqual(len(path), 1)
        self.assertEqual(path[-1][6], 1)
        self.assertEqual(path[-1][-1], 0)

    def test_settle_is_counted_after_open(self):
        import numpy as np

        self.control.open_hand.return_value = [np.zeros(14)]
        self.port.submit.return_value = False
        self.control.tracking.return_value = ({}, False)
        _, info = self.ep.handle("dual", dict(op="open", side="left"))
        self.assertEqual(info["settle_steps"], 1)
        self.assertEqual(self.port.submit.call_count, 2)

    def test_last_open_waits_before_picture_without_extra_request(self):
        import numpy as np
        from roz.benchmarks.robotwin.adapter import INTERFACE
        from roz.runtime.policy import Policy

        policy = Policy(INTERFACE, self.ep.handle, Path(self.tmp.name), "hybrid")
        policy.handle("robot", dict(command="observe", payload={}))
        policy.used = self.ep.count = INTERFACE.limit - 1
        self.control.grips.return_value = dict(left=1.0, right=0.0)
        target = np.arange(14, dtype=float)
        self.control.open_hand.return_value = [target]
        self.control.tracking.return_value = ({}, False)
        sequence = []

        def step(cmd):
            sequence.append("step")
            np.testing.assert_array_equal(cmd, target)
            self.port.steps += 1
            self.port.remaining_steps -= 1
            return False

        def capture():
            sequence.append("picture")
            return dict(rgb=np.zeros((8, 8, 3), dtype=np.uint8))

        self.port.submit.side_effect = step
        self.port.capture.side_effect = capture
        _, info = policy.handle(
            "robot", dict(command="tool", payload=dict(op="open", side="right"))
        )
        self.assertEqual((info["settle_steps"], info["step"]), (2, 3))
        self.assertEqual(sequence, ["step", "step", "step", "picture"])
        self.assertEqual((policy.used, policy.requests), (INTERFACE.limit, 2))

    def test_extra_hold_never_crowds_out_a_release(self):
        import numpy as np
        from roz.benchmarks.robotwin.adapter import INTERFACE

        self.ep.count = INTERFACE.limit - 1
        self.port.remaining_steps = 2
        self.control.open_hand.return_value = [np.zeros(14)]
        self.port.submit.side_effect = [False, True]
        self.control.tracking.return_value = ({}, False)
        _, info = self.ep.handle("dual", dict(op="open", side="left"))
        self.assertEqual(info["settle_steps"], 1)
        self.assertEqual(self.port.submit.call_count, 2)
        self.assertEqual(self.ep.end_reason, "step_limit")

    def test_last_operation_counts_only_executed_holds(self):
        import numpy as np
        from roz.benchmarks.robotwin.adapter import INTERFACE

        self.ep.count = INTERFACE.limit - 1
        self.control.open_hand.return_value = [np.zeros(14)]
        self.port.submit.return_value = False
        stop = {"left": {"receipt": {"code": "TRACKING_ERROR"}}}
        self.control.tracking.side_effect = [({}, False), (stop, True)]
        _, info = self.ep.handle("dual", dict(op="open", side="left"))
        self.assertEqual(info["settle_steps"], 1)
        self.assertTrue(info["tracking_stop"])
        self.assertEqual(self.port.submit.call_count, 2)

    def test_wait_starts_after_deposit_travel_and_open(self):
        from unittest.mock import patch
        import numpy as np
        from roz.benchmarks.robotwin.adapter import INTERFACE

        self.ep.count = INTERFACE.limit - 1
        self.port.submit.return_value = False
        self.control.tracking.return_value = ({}, False)
        path = [np.zeros(14), np.ones(14)]
        with patch("roz.benchmarks.robotwin.episode.deposit", return_value=path):
            _, info = self.ep.handle(
                "dual", dict(op="deposit", side="left", point=self.control.state()["left"])
            )
        self.assertEqual(info["settle_steps"], 2)
        self.assertEqual(self.port.submit.call_count, 4)

    def test_native_stop_prevents_settle(self):
        import numpy as np

        self.control.open_hand.return_value = [np.zeros(14)]
        self.port.submit.return_value = True
        self.control.tracking.return_value = ({}, False)
        _, info = self.ep.handle("dual", dict(op="open", side="left"))
        self.assertNotIn("settle_steps", info)
        self.assertEqual(self.port.submit.call_count, 1)

    def test_no_settle_while_other_grip_closed(self):
        import numpy as np
        from roz.benchmarks.robotwin.adapter import INTERFACE

        self.ep.count = INTERFACE.limit - 1
        self.control.grips.return_value["right"] = 0.0
        self.control.open_hand.return_value = [np.zeros(14)]
        self.port.submit.return_value = False
        self.control.tracking.return_value = ({}, False)
        self.ep.handle("dual", dict(op="open", side="left"))
        self.assertEqual(self.port.submit.call_count, 1)
