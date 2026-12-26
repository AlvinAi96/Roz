"""原生开发联调。策略只凭图像与编码器运动，宿主另行验证检查点的一致性。"""

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from roz.contracts import Limits
from roz.envs import create_backend
from roz.runtime.budget import BudgetExceeded
from roz.runtime.session import Runtime
from roz.tools.perception.common.sam3 import Sam3


@unittest.skipUnless(
    os.getenv("ROZ_TEST_LIBERO") == "1"
    and os.getenv("ROZ_PYROKI_SOCKET")
    and os.getenv("ROZ_SAM3_SOCKET"),
    "需要原生环境、SAM 3 与 PyRoki",
)
class NativePoseTests(unittest.TestCase):
    def test_pregrasp_checkpoint_replay(self):
        env = create_backend("libero-swap-can-joint", 0, 300)
        self.addCleanup(env.close)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        session = Runtime(
            Path(tmp.name) / "run",
            env,
            Limits(300, 3, 200, 30),
            segmenter=Sam3(os.environ["ROZ_SAM3_SOCKET"]),
            pyroki_socket=os.environ["ROZ_PYROKI_SOCKET"],
        )
        opened = session.tool("gripper", {"command": "open"})
        self.assertEqual(opened["status"], "PASS", opened)
        obs = session.tool("capture", dict(camera="agentview", resolution=512))
        items = session.tool("measure", dict(obs_id=obs["obs_id"], target="blue can"))["candidates"]
        self.assertEqual(len(items), 1)
        grasp = session.tool("grasp_candidates", dict(candidate_id=items[0]["candidate_id"]))
        target = next(p["approach_pose"] for p in grasp["candidates"] if p["yaw_deg"] == 90)
        far = session.tool("plan_motion", dict(target_pose={**target, "position": [5, 0, 1]}))
        self.assertNotEqual(far["status"], "PASS")
        self.assertNotIn("plan_id", far)
        plan = session.tool("plan_motion", dict(target_pose=target))
        self.assertEqual(plan["status"], "PASS", plan)
        self.assertEqual(plan["ik"]["solver"], "PyRoki")
        self.assertEqual(session.actions, opened["actual_steps"])
        track = session.tool(
            "execute_joint_path", dict(plan_id=plan["plan_id"], gripper=0, max_steps=180)
        )
        self.assertEqual(track["status"], "PASS", track)
        self.assertLessEqual(track["last_joint_change_rad"], 0.0005)
        self.assertLessEqual(track["position_error_m"], 0.003)
        before = session.actions
        self.assertEqual(before, opened["actual_steps"] + track["actual_steps"])
        saved = session.checkpoint("抓取前停稳")

        def advance():
            snapshots = []
            for _ in range(5):
                session.step([0.08, 0, 0, 0, 0, 0, 0, 0])
                # 封闭测试的比较器只核对完整积分状态，不能用它确定动作。
                snapshots.append(env.snapshot())
            return snapshots

        first = advance()
        restored = session.restore(saved["checkpoint"], "验证短动作逐步重放")
        self.assertEqual(restored["consistency"], "PASS")
        self.assertTrue(restored["obs_id"])
        self.assertEqual(
            session.tool("execute_joint_path", dict(plan_id=plan["plan_id"]))["status"], "UNKNOWN"
        )
        replay = advance()
        diff = []
        for i, (a, b) in enumerate(zip(first, replay, strict=True), start=1):
            self.assertEqual(a["timestep"], before + i)
            self.assertEqual(a["timestep"], b["timestep"])
            for key in ("integration", "gripper"):
                diff.append(np.max(np.abs(np.subtract(a[key], b[key]))))
            for key, val in a["controller"].items():
                if val is not None:
                    diff.append(np.max(np.abs(np.subtract(val, b["controller"][key]))))
        print(
            "接近步数",
            track["actual_steps"],
            "末端位置误差（米）",
            track["position_error_m"],
            "重放最大差值",
            max(diff),
            "累计步数",
            session.actions,
        )
        self.assertLessEqual(max(diff), 1e-10)
        with self.assertRaises(BudgetExceeded):
            session.step([0] * 8, repeat=270)
        self.assertEqual(session.actions, before + 10)
        self.assertEqual(session.actions_confirmed, session.actions)
        session.seal_grade()
        session.finish()
