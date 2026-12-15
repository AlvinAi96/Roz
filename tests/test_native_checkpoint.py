# Explicit legacy oracle regression; default boundary tests are in test_access.py.
from roz.runtime.access import AccessPolicy

"""Opt-in physical simulator test; normal core tests have no simulator dependency."""
import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.runtime.session import Runtime


@unittest.skipUnless(os.environ.get("ROZ_TEST_ROBOSUITE") == "1", "opt-in native simulation")
class NativeCheckpointTests(unittest.TestCase):
    def test_restore_and_replay_same_control_sequence(self):
        import numpy as np

        from roz.envs.robosuite import RobosuiteLift

        backend = RobosuiteLift(seed=1, horizon=200)
        try:
            with tempfile.TemporaryDirectory() as folder:
                runtime = Runtime(
                    Path(folder) / "run",
                    backend,
                    Limits(200, 3, 60, 10),
                    access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
                )
                runtime.step([0, 0, 0, 0, 0, 0, -1], repeat=5)
                checkpoint = runtime.checkpoint()["checkpoint"]
                action = [0.1, -0.1, 0.1, 0, 0, 0, -1]
                runtime.step(action, repeat=8)
                expected = backend.snapshot()
                runtime.restore(checkpoint, "controlled replay comparison")
                self.assertEqual(runtime.actions, 13)
                runtime.step(action, repeat=8)
                actual = backend.snapshot()
                np.testing.assert_allclose(
                    expected["integration"], actual["integration"], atol=1e-10, rtol=1e-10
                )
                for key in expected["controller"]:
                    if expected["controller"][key] is not None:
                        np.testing.assert_allclose(
                            expected["controller"][key],
                            actual["controller"][key],
                            atol=1e-10,
                            rtol=1e-10,
                        )
                self.assertEqual(runtime.actions, 21)
                self.assertEqual(runtime.backend.env.timestep, 13)
        finally:
            backend.close()
