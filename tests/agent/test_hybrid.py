"""在真实受限解释器和原生协议之间验证调度，仿真器响应由夹具提供。"""

import json
from dataclasses import replace
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from roz.benchmarks.libero.policy import session_policy
from roz.benchmarks.libero.queries import observation_for_model
from roz.benchmarks.libero import adapter as single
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

    def test_modes_explain_only_the_selected_single_arm_interface(self):
        enabled = single.session_tools({}, vla=False, learned=False)
        for selected in ("hybrid", "tool_only", "code_only"):
            text = single.instructions(enabled, selected)
            commands = single.INTERFACE.describe(selected)[0]["inputSchema"]["properties"][
                "command"
            ]["enum"]
            self.assertEqual("tool" in commands, 'tool 传 {"name"' in text)
            self.assertEqual("batch" in commands, "batch 传" in text)
            self.assertEqual('"operation":' in text, selected == "tool_only")
            self.assertEqual('"code":Python源码' in text, selected != "tool_only")
        self.assertRaises(ValueError, single.INTERFACE.describe, "all")

    def test_failed_image_does_not_grant_first_observation(self):
        self.p = Policy(mobile, lambda *_: reply({"error": "bad frame"}, [IMAGE], False), self.root)
        self.send("observe")
        self.assertFalse(self.p.observed)
        self.p.handler = self.native
        self.assertEqual(self.send("tool", left=1)["code"], "OBSERVE_FIRST")
        self.assertFalse(self.sent)
        self.send("observe")
        self.assertTrue(self.p.observed)

    def test_numeric_compaction_leaves_control_and_evidence_intact(self):
        value = 0.12345678901
        self.receipt = {"left": {"opening": value}, "other": value}
        self.start()
        displayed = json.loads(self.outer["contentItems"][0]["text"])
        self.assertEqual(displayed["left"]["opening"], round(value, 6))
        self.assertEqual(displayed["other"], value)
        result = self.send("execute", code="result=call({'left':0})['left']['opening']")
        self.assertEqual(result["result"], value)
        self.assertEqual(replay(self.root, 2)["output"], result)
        actual = json.loads((self.root / "policy-events.jsonl").read_text().splitlines()[-1])
        self.assertEqual(actual["receipt"]["left"]["opening"], value)

    def test_program_only_compacts_the_returned_sensor_reading(self):
        value = 0.12345678901
        self.receipt = {"state": {"finger": value}}
        self.start(dojo)
        raw = self.send("execute", code="result=call({'hold':1})")
        visible = json.loads(self.outer["contentItems"][0]["text"])
        self.assertEqual(visible["result"]["state"]["finger"], round(value, 6))
        self.assertEqual(raw["result"]["state"]["finger"], value)
        self.assertEqual(replay(self.root, 2)["output"], raw)
        self.send("execute", code="m=call({'hold':1})\nresult={'state': m['state']['finger']}")
        visible = json.loads(self.outer["contentItems"][0]["text"])
        self.assertEqual(visible["result"]["state"], value)
        self.assertEqual(visible["last"]["state"]["finger"], round(value, 6))
        self.receipt["feedback"] = {"status": "partial"}
        raw = self.send("execute", code="result=call({'hold':1})")
        visible = json.loads(self.outer["contentItems"][0]["text"])
        self.assertTrue(visible["stopped"])
        self.assertEqual(visible["last"]["state"]["finger"], round(value, 6))
        self.assertEqual(raw["last"]["state"]["finger"], value)
        self.send("execute", code=f"result={{'state': {value}}}")
        self.assertEqual(
            json.loads(self.outer["contentItems"][0]["text"])["result"]["state"], value
        )

    def test_single_observation_matches_only_identical_evidence(self):
        calibration = {"width": 512}
        state = {"eef": [1.0], "camera_calibration": calibration}
        packet = {"observation": state, "calibration": calibration, "frame": "current.png"}
        stdout = json.dumps({"result": {"actual": state, "status": "FAIL"}}) + "\n"
        raw = {"observation": packet, "program_output": {"stdout": stdout, "stderr": "notice"}}
        before = json.dumps(raw)
        brief = observation_for_model("execute", raw)
        self.assertEqual(json.dumps(raw), before)
        body = json.loads(brief["program_output"]["stdout"])["result"]
        self.assertEqual(body["actual"], {"same_as": "observation.observation"})
        self.assertEqual(body["status"], "FAIL")
        self.assertEqual(brief["program_output"]["stderr"], "notice")
        current = brief["observation"]["observation"]
        self.assertEqual(current["eef"], state["eef"])
        self.assertEqual(current["camera_calibration"], {"same_as": "calibration"})
        for other in (
            "",
            "log\n" + stdout,
            stdout.replace("1.0", "true"),
            stdout.replace("1.0", "2.0"),
        ):
            raw["program_output"]["stdout"] = other
            result = observation_for_model("execute", raw)
            self.assertEqual(result["program_output"], raw["program_output"])
        packet["calibration"] = {"width": 256}
        self.assertEqual(observation_for_model("observe", packet), packet)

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

    def test_rejected_request_debits_outer_cap_without_claiming_an_action(self):
        self.start(replace(twin, limit=3))
        bad = self.send("tool", op="look", resend=True)
        self.assertEqual(bad["policy_budget"]["requests_left"], 1)
        self.assertEqual(bad["policy_budget"]["operations_left"], 2)
        self.assertEqual(len(self.sent), 1)
        last = self.send("tool", op="measure", pixels=[[10, 10]])
        self.assertEqual(last["policy_budget"]["requests_left"], 0)
        self.assertIn("hint", last["policy_budget"])
        self.assertEqual(json.loads(self.outer["contentItems"][0]["text"]), last)
        self.assertIn("error", self.send("tool", op="move", left=[0] * 5))
        self.assertEqual(len(self.sent), 2)

    def test_program_debits_both_limits_without_overwriting_steps(self):
        self.receipt = {"remaining": 123}
        self.start(replace(dojo, limit=3))
        result = self.send("execute", code="for i in range(2):\n    result=call({'hold':1})")
        self.assertEqual(result["result"]["remaining"], 123)
        self.assertEqual(result["policy_budget"]["requests_left"], 1)
        self.assertEqual(result["policy_budget"]["operations_left"], 0)
        self.assertEqual(len(self.sent), 3)
        self.send("tool", hold=1)
        self.assertEqual(len(self.sent), 3)

    def test_first_resend_always_returns_the_current_image(self):
        self.start()
        self.assertEqual(self.send("observe", resend=True)["count"], 2)
        self.assertEqual(len(self.outer["contentItems"]), 2)
        self.assertTrue(self.send("observe")["images_unchanged"])
        self.assertEqual(self.p.used, 3)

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

    def test_rejected_move_keeps_current_readings_and_can_resend(self):
        self.start(dojo)
        self.receipt = dict(feedback={"status": "plan_rejected", "executed": 0}, remaining=71)
        result = self.send("tool", left=1)
        self.assertTrue(result["images_unchanged"])
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["remaining"], 71)
        self.assertEqual(result["feedback"], self.receipt["feedback"])
        self.assertEqual(len(self.outer["contentItems"]), 1)
        self.assertEqual(json.loads(self.outer["contentItems"][0]["text"]), result)
        self.receipt["feedback"]["status"] = "path_rejected"
        self.assertTrue(self.send("tool", right=1)["images_unchanged"])
        self.send("observe", resend=True)
        self.assertEqual(self.outer["contentItems"][1:], [IMAGE])
        self.assertEqual((self.p.used, self.p.requests), (4, 4))

    def test_dojo_reference_survives_observation_replay_and_program_access(self):
        self.receipt = {"home": {"x": 0.123456789}, "state": {"x": 3}}

        def visible():
            return json.loads(self.outer["contentItems"][0]["text"])

        self.start(dojo)
        self.assertEqual(visible()["home"]["x"], 0.123457)
        raw = self.send("tool", left=1)
        self.assertEqual(raw["home"], self.receipt["home"])
        self.assertNotIn("home", visible())
        self.assertEqual(visible()["state"], self.receipt["state"])
        code = "x=call({'left':1})\nresult=x['home']"
        result = self.send("execute", code=code)
        self.assertEqual(visible()["result"], self.receipt["home"])
        self.assertNotIn("home", visible()["last"])
        self.assertEqual(replay(self.root, 3)["output"], result)
        self.send("observe", resend=True)
        self.assertIn("home", visible())

    def test_dojo_tracking_error_stops_program_with_actual_feedback(self):
        self.start(dojo)
        self.receipt = {"feedback": {"status": "tracking_error", "executed": 3}}
        data = self.send("execute", code="call({'left':1})\nresult=call({'left_grip':0})")
        self.assertTrue(data["stopped"])
        self.assertEqual(data["last"]["feedback"], self.receipt["feedback"])
        self.assertEqual(len(self.sent), 2)
        self.assertEqual(self.outer["contentItems"][1:], [IMAGE])

    def test_dojo_program_selects_a_single_affordable_route(self):
        # 验证程序能根据预检回执跳过受阻或超出余量的方案。
        options = [{"left": [0, 0, z, 1, 0, 0, 0]} for z in (0.2, 0.3, 0.4, 0.5)]
        code = f"""options={options!r}
result = call({{"preview": options}})
for i in range(len(options)):
    path = result["paths"][i]
    if path["status"] == "planned" and path["planned"] <= result["remaining"]:
        result = call(options[i])
        break
"""
        paths = [
            {"status": "path_rejected"},
            {"status": "planned", "planned": 13},
            {"status": "planned", "planned": 12},
            {"status": "planned", "planned": 10},
        ]
        self.start(dojo)
        self.receipt = {"remaining": 9, "paths": paths}
        blocked = self.send("execute", code=code)
        self.assertEqual(blocked["calls"], 1)
        self.assertEqual(self.sent[1:], [{"preview": options}])
        self.receipt["remaining"] = 12
        chosen = self.send("execute", code=code)
        self.assertEqual(chosen["calls"], 2)
        self.assertEqual(self.sent[2:], [{"preview": options}, options[2]])
        self.assertEqual((self.p.requests, self.p.used), (3, 4))
        self.assertEqual(replay(self.root, 3)["output"], chosen)

    def test_movement_unknown_feedback_and_program_always_send_images(self):
        self.start(dojo)
        for feedback in (
            {},
            {"status": "plan_rejected"},
            {"status": "plan_rejected", "executed": False},
            {"status": "plan_rejected", "executed": 1},
            {"status": "complete", "executed": 0},
            {"status": "partial", "executed": 1},
        ):
            self.receipt["feedback"] = feedback
            self.assertNotIn("images_unchanged", self.send("tool", left=1))
            self.assertEqual(self.outer["contentItems"][1:], [IMAGE])
        self.receipt["feedback"] = {"status": "plan_rejected", "executed": 0}
        self.send("execute", code="result=call({'left':1})")
        self.assertEqual(self.outer["contentItems"][1:], [IMAGE])
        self.assertNotIn("images_unchanged", self.send("tool", right=1))

    def test_no_motion_requires_same_ordered_views_and_adjacent_success(self):
        second = dict(IMAGE, imageUrl="data:image/png;base64,YQ==")
        frames = [IMAGE, second]
        self.start(dojo)
        self.p.handler = lambda *_: reply(
            {"feedback": {"status": "plan_rejected", "executed": 0}}, frames
        )
        for group in ([IMAGE, second], [second, IMAGE], [second]):
            frames[:] = group
            self.assertNotIn("images_unchanged", self.send("tool", left=1))
            self.assertEqual(self.outer["contentItems"][1:], frames)
        self.assertTrue(self.send("tool", left=1)["images_unchanged"])
        self.assertIn("error", self.send("observe", resend=1))
        self.assertNotIn("images_unchanged", self.send("tool", left=1))
        self.send("observe")
        self.assertEqual(self.outer["contentItems"][1:], frames)

    def test_private_data_and_other_adapters_cannot_suppress_delivery(self):
        self.start(dojo)
        rejected = {"feedback": {"status": "plan_rejected", "executed": 0}}
        self.p.handler = lambda *_: (reply({"remaining": 8}, [IMAGE])[0], rejected)
        self.assertNotIn("images_unchanged", self.send("tool", left=1))
        self.assertEqual(self.outer["contentItems"][1:], [IMAGE])
        self.receipt = rejected
        self.start(mobile)
        self.assertNotIn("images_unchanged", self.send("tool", left=1))
        self.assertEqual(self.outer["contentItems"][1:], [IMAGE])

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
        broker = session_policy(self.root)
        states = [dict(frame="rgb.png", count=i) for i in range(3)]
        with (
            patch("roz.benchmarks.libero.policy.command", side_effect=states) as native,
            patch.object(broker.handler, "image", return_value=(IMAGE, "same")),
        ):

            def observe(**payload):
                return broker.handle("robot", dict(command="observe", payload=payload))

            self.assertEqual(len(observe()[0]["contentItems"]), 2)
            items = observe()[0]["contentItems"]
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
            patch("roz.benchmarks.libero.policy.command", return_value={}) as native,
        ):
            broker = session_policy(self.root)
            broker.observed = True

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
