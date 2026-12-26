# Explicit legacy oracle regression; default boundary tests are in test_access.py.
import json
import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.records.store import atomic_json
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime


@unittest.skipUnless(os.environ.get("ROZ_TEST_ROBOSUITE") == "1", "opt-in native simulation")
class NativeLearnedPolicyTests(unittest.TestCase):
    def test_cpu_fitted_controller_reaches_replays_and_never_claims_cube_task(self):
        import numpy as np

        from roz.envs import create_backend
        from roz.tools.action.single.learned import fit

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            rng = np.random.default_rng(91)
            examples = []
            for _ in range(100):
                error = rng.uniform(-0.025, 0.025, 3).tolist()
                grip = float(rng.choice([-1, 1]))
                examples.append(
                    {
                        "error_xyz": error,
                        "gripper": grip,
                        "action": [20 * x for x in error] + [0, 0, 0, grip],
                    }
                )
            dataset = root / "teacher.json"
            atomic_json(
                dataset,
                {
                    "source": "synthetic feedback labels; not robot demonstrations",
                    "examples": examples,
                },
            )
            path = root / "model.json"
            fit(dataset, path, "native-reach", ["robosuite-lift"])
            backend = create_backend("robosuite-lift", 4, 200)
            try:
                runtime = Runtime(
                    root / "run",
                    backend,
                    Limits(200, 4, 120, 20),
                    learned_paths=[path],
                    access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
                )
                runtime.step([0, 0, 0, 0, 0, 0, -1], repeat=15)
                initial = backend.observe()
                target = [x + d for x, d in zip(initial["eef"], [0.015, -0.01, 0.015])]
                checkpoint = runtime.checkpoint()["checkpoint"]
                args = {
                    "policy_id": "native-reach",
                    "instruction": "reach supplied goal",
                    "goal": target,
                    "max_steps": 60,
                }
                result = runtime.tool("execute_learned_policy", args)
                self.assertEqual(result["status"], "PASS", result)
                self.assertGreater(result["actual_steps"], 0)
                self.assertEqual(runtime.actions_confirmed, 15 + result["actual_steps"])
                reached = backend.observe()
                np.testing.assert_allclose(reached["eef"], target, atol=0.006)
                self.assertEqual(runtime.check({"kind": "task_success"}, "task")["status"], "FAIL")
                used = runtime.actions
                inference_count = runtime.learning.inferences
                runtime.restore(
                    checkpoint, "verify stateless learned-controller native replay without refunds"
                )
                self.assertEqual(runtime.actions, used)
                self.assertEqual(runtime.learning.inferences, inference_count)
                replay = runtime.tool("execute_learned_policy", args)
                self.assertEqual(replay["status"], "PASS", replay)
                self.assertEqual(replay["actual_steps"], result["actual_steps"])
                np.testing.assert_allclose(
                    backend.observe()["joints"], reached["joints"], atol=1e-10, rtol=1e-10
                )
                self.assertEqual(runtime.learning.inferences, 2 * inference_count)
            finally:
                backend.close()
