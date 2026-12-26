"""指定 swap 任务的环境联调。仅验证短动作重放，不尝试完成任务。"""

import json
import os
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.envs import create_backend
from roz.runtime.session import Runtime


@unittest.skipUnless(os.getenv("ROZ_TEST_LIBERO") == "1", "需要原生 LIBERO-PRO")
class NativeCan(unittest.TestCase):
    def test_swap_initial_state_and_replay(self):
        import numpy as np

        backend = create_backend("libero-swap-can", 0, 100)
        self.addCleanup(backend.close)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "run"
        session = Runtime(root, backend, Limits(100, 3, 120, 10))
        info = json.loads((root / "private/scenario.json").read_text())
        self.assertEqual(
            (info["benchmark"], info["task_id"], info["initial_state_index"]),
            ("libero_object_swap", 0, 0),
        )
        observation = session.observe()["observation"]
        self.assertNotIn("objects", observation)
        self.assertNotIn("benchmark", observation)
        self.assertEqual(len(observation["joints"]), 7)
        for camera in ("agentview", "robot0_eye_in_hand"):
            frame = session.tool("capture", {"camera": camera})
            matrix = np.asarray(frame["calibration"]["T_base_from_camera"])
            np.testing.assert_allclose(matrix[:3, :3].T @ matrix[:3, :3], np.eye(3), atol=1e-8)
            self.assertAlmostEqual(np.linalg.det(matrix[:3, :3]), 1)
            depth = np.load(root / frame["artifacts"]["depth"], allow_pickle=False)
            self.assertEqual(depth.shape, (256, 256))
            self.assertTrue(np.isfinite(depth).all())
        session.step([0, 0, 0, 0, 0, 0, -1], repeat=10)
        saved = session.checkpoint("短动作前")
        action = [0.1, -0.1, 0.1, 0, 0, 0, -1]

        def advance():
            snapshots = []
            for _ in range(5):
                session.step(action)
                snapshots.append(backend.snapshot())
            return snapshots

        first = advance()
        session.restore(saved["checkpoint"], "核对相同输入的逐步差值")
        replay = advance()
        self.assertEqual(session.actions_confirmed, 20)
        self.assertEqual(replay[-1]["timestep"], 15)
        errors = []
        for a, b in zip(first, replay):
            for key in ("integration", "gripper"):
                errors.append(float(np.max(np.abs(np.asarray(a[key]) - np.asarray(b[key])))))
            for key, value in a["controller"].items():
                if value is not None:
                    errors.append(
                        float(np.max(np.abs(np.asarray(value) - np.asarray(b["controller"][key]))))
                    )
        print(
            "swap 初态 0，5 步重放最大差值",
            max(errors),
            "累计步数",
            session.actions_confirmed,
            flush=True,
        )
        self.assertLessEqual(max(errors), 1e-10)
        session.seal_grade()
        grade = json.loads((root / "private/terminal-grade.json").read_text())
        self.assertEqual(grade["check"]["status"], "FAIL")
        session.finish()
