import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.envs import create_backend
from roz.runtime.session import Runtime


@unittest.skipUnless(
    os.environ.get("ROZ_TEST_ROBOSUITE") == "1", "opt-in native default-condition modules"
)
class DefaultNativeModulesTests(unittest.TestCase):
    def test_default_checkpoint_restores_controller_and_encoders_without_refunding_steps(self):
        import numpy as np

        backend = create_backend("robosuite-lift", 4, 150)
        with tempfile.TemporaryDirectory() as tmp:
            try:
                r = Runtime(Path(tmp) / "run", backend, Limits(150, 3, 120, 15))
                r.step([0, 0, 0, 0, 0, 0, -1], repeat=15)
                before = r.observe()["observation"]
                checkpoint = r.checkpoint()
                self.assertEqual(set(checkpoint), {"checkpoint"})
                r.step([0.1, 0, 0, 0, 0, 0, -1], repeat=4)
                cost = r.actions
                restored = r.restore(
                    checkpoint["checkpoint"], "verify default opaque-checkpoint recovery"
                )
                self.assertEqual(restored["consistency"], "PASS")
                self.assertEqual(r.actions, cost)
                np.testing.assert_allclose(
                    r.observe()["observation"]["eef"], before["eef"], atol=1e-10
                )
                self.assertEqual(r.check({"kind": "task_success"}, "task")["status"], "UNKNOWN")
            finally:
                backend.close()
