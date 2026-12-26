import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.envs import create_backend
from roz.records.store import atomic_json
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

    def test_actual_trained_controller_uses_only_proprioception_in_default_mode(self):
        import numpy as np

        from roz.tools.action.single.learned import fit

        backend = create_backend("robosuite-lift", 4, 180)
        with tempfile.TemporaryDirectory() as tmp:
            try:
                root = Path(tmp)
                rng = np.random.default_rng(24)
                examples = []
                for _ in range(120):
                    error = rng.uniform(-0.025, 0.025, 3).tolist()
                    grip = float(rng.choice([-1, 1]))
                    examples.append(
                        {
                            "error_xyz": error,
                            "gripper": grip,
                            "action": [20 * x for x in error] + [0, 0, 0, grip],
                        }
                    )
                atomic_json(
                    root / "training.json",
                    {
                        "source": "synthetic generic feedback labels; no robot/task demonstrations",
                        "examples": examples,
                    },
                )
                model = root / "policy.json"
                fit(root / "training.json", model, "default-generic-reach", ["robosuite-lift"])
                r = Runtime(root / "run", backend, Limits(180, 3, 120, 15), learned_paths=[model])
                r.step([0, 0, 0, 0, 0, 0, -1], repeat=15)
                before = r.observe()["observation"]
                goal = [x + d for x, d in zip(before["eef"], [0.015, -0.01, 0.015])]
                result = r.tool(
                    "execute_learned_policy",
                    {
                        "policy_id": "default-generic-reach",
                        "instruction": "reach the supplied local target",
                        "goal": goal,
                        "max_steps": 60,
                    },
                )
                self.assertEqual(result["status"], "PASS", result)
                self.assertGreater(result["actual_steps"], 0)
                self.assertEqual(r.actions, r.actions_confirmed)
                self.assertEqual(r.check({"kind": "task_success"}, "task")["status"], "UNKNOWN")
                events = (r.records.root / "events.jsonl").read_text()
                self.assertNotIn("privileged simulator object state", events)
                self.assertNotIn('"objects":', events)
            finally:
                backend.close()
