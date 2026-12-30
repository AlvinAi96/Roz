"""用本地假客户端比较开启采集前后的真实请求，不连接模型或仿真器。"""

import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from roz import settings
from roz.agent.provider import ProductClient
from roz.benchmarks import interface_for
from roz.runtime.policy import Policy, reply


def camera(name):
    data = base64.b64encode(b"\x89PNG\r\n\x1a\n" + name).decode()
    return dict(type="inputImage", imageUrl="data:image/png;base64," + data)


def request(number, command, **payload):
    args = dict(command=command, payload=payload)
    return dict(method="item/tool/call", id=number, params=dict(tool="robot", arguments=args))


def item(kind, text):
    return dict(method="item/completed", params=dict(item=dict(type=kind, text=text)))


def client_for(events, steering="turn"):
    client = ProductClient()
    client.cwd = Path("/fixture-empty-workspace")
    client.inherited = {}
    client.pending = list(events)
    client.send = Mock()
    client.request = Mock(
        side_effect=lambda method, params, **kwargs: {
            "thread/start": dict(
                thread=dict(id="fixture"), model="fixture", reasoningEffort="high"
            ),
            "turn/start": dict(turn=dict(id="turn")),
            "turn/steer": dict(turnId=steering),
        }[method]
    )
    return client


DONE = dict(method="turn/completed", params=dict(turn=dict(status="completed")))


