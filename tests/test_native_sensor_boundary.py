import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.envs import create_backend
from roz.runtime.runner import execute
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server, start_thread


@unittest.skipUnless(os.environ.get("ROZ_TEST_LIBERO") == "1", "opt-in native LIBERO")
class NativeSensorBoundaryTests(unittest.TestCase):
    def test_strict_sensor_program_and_sealed_grade_on_development_tasks(self):
        for name in ("libero-tomato", "libero-salad-dressing"):
            with self.subTest(backend=name), tempfile.TemporaryDirectory() as tmp:
                backend = create_backend(name, 7, 60)
                runtime = None
                server = None
                try:
                    runtime = Runtime(Path(tmp) / "run", backend, Limits(60, 3, 90, 5))
                    observation = runtime.observe()["observation"]
                    for key in ("objects", "regions", "benchmark", "reward", "terminated"):
                        self.assertNotIn(key, observation)
                    capture = runtime.tool("capture", {})
                    self.assertEqual(capture["status"], "PASS")
                    self.assertEqual(
                        runtime.check({"kind": "task_success"}, "task")["status"], "UNKNOWN"
                    )
                    runtime.set_plan(
                        [
                            {
                                "id": "sensor-step",
                                "goal": "verify sensor-only segmented control transport",
                            }
                        ]
                    )
                    server = make_server(runtime)
                    start_thread(server)
                    position = observation["eef"]
                    entry = execute(
                        runtime,
                        {
                            "id": "sensor-step",
                            "code": "obs=observe()['observation']\nstep([0,0,0,0,0,0,-1],repeat=2)\nresult=obs['eef']",
                            "preconditions": [],
                            "postconditions": [
                                {"kind": "eef_at", "position": position, "tolerance": 0.04}
                            ],
                            "estimated_actions": 2,
                            "timeout_s": 20,
                        },
                    )
                    self.assertEqual(entry["program"]["status"], "PASS")
                    self.assertEqual(runtime.actions, 2)
                    self.assertEqual(runtime.actions_confirmed, 2)
                    self.assertEqual(runtime.seal_grade(), {"sealed": True})
                    self.assertTrue(
                        (runtime.records.root / "private/terminal-grade.json").is_file()
                    )
                finally:
                    if server:
                        server.shutdown()
                        server.server_close()
                    if runtime:
                        runtime.finish("integration_test")
                    backend.close()


if __name__ == "__main__":
    unittest.main()
