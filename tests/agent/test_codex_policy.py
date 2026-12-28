import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from roz.benchmarks.libero.policy import session_policy
from roz.benchmarks.libero.adapter import INTERFACE
from roz.agent.provider import ProductClient, clean_profile, empty_resource_discovery
from roz.envs.tabletop import Tabletop
from roz.runtime.session import Runtime


class ProductPolicyBoundaryTests(unittest.TestCase):
    def observed_session(self, root):
        session = session_policy(root)
        frame = "artifacts/frames/first.png"
        (root / frame).write_bytes(b"fixture observation")
        with patch("roz.benchmarks.libero.policy.command", return_value={"frame": frame}):
            response, _ = session.handle("robot", dict(command="observe", payload={}))
        self.assertTrue(response["success"] and session.observed)
        return session

    def test_fresh_profile_keeps_model_choice_and_omits_user_data_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = root / "original"
            original.mkdir()
            (original / "auth.json").write_text("fixture authentication; never copied")
            (original / "config.toml").write_text(
                'model="fixture-model"\nmodel_reasoning_effort="high"\n[mcp_servers.private]\ncommand="NEVER_INHERIT_THIS"\n'
            )
            profile = root / "clean"
            inherited = clean_profile(profile, original)
            self.assertEqual(inherited["model"], "fixture-model")
            self.assertTrue((profile / "auth.json").is_symlink())
            content = (profile / "config.toml").read_text()
            self.assertNotIn("NEVER_INHERIT_THIS", content)
            self.assertNotIn("respect_system_proxy", content)
            self.assertIn("shell_tool = false", content)
            self.assertIn("project_doc_max_bytes = 0", content)
            self.assertIn('sandbox_mode = "read-only"', content)

    def test_frozen_model_profile_overrides_personal_model_preferences(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = Path(tmp) / "original"
            original.mkdir()
            (original / "auth.json").write_text("fixture")
            (original / "config.toml").write_text(
                'model="personal"\nmodel_reasoning_effort="low"\nservice_tier="fast"\n[features]\nfast_mode=true\nrespect_system_proxy=true\nplugins=true\n'
            )
            pinned = {"model": "fixture-pinned", "model_reasoning_effort": "high"}
            profile = Path(tmp) / "profile"
            self.assertEqual(clean_profile(profile, original, pinned), pinned)
            content = (profile / "config.toml").read_text()
            self.assertNotIn("personal", content)
            self.assertNotIn("service_tier", content)
            self.assertNotIn("fast_mode", content)
            self.assertIn("respect_system_proxy = true", content)
            self.assertIn("plugins = false", content)
            self.assertNotIn("plugins = true", content)

    def test_provider_model_mismatch_stops_before_starting_billable_turn(self):
        client = self.client([])
        client.model_config = {"model": "fixture-pinned"}
        with patch.object(client, "request", wraps=client.request) as request:
            with self.assertRaisesRegex(RuntimeError, "在线推理未开始"):
                client.run(
                    "instruction",
                    "generic base",
                    [INTERFACE.describe("hybrid")[0]],
                    lambda *a: None,
                )
        request.assert_called_once()
        method, params = request.call_args.args
        self.assertEqual(method, "thread/start")
        self.assertEqual(params["model"], "fixture-pinned")

    def test_provider_effort_mismatch_also_stops_before_inference(self):
        client = self.client([])
        client.model_config = {"model": "fixture-model", "model_reasoning_effort": "high"}
        reply = {
            "thread": {"id": "fixture-thread"},
            "model": "fixture-model",
            "reasoningEffort": "low",
        }
        with patch.object(client, "request", return_value=reply) as request:
            with self.assertRaisesRegex(RuntimeError, "声明推理强度 high"):
                client.run(
                    "instruction",
                    "generic base",
                    [INTERFACE.describe("hybrid")[0]],
                    lambda *a: None,
                )
        request.assert_called_once()

    def test_only_empty_resource_discovery_is_admitted(self):
        def item(text):
            return {"status": "completed", "result": {"content": [{"type": "text", "text": text}]}}

        self.assertTrue(empty_resource_discovery(item('{"resources":[]}')))
        self.assertTrue(
            empty_resource_discovery(item('{"resourceTemplates":[],"nextCursor":null}'))
        )
        for value in (
            '{"resources":[{"uri":"file:///private"}]}',
            '{"contents":["secret"]}',
            "not JSON",
        ):
            self.assertFalse(empty_resource_discovery(item(value)))

    def client(self, events):
        client = ProductClient()
        client.cwd = Path("/fixture-empty-workspace")
        client.inherited = {"model": "fixture-model"}
        client.request = lambda method, params, **kwargs: {
            "thread": {"id": "fixture-thread"},
            "model": "fixture-model",
        }
        client.pending = list(events)
        client.sent = []
        client.send = lambda value: client.sent.append(value)
        return client

    def test_first_observation_only_sends_public_state_and_ordered_images(self):
        import base64

        items = [{"type": "inputText", "text": '{"position":1}'}]
        for camera in (b"head", b"left", b"right"):
            encoded = base64.b64encode(b"\x89PNG\r\n\x1a\n" + camera).decode()
            items.append({"type": "inputImage", "imageUrl": "data:image/png;base64," + encoded})
        frames = {"success": True, "contentItems": items, "host_only": "CANARY_A"}
        private = {"status": "CANARY_B"}
        call = {"tool": "robot", "arguments": {"command": "finish", "payload": {}}}
        client = self.client(
            [
                {"method": "item/tool/call", "id": 9, "params": call},
                {"method": "turn/completed", "params": {"turn": {"status": "completed"}}},
            ]
        )
        client.request = Mock(wraps=client.request)
        handler = Mock(side_effect=[(frames, private), ({"success": True, "contentItems": []}, {})])
        result = client.run(
            "task",
            "rules",
            [INTERFACE.describe("hybrid")[0]],
            handler,
            max_tools=2,
            initial_observation=True,
        )
        self.assertEqual(result["status"], "completed")
        self.assertEqual(handler.call_count, 2)
        self.assertEqual(
            handler.call_args_list[0].args, ("robot", {"command": "observe", "payload": {}})
        )
        method, params = client.request.call_args_list[1].args
        self.assertEqual(method, "turn/start")
        inputs = params["input"]
        self.assertEqual(inputs[0], {"type": "text", "text": "task"})
        self.assertIn('{"position":1}', inputs[1]["text"])
        self.assertEqual(
            inputs[2:], [{"type": "image", "url": item["imageUrl"]} for item in items[1:]]
        )
        self.assertNotIn("CANARY", json.dumps(params))
        self.assertEqual(len(client.sent), 1)
        first, second = result["tool_transcript"]
        self.assertEqual([first["origin"], second["origin"]], ["host", "model"])
        self.assertEqual(first["reply"], private)
        self.assertEqual(first["image_channel"], "turn/start")
        self.assertNotIn("image_channel", second)
        self.assertEqual(first["delivery"], {"images": 3, "text_bytes": len(items[0]["text"])})
        self.assertGreaterEqual(second["timing"]["since_previous_reply_s"], 0)

    def test_invalid_first_observation_stops_before_turn(self):
        state = {"type": "inputText", "text": "{}"}
        for reply in [
            {"success": False, "contentItems": [state]},
            {"success": True, "contentItems": []},
            {"success": True, "contentItems": [{"type": "inputText", "text": "[]"}]},
            {
                "success": True,
                "contentItems": [state, {"type": "inputImage", "imageUrl": "file:///secret"}],
            },
            {
                "success": True,
                "contentItems": [
                    state,
                    {"type": "inputImage", "imageUrl": "data:image/png;base64,QQ=="},
                ],
            },
            {"success": True, "contentItems": [state, {"type": "inputText", "text": "hidden"}]},
        ]:
            with self.subTest(reply=reply):
                client = self.client([])
                client.request = Mock(wraps=client.request)
                handler = Mock(return_value=(reply, {}))
                result = client.run(
                    "task",
                    "rules",
                    [INTERFACE.describe("hybrid")[0]],
                    handler,
                    initial_observation=True,
                )
                self.assertEqual(result["status"], "failed")
                client.request.assert_called_once()
                handler.assert_called_once()
                self.assertNotIn("delivery", result["tool_transcript"][0])

    def test_first_observation_consumes_budget_and_respects_cancellation(self):
        for cap, cancel, count in [(0, False, 0), (2, True, 0), (1, False, 1)]:
            with self.subTest(cap=cap, cancel=cancel):
                client = self.client(
                    [
                        {
                            "method": "item/tool/call",
                            "id": 10,
                            "params": {
                                "tool": "robot",
                                "arguments": {"command": "finish", "payload": {}},
                            },
                        }
                    ]
                )
                if cancel:
                    client.cancel_event = Mock()
                    client.cancel_event.is_set.return_value = True
                handler = Mock(
                    return_value=(
                        {"success": True, "contentItems": [{"type": "inputText", "text": "{}"}]},
                        {},
                    )
                )
                result = client.run(
                    "task",
                    "rules",
                    [INTERFACE.describe("hybrid")[0]],
                    handler,
                    max_tools=cap,
                    initial_observation=True,
                )
                self.assertEqual(handler.call_count, count)
                self.assertEqual(result["status"], "failed")
                self.assertIsNone(result["provider_usage"])

    def test_camera_delivery_failure_never_repeats_an_operation(self):
        call = {"id": 8, "method": "item/tool/call", "params": {"tool": "robot"}}
        for ack in [ConnectionError("offline"), None, {"turnId": "old-turn"}]:
            with self.subTest(ack=ack):
                client = self.client([call, call])
                client.request = Mock(
                    side_effect=[
                        client.request("thread/start", {}),
                        {"turn": {"id": "active"}},
                        ack,
                    ]
                )
                handler = Mock(
                    return_value=(
                        {
                            "success": True,
                            "contentItems": [
                                {"type": "inputText", "text": "{}"},
                                {
                                    "type": "inputImage",
                                    "imageUrl": "data:image/png;base64,iVBORw0KGgo=",
                                },
                            ],
                        },
                        {"executed": 1},
                    )
                )
                result = client.run("", "", [INTERFACE.describe("hybrid")[0]], handler)
                handler.assert_called_once()
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["tool_transcript"][0]["reply"], {"executed": 1})
                self.assertNotIn("delivery", result["tool_transcript"][0])
                self.assertEqual([row["method"] for row in client.sent], ["turn/interrupt"])
                if isinstance(ack, ConnectionError):
                    self.assertFalse(result["incident"]["evidence"]["replay"])

    def test_camera_delivery_rejects_foreign_urls_and_expired_turns(self):
        client = self.client([])
        client.request = Mock()
        text = {"type": "inputText", "text": "{}"}

        def picture(url):
            return {"type": "inputImage", "imageUrl": url}

        frame = picture("data:image/png;base64,iVBORw0KGgo=")
        for items, turn, error in [
            ([text, picture("file:///host")], "current", ValueError),
            ([frame], "current", ValueError),
            ([text, frame], None, ValueError),
            ([text, frame], "current", TimeoutError),
        ]:
            with self.subTest(items=items, turn=turn), self.assertRaises(error):
                client.send_reply(1, {"success": True, "contentItems": items}, "session", turn, 0)
        client.request.assert_not_called()
        self.assertFalse(client.sent)

    def test_camera_and_state_sent_together_before_waiting_for_matching_turn(self):
        client = ProductClient()
        client.process = Mock()
        picture = "data:image/png;base64,iVBORw0KGgo="
        state = {"type": "inputText", "text": "已走三步"}
        reply = {
            "success": True,
            "contentItems": [state, {"type": "inputImage", "imageUrl": picture}],
        }
        queued = {"id": 1, "method": "item/tool/call", "params": {"tool": "robot"}}

        def incoming():
            stream = client.process.stdin
            stream.write.assert_called_once()
            stream.flush.assert_called_once()
            steer, response = map(json.loads, stream.write.call_args.args[0].splitlines())
            self.assertEqual(steer["method"], "turn/steer")
            self.assertEqual(steer["params"]["expectedTurnId"], "active")
            self.assertEqual(steer["params"]["input"], [{"type": "image", "url": picture}])
            self.assertEqual(
                response, {"id": 8, "result": {"success": True, "contentItems": [state]}}
            )
            yield queued
            yield {"id": steer["id"], "result": {"turnId": "active"}}

        client.read = Mock(side_effect=incoming())
        client.send_reply(8, reply, "session", "active", time.monotonic() + 30)
        self.assertEqual(client.pending, [queued])
        self.assertEqual(len(reply["contentItems"]), 2)

    def test_queued_tool_call_does_not_count_as_camera_ack(self):
        client = ProductClient()
        client.send = Mock()
        other = {"id": 1, "method": "item/tool/call", "params": {"tool": "robot"}}
        client.read = Mock(side_effect=[other, {"id": 1, "result": {"turnId": "active"}}])
        self.assertEqual(client.request("turn/steer", {}), {"turnId": "active"})
        self.assertEqual(client.pending, [other])

    def test_lost_stream_records_receipt_without_replay(self):
        call = {"id": 7, "method": "item/tool/call", "params": {"tool": "robot"}}
        client = self.client([call])
        client.read = Mock(side_effect=ConnectionError("offline"))
        handler = Mock(return_value=({"success": True}, {"executed": 1}))
        result = client.run("", "", [INTERFACE.describe("hybrid")[0]], handler)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["incident"]["code"], "STREAM_LOST")
        self.assertEqual(
            result["incident"]["evidence"], dict(call_id=7, receipt=True, replay=False)
        )
        handler.assert_called_once()
        result = self.client([call]).run(
            "", "", [INTERFACE.describe("hybrid")[0]], Mock(side_effect=ConnectionError())
        )
        self.assertNotIn("incident", result)

    def test_cancelled_pending_call_never_reaches_handler(self):
        handler = Mock()
        client = self.client([{"id": 1, "method": "item/tool/call", "params": {"tool": "robot"}}])
        client.cancel_event = Mock()
        client.cancel_event.is_set.return_value = True
        result = client.run("", "", [INTERFACE.describe("hybrid")[0]], handler)
        handler.assert_not_called()
        self.assertIn("InterruptedError", result["error"])
        self.assertNotIn("incident", result)

    def test_expired_pending_call_never_reaches_handler(self):
        from roz.checks.common.budget import deadline

        handler = Mock()
        client = self.client([{"id": 1, "method": "item/tool/call", "params": {"tool": "robot"}}])
        result = client.run("", "", [INTERFACE.describe("hybrid")[0]], handler, timeout=0)
        self.assertEqual(result["incident"]["code"], "DEADLINE_REACHED")
        self.assertEqual(result["status"], "failed")
        handler.assert_not_called()
        self.assertIsNone(deadline.get())

    def test_generated_tool_requests_and_actual_usage_have_auditable_transcript(self):
        events = [
            {
                "id": 9,
                "method": "item/tool/call",
                "params": {"tool": "robot", "arguments": {"command": "observe", "payload": {}}},
            },
            {
                "method": "thread/tokenUsage/updated",
                "params": {"tokenUsage": {"total": {"inputTokens": 17, "outputTokens": 8}}},
            },
            {
                "method": "item/completed",
                "params": {"item": {"type": "reasoning", "text": "MUST_NOT_RECORD"}},
            },
            {
                "method": "item/completed",
                "params": {"item": {"type": "agentMessage", "text": "finished"}},
            },
            {"method": "turn/completed", "params": {"turn": {"status": "completed"}}},
        ]
        client = self.client(events)
        client.request = Mock(
            side_effect=[
                client.request("thread/start", {}),
                {"turn": {"id": "camera-turn"}},
                {"turnId": "camera-turn"},
            ]
        )
        result = client.run(
            "instruction",
            "generic base",
            [INTERFACE.describe("hybrid")[0]],
            lambda name, args: (
                {
                    "success": True,
                    "contentItems": [
                        {"type": "inputText", "text": "反馈"},
                        {"type": "inputImage", "imageUrl": "data:image/png;base64,iVBORw0KGgo="},
                    ],
                },
                {"observed": True},
            ),
        )
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["tool_transcript"]), 1)
        timing = result["tool_transcript"][0]["timing"]
        self.assertEqual(result["tool_transcript"][0]["delivery"], {"images": 1, "text_bytes": 6})
        self.assertEqual(result["tool_transcript"][0]["image_channel"], "turn/steer")
        self.assertEqual(
            client.request.call_args.args,
            (
                "turn/steer",
                {
                    "threadId": "fixture-thread",
                    "expectedTurnId": "camera-turn",
                    "input": [{"type": "image", "url": "data:image/png;base64,iVBORw0KGgo="}],
                },
            ),
        )
        self.assertEqual(
            client.request.call_args.kwargs["tool_reply"],
            {
                "id": 9,
                "result": {
                    "success": True,
                    "contentItems": [{"type": "inputText", "text": "反馈"}],
                },
            },
        )
        self.assertFalse(client.sent)
        self.assertIsNone(timing["since_previous_reply_s"])
        self.assertGreaterEqual(timing["received_offset_s"], 0)
        self.assertGreaterEqual(timing["host_handling_s"], 0)
        self.assertGreaterEqual(timing["reply_send_s"], 0)
        self.assertEqual(result["provider_usage"]["inputTokens"], 17)
        self.assertEqual(result["usage_events"][0]["total"], result["provider_usage"])
        self.assertIsNone(result["usage_events"][0]["last"])
        self.assertNotIn("MUST_NOT_RECORD", json.dumps(result))

    def test_terminal_failure_keeps_known_code_and_omits_provider_text(self):
        for code, expected in (
            ("usageLimitExceeded", {"code": "usageLimitExceeded"}),
            (
                {"responseStreamDisconnected": {"httpStatusCode": 503, "details": "PRIVATE"}},
                {"code": "responseStreamDisconnected", "http_status": 503},
            ),
            ({"PRIVATE_ACCOUNT": {"httpStatusCode": 401}}, None),
            (None, None),
        ):
            with self.subTest(code=code):
                client = self.client(
                    [
                        {
                            "method": "turn/completed",
                            "params": {
                                "turn": {
                                    "status": "failed",
                                    "error": {"codexErrorInfo": code, "message": "PRIVATE"},
                                }
                            },
                        }
                    ]
                )
                client.request = lambda method, params: {
                    "thread": {"id": "fixture-thread"},
                    "turn": {"id": "fixture-turn"},
                }
                result = client.run(
                    "instruction",
                    "generic base",
                    [INTERFACE.describe("hybrid")[0]],
                    lambda *a: None,
                )
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["provider_error"], expected)
                self.assertNotIn("PRIVATE", json.dumps(result))
                self.assertFalse(client.sent)

    def test_connection_failure_before_first_event_interrupts_the_started_turn(self):
        client = self.client([])
        client.request = lambda method, params: {
            "thread": {"id": "fixture-thread"},
            "turn": {"id": "fixture-turn"},
        }
        with patch.object(client, "read", side_effect=TimeoutError("fixture deadline")):
            result = client.run(
                "instruction", "generic base", [INTERFACE.describe("hybrid")[0]], lambda *a: None
            )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(client.sent[0]["method"], "turn/interrupt")
        self.assertEqual(client.sent[0]["params"]["turnId"], "fixture-turn")

    def test_non_product_tool_invalidates_episode_before_robot_dispatch(self):
        client = self.client(
            [
                {
                    "method": "item/started",
                    "params": {
                        "item": {
                            "type": "mcpToolCall",
                            "server": "codex",
                            "tool": "read_mcp_resource",
                        }
                    },
                }
            ]
        )
        calls = []
        result = client.run(
            "instruction",
            "generic base",
            [INTERFACE.describe("hybrid")[0]],
            lambda *a: calls.append(a),
        )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(calls, [])
        self.assertEqual(result["protocol_violation"]["tool"], "read_mcp_resource")

    def test_interrupted_usage_snapshot_is_not_a_complete_accounting_receipt(self):
        from roz.benchmarks.libero.policy import run

        for status in ("completed", "failed"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as tmp:
                r = Runtime(Path(tmp) / "run", Tabletop(1, 30))
                result = {
                    "thread_id": "fixture-thread",
                    "model": "fixture-model",
                    "status": status,
                    "error": None if status == "completed" else "fixture interruption",
                    "visible_messages": [],
                    "tool_transcript": [],
                    "isolation": {},
                    "provider_usage": {"inputTokens": 17, "outputTokens": 8},
                    "provider_usage_scope": "fixture cumulative receipt",
                }
                requests = []

                def host(root, data):
                    requests.append(data)
                    return r.context() if data["command"] == "context" else {"sealed": True}

                with (
                    patch("roz.benchmarks.libero.policy.ProductClient") as factory,
                    patch("roz.benchmarks.libero.policy.command", side_effect=host),
                ):
                    factory.return_value.run.return_value = result
                    run(r.records.root)
                call = next(x["call"] for x in requests if x["command"] == "model-call")
                self.assertEqual(
                    call["usage"]["input_tokens"], 17 if status == "completed" else None
                )
                self.assertEqual(
                    call["usage"]["output_tokens"], 8 if status == "completed" else None
                )
                self.assertEqual(call["response"]["usage_receipt"]["snapshot"]["inputTokens"], 17)
                self.assertEqual(
                    call["response"]["usage_receipt"]["terminal_turn_observed"],
                    status == "completed",
                )

    def test_long_transcript_is_archived_before_sending_a_small_usage_receipt(self):
        import hashlib
        import json

        from roz.benchmarks.libero.policy import run
        from roz.records.store import dumps
        from roz.runtime.client import MAX_REQUEST

        with tempfile.TemporaryDirectory() as tmp:
            runtime = Runtime(Path(tmp) / "run", Tabletop(1, 30))
            result = {
                "thread_id": "long-fixture",
                "model": "fixture-model",
                "status": "completed",
                "visible_messages": [],
                "tool_transcript": [{"result": "夹" * (MAX_REQUEST // 2)}],
                "isolation": {},
                "provider_usage": {"inputTokens": 27, "outputTokens": 5},
            }
            calls = []

            def host(root, data):
                if data["command"] == "context":
                    return runtime.context()
                if data["command"] == "model-call":
                    call = data["call"]
                    envelope = {"call_id": "0" * 32, "tool": "model-call", "args": {"call": call}}
                    self.assertLess(len(dumps(envelope).encode()) + 1, MAX_REQUEST)
                    receipt = call["response"]["archive"]
                    archived = (Path(root) / receipt["path"]).read_bytes()
                    self.assertEqual(hashlib.sha256(archived).hexdigest(), receipt["sha256"])
                    self.assertEqual(
                        json.loads(archived)["tool_transcript"], result["tool_transcript"]
                    )
                    self.assertEqual(call["usage"]["input_tokens"], 27)
                calls.append(data["command"])
                return {"sealed": True}

            with (
                patch("roz.benchmarks.libero.policy.ProductClient") as factory,
                patch("roz.benchmarks.libero.policy.command", side_effect=host),
            ):
                factory.return_value.run.return_value = result
                run(runtime.records.root)
            self.assertEqual(calls, ["model-call", "finish"])

    def test_unknown_future_tool_item_is_rejected(self):
        client = self.client(
            [
                {
                    "method": "item/started",
                    "params": {"item": {"type": "futureFileTool", "tool": "read_file"}},
                }
            ]
        )
        result = client.run(
            "instruction", "generic base", [INTERFACE.describe("hybrid")[0]], lambda *a: None
        )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["observed_item_types"], ["futureFileTool"])

    def test_broker_cannot_read_private_images_or_override_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Runtime(Path(tmp) / "run", Tabletop(1, 30))
            broker = self.observed_session(r.records.root)
            (r.records.root / "private/secret.png").write_bytes(b"not exposed")
            (r.records.root / "artifacts/frames/link.png").symlink_to(
                r.records.root / "private/secret.png"
            )
            for path in (
                "private/secret.png",
                "artifacts/frames/../private/secret.png",
                "artifacts/frames/link.png",
            ):
                with self.assertRaises(ValueError):
                    broker.handler.image(path)
            with patch(
                "roz.benchmarks.libero.policy.command", return_value={"observation": {}}
            ) as request:
                response, _ = broker.handle(
                    "robot", {"command": "observe", "payload": {"command": "model-call"}}
                )
                self.assertFalse(response["success"])
                request.assert_not_called()
                reply, rejected = broker.handle(
                    "robot", {"command": "tool", "payload": {"name": "record_model_call"}}
                )
                self.assertFalse(reply["success"])
                self.assertEqual(rejected["error"], "INVALID_ARGUMENT")
                request.assert_not_called()
                next_reply, _ = broker.handle("robot", {"command": "observe", "payload": {}})
                self.assertTrue(next_reply["success"])

    def test_compare_candidates_preserves_image_mapping_after_missing_crop(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Runtime(Path(tmp) / "run", Tabletop(1, 30))
            broker = self.observed_session(r.records.root)
            relative = "artifacts/frames/sample.png"
            (r.records.root / relative).write_bytes(b"fixture image")
            with patch("roz.benchmarks.libero.policy.command") as request:

                def compare(ids):
                    return broker.handle(
                        "robot",
                        {"command": "compare_candidates", "payload": {"candidate_ids": ids}},
                    )

                for invalid in (["a"], ["a", "a"], ["a", 2], list("abcdefg")):
                    self.assertFalse(compare(invalid)[0]["success"])
                request.assert_not_called()
                request.side_effect = [{"status": "UNKNOWN"}, {"artifacts": {"rgb": relative}}]
                reply, record = compare(["a", "b"])
                items = json.loads(reply["contentItems"][0]["text"])["results"]
                self.assertEqual(items, record["results"])
                self.assertNotIn("inline_image_index", items[0])
                self.assertEqual(items[1]["candidate_id"], "b")
                self.assertEqual(items[1]["inline_image_index"], 1)
                self.assertEqual(reply["contentItems"][1]["type"], "inputImage")
                self.assertEqual(
                    [c.args[1]["name"] for c in request.call_args_list], ["inspect_candidate"] * 2
                )
            r.finish()

    def test_batch_validates_before_dispatching_and_keeps_order_and_evidence(self):
        from roz.runtime.client import SessionError

        with tempfile.TemporaryDirectory() as tmp:
            r = Runtime(Path(tmp) / "run", Tabletop(1, 30))
            broker = self.observed_session(r.records.root)
            relative = "artifacts/frames/sample.png"
            (r.records.root / relative).write_bytes(b"fixture image")
            queries = [
                {"name": "capture", "arguments": {"camera": "agentview"}},
                {"name": "measure_region", "arguments": {"capture_id": "old-frame"}},
                {"name": "solve_ik", "arguments": {"position": [0, 0, 0]}},
            ]
            with patch("roz.benchmarks.libero.policy.command") as request:
                for invalid in (
                    [*queries, {"name": "step", "arguments": {}}],
                    [*queries, {"name": "record_model_call", "arguments": {}}],
                    [*queries, {"name": "measure", "arguments": {}, "command": "finish"}],
                    queries * 3,
                ):
                    reply, _ = broker.handle(
                        "robot", {"command": "batch", "payload": {"calls": invalid}}
                    )
                    self.assertFalse(reply["success"])
                    request.assert_not_called()
                request.side_effect = [
                    {"artifacts": {"rgb": relative}},
                    SessionError("TOOL_FAILED", "fixture private detail", "123"),
                    {"status": "PASS", "evidence_event": 32},
                ]
                reply, record = broker.handle(
                    "robot", {"command": "batch", "payload": {"calls": queries}}
                )
            self.assertTrue(reply["success"])
            items = json.loads(reply["contentItems"][0]["text"])["results"]
            self.assertEqual(items, record["results"])
            self.assertEqual([x["name"] for x in items], [x["name"] for x in queries])
            self.assertEqual([x["ok"] for x in items], [True, False, True])
            self.assertEqual(items[0]["inline_image_index"], 1)
            self.assertEqual(reply["contentItems"][1]["type"], "inputImage")
            self.assertEqual(record["inline_images"]["1"]["artifact"], relative)
            self.assertEqual(items[2]["result"]["evidence_event"], 32)
            self.assertNotIn("fixture private detail", json.dumps(record))
            self.assertEqual(
                [c.args[1] for c in request.call_args_list],
                [dict(call, command="tool") for call in queries],
            )
            self.assertFalse(broker.closed)
            self.assertEqual(r.actions, 0)

    def test_plan_replies_keep_full_host_record_and_send_endpoints_to_model(self):
        plan = {
            "status": "PASS",
            "plan_id": "plan-1",
            "reason": "planned",
            "waypoints": [[0.0], [0.1], [0.2]],
            "held_profile": {
                "source_capture": "capture-1",
                "points_gripper_m": [[0.01, 0.02, 0.03]],
                "convex_hull": {"vertices": [[0.01, 0.02, 0.03]]},
                "observed_sample_indices": [4],
                "lift_evidence": {"status": "PASS", "surface_gripper_m": [[0.01, 0.02, 0.03]]},
            },
        }
        compact = {
            "status": "PASS",
            "plan_id": "plan-1",
            "reason": "planned",
            "waypoint_count": 3,
            "start_joints": [0.0],
            "goal_joints": [0.2],
            "held_profile": {"source_capture": "capture-1", "lift_evidence": {"status": "PASS"}},
        }
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Runtime(Path(tmp) / "run", Tabletop(1, 30))
            broker = self.observed_session(runtime.records.root)
            for name in ("plan_motion", "plan_joint_path", "plan_candidates"):
                raw = (
                    {"candidate_id": "candidate-1", "plan": plan}
                    if name == "plan_candidates"
                    else plan
                )
                expected = {**raw, "plan": compact} if name == "plan_candidates" else compact
                with (
                    self.subTest(name=name),
                    patch("roz.benchmarks.libero.policy.command", return_value=raw),
                ):
                    reply, record = broker.handle(
                        "robot", {"command": "tool", "payload": {"name": name, "arguments": {}}}
                    )
                    self.assertEqual(json.loads(reply["contentItems"][0]["text"]), expected)
                    self.assertIs(record["result"], raw)

            calls = [{"name": "plan_motion", "arguments": {}}]
            with patch("roz.benchmarks.libero.policy.command", return_value=plan):
                reply, record = broker.handle(
                    "robot", {"command": "batch", "payload": {"calls": calls}}
                )
            self.assertEqual(
                json.loads(reply["contentItems"][0]["text"])["results"][0]["result"], compact
            )
            self.assertIs(record["results"][0]["result"], plan)
            self.assertEqual(plan["waypoints"], [[0.0], [0.1], [0.2]])
            self.assertIn("surface_gripper_m", plan["held_profile"]["lift_evidence"])

            detailed_call = {"name": "plan_motion", "arguments": {"include_waypoints": True}}
            with patch("roz.benchmarks.libero.policy.command", return_value=plan) as request:
                direct, _ = broker.handle("robot", {"command": "tool", "payload": detailed_call})
                batch, _ = broker.handle(
                    "robot", {"command": "batch", "payload": {"calls": [detailed_call]}}
                )
            detailed = {**compact, "waypoints": plan["waypoints"]}
            self.assertEqual(json.loads(direct["contentItems"][0]["text"]), detailed)
            self.assertEqual(
                json.loads(batch["contentItems"][0]["text"])["results"][0]["result"], detailed
            )
            self.assertEqual(detailed_call["arguments"], {"include_waypoints": True})
            for call in request.call_args_list:
                self.assertEqual(call.args[1]["arguments"], {"check_collisions": False})


if __name__ == "__main__":
    unittest.main()
