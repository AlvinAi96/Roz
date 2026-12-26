"""在真实受限解释器和原生协议之间验证调度，仿真器响应由夹具提供。"""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from roz.agent.codex import RobotBroker
from roz.benchmarks.behavior.adapter import INTERFACE as mobile
from roz.benchmarks.robotwin.adapter import INTERFACE as twin
from roz.benchmarks.robodojo.adapter import INTERFACE as dojo
from roz.runtime.policy import Policy, reply
from roz.runtime.policy.replay import replay

IMAGE = dict(type="inputImage", imageUrl="data:image/png;base64,dGVzdA==")


class HybridTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.receipt = {}
        self.sent = []

    def native(self, name, args):
        op = args if name == "dual" else json.loads(args["program"])
        self.sent.append(op)
        visible = dict(self.receipt, count=len(self.sent))
        return reply(visible, [IMAGE])[0], {"private": "REWARD_UNAVAILABLE"}

    def start(self, spec=mobile, selected="hybrid"):
        self.p = Policy(spec, self.native, self.root, selected)
        self.send("observe")

    def send(self, command, **payload):
        outer, data = self.p.handle("robot", dict(command=command, payload=payload))
        self.assertNotIn("REWARD_UNAVAILABLE", str(outer))
        self.outer = outer
        return data

    def test_three_modes(self):
        for spec in (twin, dojo, mobile):
            for mode in ("tool_only", "code_only", "hybrid"):
                tool, _ = spec.describe(mode)
                cmds = tool["inputSchema"]["properties"]["command"]["enum"]
                self.assertEqual("tool" in cmds, mode != "code_only")
                self.assertEqual("execute" in cmds, mode != "tool_only")
        self.start(selected="tool_only")
        self.assertIn("error", self.send("execute", code="call({'left':1})"))
        self.start(selected="code_only")
        self.assertIn("error", self.send("tool", left=1))
        self.assertEqual(len(self.sent), 2)

    def test_feedback_loop_and_replay(self):
        self.start()
        code = "x=call({'left':1})\nif x['count']==2:\n    result=call({'right':0})"
        data = self.send("execute", code=code)
        self.assertEqual(self.sent, [{}, {"left": 1}, {"right": 0}])
        self.assertEqual(data["result"], {"count": 3})
        self.assertEqual(len(self.outer["contentItems"]), 2)
        self.assertEqual(replay(self.root, 2)["output"], data)
        self.assertEqual(replay(self.root, 2, "result=call({'left':1})")["unused"], 1)
        with self.assertRaises(ValueError):
            replay(self.root, 2, "result=call({'right':1})")
        self.assertEqual(len(self.sent), 3)

    def test_observe_and_batch_isolation(self):
        self.p = Policy(mobile, self.native, self.root)
        self.assertEqual(self.send("tool", left=1)["code"], "OBSERVE_FIRST")
        self.send("observe")
        query = {"pixels": [[0, 0, 0]]}
        self.send("batch", calls=[query, {"left": 1}])
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(len(self.send("batch", calls=[query] * 2)["results"]), 2)
        self.assertEqual(
            self.send("execute", code="call({'hold':2})")["incident"]["code"], "ACCESS_DENIED"
        )
        self.assertEqual(len(self.sent), 3)

    def test_temporal_stop_and_resume(self):
        self.start(twin)
        self.receipt = {"tracking_stop": True, "incident": {"code": "TRACKING_ERROR"}}
        out = self.send(
            "execute", code="call({'op':'move','left':[0]*5})\ncall({'op':'open','side':'left'})"
        )
        self.assertTrue(out["stopped"])
        self.assertEqual(len(self.sent), 2)
        self.assertFalse(self.p.closed)
        self.assertEqual(len(self.outer["contentItems"]), 2)
        self.receipt = {}
        self.send("tool", op="look")
        self.assertEqual(len(self.sent), 3)

    def test_dojo_partial_stops_before_grip(self):
        self.start(dojo)
        self.receipt = {"feedback": {"status": "partial", "executed": 20}}
        out = self.send("execute", code="call({'hold':1})\ncall({'left_grip':0})")
        self.assertEqual(out["calls"], 1)
        self.assertTrue(out["stopped"])
        self.assertEqual(self.sent, [[], {"hold": 1}])

    def test_operation_cap_and_finish(self):
        self.start()
        self.assertIn(
            "error", self.send("execute", code="for i in range(7):\n    call({'left':1})")
        )
        self.assertEqual(self.p.used, 7)
        self.send("finish")
        self.send("tool", left=1)
        self.assertEqual(len(self.sent), 7)

    def test_duplicate_frames_only_for_consecutive_observe(self):
        self.start()
        self.assertEqual(len(self.outer["contentItems"]), 2)
        self.assertTrue(self.send("observe")["images_unchanged"])
        self.assertEqual(len(self.outer["contentItems"]), 1)
        self.assertEqual(self.send("observe", resend=True)["count"], 3)
        self.assertEqual(len(self.outer["contentItems"]), 2)
        self.assertIn("error", self.send("observe", resend=1))
        self.send("tool", left=1)
        self.assertEqual(len(self.outer["contentItems"]), 2)
        self.assertNotIn("images_unchanged", self.send("observe"))
        self.assertEqual(len(self.outer["contentItems"]), 2)
        changed = dict(IMAGE, imageUrl="data:image/png;base64,YQ==")
        self.p.handler = lambda *_: reply({}, [changed])
        self.assertNotIn("images_unchanged", self.send("observe"))
        self.assertEqual(len(self.outer["contentItems"]), 2)
        self.assertEqual(self.p.used, 6)

    def test_program_limits(self):
        self.start(twin)
        for source in (
            "import os",
            "call({'op':'finish'})",
            "while True: pass",
            "result=call.__class__",
        ):
            self.assertIn("error", self.send("execute", code=source))
        self.assertEqual(self.sent, [{"op": "look"}])

    def test_single_repeated_observation_keeps_live_state(self):
        (self.root / "run.json").write_text("{}")
        broker = RobotBroker(self.root)
        states = [dict(frame="rgb.png", count=i) for i in range(3)]
        with (
            patch("roz.agent.codex.command", side_effect=states) as native,
            patch.object(broker, "image", return_value=(IMAGE, "same")),
        ):

            def observe(**payload):
                return broker.handle("robot", dict(command="observe", payload=payload))

            self.assertEqual(len(observe()[0]["contentItems"]), 2)
            items = observe(resend=True)[0]["contentItems"]
            self.assertEqual(len(items), 1)
            data = json.loads(items[0]["text"])
            self.assertEqual(data["count"], 1)
            self.assertTrue(data["images_unchanged"])
            self.assertEqual(len(observe(resend=True)[0]["contentItems"]), 2)
            self.assertEqual(native.call_args.args[1], {"command": "observe"})
            self.assertFalse(observe(resend=1)[0]["success"])
            self.assertEqual(native.call_count, 3)

    def test_single_mode_cannot_inject_program(self):
        (self.root / "run.json").write_text("{}")
        with (
            patch.dict(os.environ, ROZ_POLICY_MODE="tool_only"),
            patch("roz.agent.codex.command", return_value={}) as native,
        ):
            broker = RobotBroker(self.root)

            def execute(**fields):
                return broker.handle(
                    "robot",
                    dict(
                        command="execute",
                        payload=dict(segment=dict(id="a", estimated_actions=5, **fields)),
                    ),
                )

            execute(code="for i in range(5): pass")
            native.assert_not_called()
            execute(operation=dict(name="gripper", arguments={"command": "open"}))
            self.assertEqual(
                native.call_args.args[1]["segment"]["code"], "result = gripper(command='open')"
            )
