# Explicit legacy oracle regression; default boundary tests are in test_access.py.
import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime


@unittest.skipUnless(os.environ.get("ROZ_TEST_ROBOSUITE") == "1", "opt-in native simulation")
class NativePerceptionTests(unittest.TestCase):
    def test_http_step_preserves_rgbd_render_context(self):
        from roz.envs import create_backend
        from roz.runtime.client import command
        from roz.runtime.transport import make_server, start_thread

        backend = create_backend("robosuite-lift-joint", 1, 200)
        try:
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder) / "run"
                runtime = Runtime(
                    root,
                    backend,
                    Limits(200, 3, 90, 10),
                    access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
                )
                server = make_server(runtime)
                start_thread(server)
                try:
                    command(
                        root,
                        {
                            "command": "plan",
                            "stages": [{"id": "sense", "goal": "measure after motion"}],
                        },
                    )
                    result = command(
                        root,
                        {
                            "command": "execute",
                            "segment": {
                                "id": "sense",
                                "estimated_actions": 15,
                                "timeout_s": 30,
                                "preconditions": [],
                                "postconditions": [
                                    {"kind": "measurement_valid", "camera": "robot0_eye_in_hand"}
                                ],
                                "code": "step([0,0,0,0,0,0,0,-1],repeat=15)\nv=capture('robot0_eye_in_hand')\nresult=measure_color(v['capture_id'])",
                            },
                        },
                    )
                    self.assertEqual(result["program"]["status"], "PASS", result)
                    self.assertEqual(result["subtask"]["status"], "PASS", result)
                finally:
                    server.shutdown()
                    server.server_close()
        finally:
            backend.close()

    def test_calibrated_rgbd_world_measurement(self):
        import numpy as np

        from roz.envs.robosuite import RobosuiteLift

        backend = RobosuiteLift(1, 200)
        try:
            with tempfile.TemporaryDirectory() as folder:
                runtime = Runtime(
                    Path(folder) / "run",
                    backend,
                    Limits(200, 3, 90, 10),
                    access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
                )
                capture = runtime.tool("capture", {})
                result = runtime.tool("measure_color", {"capture_id": capture["capture_id"]})
                self.assertEqual(result["status"], "PASS", result)
                # Oracle access is restricted to validation, never the algorithm.
                actual_cube = np.array(backend.observe()["cube"])
                points = np.load(
                    runtime.records.root / result["artifacts"]["points_world"], allow_pickle=False
                )
                # Cube dimensions and yaw are randomized. Compare in its local
                # frame; a world-aligned 2cm box is not the native geometry.
                rotation = backend.env.sim.data.body_xmat[backend.env.cube_body_id].reshape(3, 3)
                local = (points - actual_cube) @ rotation
                half_size = np.asarray(backend.env.cube.size)
                self.assertLess(float(np.max(np.abs(local) - half_size)), 0.004)
                surface_error = np.min(np.abs(np.abs(local) - half_size), axis=1)
                self.assertLess(float(np.quantile(surface_error, 0.95)), 0.003)
                self.assertEqual(runtime.actions, 0)
                other = runtime.tool("capture", {"camera": "robot0_eye_in_hand"})
                self.assertEqual(other["camera"], "robot0_eye_in_hand")
                self.assertNotEqual(other["calibration_sha256"], capture["calibration_sha256"])
                with self.assertRaises(ValueError):
                    runtime.tool("capture", {"camera": "missing"})
                runtime.step([0, 0, 0, 0, 0, 0, -1])
                self.assertEqual(
                    runtime.tool("measure_color", {"capture_id": capture["capture_id"]})["status"],
                    "UNKNOWN",
                )
        finally:
            backend.close()
