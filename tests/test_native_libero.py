# Explicit legacy oracle regression; default boundary tests are in test_access.py.
from roz.runtime.access import AccessPolicy

"""Opt-in canonical LIBERO contract, RGB-D and exact replay checks."""
import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.runtime.session import Runtime


@unittest.skipUnless(os.environ.get("ROZ_TEST_LIBERO") == "1", "opt-in native LIBERO")
class NativeLiberoTests(unittest.TestCase):
    def test_canonical_rgbd_restore_and_replay(self):
        import numpy as np

        from roz.envs import create_backend

        backend = create_backend("libero-tomato", 7, 200)
        try:
            with tempfile.TemporaryDirectory() as folder:
                runtime = Runtime(
                    Path(folder) / "run",
                    backend,
                    Limits(200, 3, 90, 10),
                    access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
                )
                obs = runtime.observe()["observation"]
                self.assertEqual(obs["benchmark"]["initial_state_index"], 7)
                self.assertEqual(runtime.check({"kind": "task_success"}, "task")["status"], "FAIL")
                pred = {
                    "kind": "object_in_region",
                    "object": "tomato_sauce_1",
                    "region": "basket_1_contain_region",
                }
                self.assertEqual(runtime.check(pred)["status"], "FAIL")
                self.assertEqual(runtime.check({**pred, "object": "unknown"})["status"], "UNKNOWN")
                capture = runtime.tool("capture", {"camera": "agentview"})
                self.assertEqual(capture["camera"], "agentview")
                runtime.step([0, 0, 0, 0, 0, 0, -1], repeat=5)
                checkpoint = runtime.checkpoint()["checkpoint"]
                runtime.step([0.1, -0.1, 0.1, 0, 0, 0, -1], repeat=8)
                expected = backend.snapshot()
                runtime.restore(checkpoint, "canonical LIBERO deterministic replay")
                self.assertEqual(runtime.actions, 13)
                runtime.step([0.1, -0.1, 0.1, 0, 0, 0, -1], repeat=8)
                actual = backend.snapshot()
                np.testing.assert_allclose(
                    expected["integration"], actual["integration"], atol=1e-10, rtol=1e-10
                )
                self.assertEqual(runtime.actions, 21)
                bad = {**actual, "scenario_sha256": "another-state"}
                with self.assertRaises(ValueError):
                    backend.restore(bad)
        finally:
            backend.close()