class InteractionTests(unittest.TestCase):
    def session(self, suite, root):
        frames = [camera(b"head"), camera(b"wrist")]
        public, _ = reply({"step": 0, "p": 1.23}, frames)
        return Policy(
            interface_for(suite),
            Mock(return_value=(public, {"host_only": "HIDDEN_VERDICT"})),
            root,
            selected="hybrid",
        )

    def test_four_suites_record_only_delivered_frames_and_visible_text(self):
        counts = dict(inputTokens=20, cachedInputTokens=5, outputTokens=4, totalTokens=24)
        events = [
            request(71, "observe"),
            request(72, "observe", resend=True),
            item("reasoning", "HIDDEN_REASONING"),
            item("contextCompaction", "HIDDEN_CONTEXT"),
            request(73, "plan", stages=[dict(id="a", goal="拿起杯子")]),
            dict(
                method="thread/tokenUsage/updated",
                params=dict(tokenUsage=dict(last=counts, total=counts)),
            ),
            item("agentMessage", "已提交"),
            DONE,
        ]
        for suite in settings.SUITES:
            with self.subTest(suite=suite), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                plain = self.session(suite, root / "plain")
                logged = self.session(suite, root / "logged")
                for s in (plain, logged):
                    s.root.mkdir()
                before, after = client_for(events), client_for(events)
                baseline = before.run(
                    "拿杯子",
                    plain.instructions,
                    [plain.tool],
                    plain.handle,
                    timeout=60,
                    initial_observation=True,
                    max_tools=plain.spec.limit,
                )
                result = logged.run(after, "拿杯子", 60)
                self.assertEqual(baseline["status"], "completed")
                self.assertEqual(result["status"], baseline["status"])
                self.assertEqual(before.send.call_args_list, after.send.call_args_list)
                self.assertEqual(before.request.call_args_list, after.request.call_args_list)
                self.assertEqual(plain.handler.call_args_list, logged.handler.call_args_list)
                self.assertEqual(plain.requests, logged.requests)
                self.assertEqual(plain.used, logged.used)
                self.assertNotIn("initial", result)
                path = logged.root / "private/interactions.json"
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                raw = path.read_text()
                self.assertNotIn("HIDDEN_", raw)
                self.assertNotIn("base64", raw)
                data = json.loads(raw)
                self.assertEqual(data["schema"], "roz.interactions.v1")
                self.assertEqual(data["benchmark"], suite)
                self.assertEqual(data["limits"]["calls"], logged.spec.limit)
                self.assertEqual(data["counts"], dict(requests=4, operations=3))
                self.assertEqual(data["initial"]["base_instructions"], logged.instructions)
                self.assertEqual(data["initial"]["dynamic_tools"], [logged.tool])
                self.assertEqual(data["initial"]["prompt"], "拿杯子")
                timeline = data["events"]
                self.assertEqual([e["at"] for e in timeline], sorted(e["at"] for e in timeline))
                self.assertEqual(timeline[0]["origin"], "host")
                first = after.request.call_args_list[1].args[1]["input"]
                self.assertEqual(timeline[1]["text"], first[1]["text"])
                for name, wire in zip(timeline[1]["images"], first[2:], strict=True):
                    stored = (logged.root / "policy-frames" / name).read_bytes()
                    self.assertEqual(stored, base64.b64decode(wire["url"].split(",")[1]))
                feedback = [e for e in timeline if e["kind"] == "feedback"]
                self.assertFalse(feedback[1]["images"])
                self.assertTrue(json.loads(feedback[1]["text"])["images_unchanged"])
                self.assertEqual(feedback[2]["images"], feedback[0]["images"])
                self.assertEqual(feedback[2]["channel"], "turn/steer")
                self.assertEqual(timeline[-4]["call_id"], 73)
                self.assertEqual(timeline[-4]["request"], 4)
                self.assertEqual(timeline[-4]["arguments"], events[4]["params"]["arguments"])
                self.assertEqual(timeline[-2]["last"], counts)
                self.assertEqual(timeline[-1]["text"], "已提交")

    def test_program_records_wire_text_and_only_last_images(self):
        code = 'x = call({"op": "look"})\nresult = call({"op": "look"})'
        client = client_for([request(95, "execute", goal="复查", code=code), DONE])
        with tempfile.TemporaryDirectory() as tmp:
            policy = self.session("robotwin", tmp)
            policy.handler.side_effect = [
                reply({"step": i}, [camera(name)])
                for i, name in enumerate((b"start", b"intermediate", b"final"))
            ]
            result = policy.run(client, "task", 60)
            self.assertEqual(result["status"], "completed")
            trace = json.loads((Path(tmp) / "private/interactions.json").read_text())
            self.assertEqual(trace["counts"], {"requests": 2, "operations": 3})
            prompt, response = trace["events"][-2:]
            self.assertEqual(prompt["arguments"]["payload"]["code"], code)
            tool_reply = client.request.call_args_list[-1].kwargs["tool_reply"]["result"]
            self.assertEqual(response["text"], tool_reply["contentItems"][0]["text"])
            self.assertEqual(json.loads(response["text"])["calls"], 2)
            self.assertEqual(len(response["images"]), 1)
            folder = Path(tmp) / "policy-frames"
            self.assertEqual(len(list(folder.glob("*.png"))), 3)
            self.assertTrue((folder / response["images"][0]).read_bytes().endswith(b"final"))

    def test_missing_ack_is_not_a_delivery_and_logs_are_redacted(self):
        with tempfile.TemporaryDirectory() as tmp:
            policy = self.session("robotwin", tmp)
            value = "fixture" + "Test" + "Value"
            client = client_for(
                [item("agentMessage", "password=" + value), request(30, "observe", resend=True)],
                steering="other",
            )
            result = policy.run(client, "password=" + value, 60)
            self.assertEqual(result["status"], "failed")
            raw = (Path(tmp) / "private/interactions.json").read_text()
            self.assertNotIn(value, raw)
            self.assertIn("[REDACTED]", raw)
            self.assertIn(value, client.request.call_args_list[1].args[1]["input"][0]["text"])
            data = json.loads(raw)
            self.assertEqual(data["status"], "failed")
            self.assertEqual(data["events"][-1]["kind"], "request")

    def test_private_path_failure_keeps_result_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for kind in ("symlink", "exists"):
                run = root / kind
                run.mkdir()
                folder = run / "private"
                if kind == "symlink":
                    folder.symlink_to(root, target_is_directory=True)
                else:
                    folder.mkdir()
                    (folder / "interactions.json").write_text("original")
                with self.assertLogs("roz.runtime.policy.interactions", "WARNING"):
                    result = self.session("behavior", run).run(client_for([DONE]), "task", 60)
                self.assertEqual(result["status"], "completed")
            self.assertFalse((root / "interactions.json").exists())
            self.assertEqual((folder / "interactions.json").read_text(), "original")
