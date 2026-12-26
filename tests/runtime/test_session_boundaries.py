"""检查会话拆分后最容易混淆的预算、分支和权限边界。"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from roz.benchmarks.libero.policy import session_policy
from roz.contracts import Limits
from roz.envs.tabletop import Tabletop
from roz.runtime.budget import BudgetExceeded
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server, start_thread


class SessionBoundaries(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "run"
        self.session = Runtime(self.root, Tabletop(1, 100), Limits(100, 3, 30, 10))

    def test_new_branch_observation_and_cumulative_debit(self):
        session = self.session
        session.step([0, 0, 0, -1], repeat=30)
        saved = session.checkpoint("接触前")["checkpoint"]
        before = session.observe()
        session.step([0, 0, 0, -1], repeat=12)
        restored = session.restore(saved, "未抓稳，重新观察")
        self.assertEqual(session.backend.state["steps"], 30)
        self.assertEqual(restored["budget"]["actions_used"], 42)
        self.assertEqual(restored["budget"]["actions_confirmed"], 42)
        self.assertGreater(restored["observation_event"], before["evidence_event"])
        self.assertEqual(session.context()["last_observation"]["branch"], restored["branch"])
        self.assertEqual(
            json.loads((self.root / "checkpoints" / f"{saved}.json").read_text())["label"], "接触前"
        )

    def test_default_planner_cannot_request_home_reserve(self):
        with self.assertRaisesRegex(RuntimeError, "TypeError"):
            self.session.tool("execute_joint_path", {"plan_id": "a", "_home": True})
        self.assertEqual(self.session.actions, 0)

    def test_agent_receives_visual_checks_from_the_branch_it_left(self):
        server = make_server(self.session)
        start_thread(server)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        broker = session_policy(self.root)
        self.assertTrue(broker.handle("robot", {"command": "observe", "payload": {}})[0]["success"])

        def call(command, **payload):
            reply, receipt = broker.handle("robot", {"command": command, "payload": payload})
            self.assertTrue(reply["success"], receipt)
            return receipt["result"]

        grasp_args = {"before_id": "unseen-before", "after_id": "unseen-after"}
        call("tool", name="check_grasp", arguments=grasp_args)
        saved = call("checkpoint")["checkpoint"]
        after = call("tool", name="check_grasp", arguments=grasp_args)
        moved = call("restore", checkpoint=saved, reflection="先换视角补拍")
        context = call("context")
        first = context["recent_failures"][-1]
        self.assertEqual(context["branch"], moved["branch"])
        self.assertEqual(first["branch"], "main")
        self.assertEqual(first["reflection"], "先换视角补拍")
        self.assertEqual(
            first["checks"],
            [
                {
                    "evidence_event": after["evidence_event"],
                    "kind": "grasp_check",
                    "status": "UNKNOWN",
                    "outcome": "uncertain",
                    "reason": after["reason"],
                    "observation_ids": [],
                }
            ],
        )

        put = call(
            "tool",
            name="check_place",
            arguments={
                "first_id": "unseen-first",
                "after_id": "unseen-after",
                "reference_id": "unseen-basket",
            },
        )
        call("restore", checkpoint=saved, reflection="重新测量容器")
        previous, latest = call("context")["recent_failures"]
        self.assertEqual(previous, first)
        self.assertEqual(latest["branch"], moved["branch"])
        self.assertEqual(
            [item["evidence_event"] for item in latest["checks"]], [put["evidence_event"]]
        )

    def test_stopped_session_cannot_resume_from_checkpoint(self):
        saved = self.session.checkpoint()["checkpoint"]
        self.session.request_stop()
        with self.assertRaises(BudgetExceeded):
            self.session.restore(saved, "关停后尝试恢复")

    def test_online_visual_segment_skips_inline_checks_and_returns_observation(self):
        server = make_server(self.session)
        start_thread(server)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.session.set_plan([{"id": "move", "goal": "移动一步并观察"}])
        broker = session_policy(self.root)
        self.assertTrue(broker.handle("robot", {"command": "observe", "payload": {}})[0]["success"])
        condition = {"kind": "eef_at", "position": [10, 10, 10], "tolerance": 0.01}
        with patch.object(self.session, "check", wraps=self.session.check) as check:
            reply, receipt = broker.handle(
                "robot",
                {
                    "command": "execute",
                    "payload": {
                        "segment": {
                            "id": "move",
                            "code": "step([0, 0, 0, -1])\nresult = check_collision()",
                            "estimated_actions": 1,
                            "preconditions": [condition],
                            "postconditions": [condition],
                        }
                    },
                },
            )
            check.assert_not_called()
        self.assertTrue(reply["success"], receipt)
        self.assertEqual(receipt["result"]["program"]["status"], "PASS")
        self.assertEqual(receipt["result"]["subtask"]["status"], "NOT_CHECKED")
        self.assertEqual(self.session.memory["failures"], [])
        self.assertEqual(self.session.actions_confirmed, 1)
        self.assertFalse(self.session.visual_execution)
        self.assertEqual(receipt["result"]["observation"]["env_step"], 1)
        output = json.loads(receipt["result"]["program_output"]["stdout"])
        self.assertEqual(output["result"]["status"], "NOT_CHECKED")
        self.assertEqual(self.session.branch, "main")
