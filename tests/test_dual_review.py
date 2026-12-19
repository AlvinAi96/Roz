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
        from roz_dual.__main__ import Episode

        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.port = Mock(steps=0)
        self.port.capture.return_value = dict(rgb=np.zeros((8, 8, 3), dtype=np.uint8))
        self.control = self.port.control
        self.control.grips.return_value = dict(left=0.0, right=1.0)
        self.control.state.return_value = dict(
            left=[-0.3, -0.2, 0.9], right=[0.3, -0.2, 0.9]
        )
        self.control.arms = dict(left=Mock(), right=Mock())
        self.control.read.return_value = np.zeros(7)
        for arm in self.control.arms.values():
            arm.fk.return_value = np.zeros(3), np.diag([1.0, -1.0, -1.0])[:, [2, 1, 0]]
        self.ep = Episode(self.port, Path(self.tmp.name))

    def finish(self):
        return self.ep.handle("dual", {"op": "finish"})[1]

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
        from roz_dual.completion import carry

        with self.assertRaises(ValueError):
            carry(self.control, self.ep.review.home, "both")
        self.control.grips.return_value["right"] = 0.0
        self.control.plan.side_effect = [ValueError(), [1]]
        self.assertEqual(carry(self.control, self.ep.review.home, "both"), [1])
        goals = self.control.plan.call_args.args[0]
        self.assertLess(goals["left"][0], goals["right"][0])
        self.assertEqual([goals[s][4] for s in goals], [0.0, 0.0])

    def test_replan(self):
        review = self.ep.review
        review.feedback({"tracking_stop": True})
        event = {"rejected": "blocked"}
        review.feedback(event)
        self.assertIn("replan", event)
        review.feedback({"feedback": {}})
        self.assertEqual(review.blocked, 0)
