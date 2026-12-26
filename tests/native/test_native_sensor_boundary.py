import os
import tempfile
import unittest
import json
from pathlib import Path
from unittest.mock import patch

from roz.benchmarks.libero.policy import session_policy
from roz.contracts import Limits
from roz.envs import create_backend
from roz.runtime.segments.runner import execute
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server, start_thread


@unittest.skipUnless(os.environ.get("ROZ_TEST_LIBERO") == "1", "opt-in native LIBERO")
class NativeSensorBoundaryTests(unittest.TestCase):
    def test_visual_path_executes_after_a_separate_collision_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            backend = create_backend("libero-swap-can-joint", 0, 120)
            runtime = Runtime(Path(tmp) / "run", backend, Limits(120, 2, 90, 5))
            server = make_server(runtime)
            start_thread(server)
            try:
                broker = session_policy(runtime.records.root)

                def call(operation, **payload):
                    reply, record = broker.handle(
                        "robot", {"command": operation, "payload": payload}
                    )
                    self.assertTrue(reply["success"], record)
                    if operation == "execute":
                        self.assertTrue(record["inline_image"]["artifact"])
                    return record["result"]

                observed = call("observe")["observation"]
                goal = list(observed["joints"])
                goal[0] += 0.025
                plan = call("tool", name="plan_joint_path", arguments={"joints": goal})
                self.assertEqual(plan["status"], "PASS", plan)
                self.assertEqual(plan["collision_status"], "NOT_CHECKED")
                call("plan", stages=[{"id": "move", "goal": "一次关节微调"}])
                with patch(
                    "roz.tools.planning.common.scene.SensorJointModel.collisions",
                    return_value=[{"status": "FAIL", "reason": "fixture suspected interference"}],
                ) as sample:
                    diagnostic = call(
                        "tool", name="check_collision", arguments={"plan_id": plan["plan_id"]}
                    )
                    self.assertEqual(diagnostic["status"], "FAIL", diagnostic)
                    diagnostic_calls = sample.call_count
                    entry = call(
                        "execute",
                        segment={
                            "id": "move",
                            "estimated_actions": 50,
                            "timeout_s": 20,
                            "code": f'result = execute_joint_path("{plan["plan_id"]}", max_steps=50)',
                        },
                    )
                    self.assertEqual(sample.call_count, diagnostic_calls)
                motion = json.loads(entry["program_output"]["stdout"])["result"]
                self.assertEqual(entry["program"]["status"], "PASS", entry)
                self.assertEqual(motion["status"], "PASS", motion)
                self.assertGreater(runtime.actions_confirmed, 0)
                self.assertEqual(motion["collision_status"], "NOT_CHECKED")
                self.assertEqual(motion["tracking_checks"]["samples_checked"], 0)
            finally:
                server.shutdown()
                server.server_close()
                runtime.finish("integration_test")
                backend.close()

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
