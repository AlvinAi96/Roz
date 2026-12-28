"""同一模型入口的四套真实注册和最小宿主，测试不需要安装仿真器。"""

import ast
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from roz import settings
from roz.benchmarks import interface_for
from roz.benchmarks.libero.policy import session_policy
from roz.runtime.policy import Interface, Operations, Policy, reply
from roz.tools.action.single.learned import binding
from scripts import benchmarks

SOURCE = Path(__file__).resolve().parents[2] / "src/roz"


def call(session, command, **payload):
    response, _ = session.handle("robot", {"command": command, "payload": payload})
    return response


class ArchitectureTests(unittest.TestCase):
    def test_every_registration_uses_operations(self):
        for name in settings.SUITES:
            with self.subTest(name=name):
                spec = interface_for(name)
                self.assertIs(type(spec), Interface)
                self.assertEqual(spec.profile.benchmark, name)
                self.assertIs(type(spec.control), Operations)
                self.assertGreater(spec.limit, 0)
                self.assertTrue(spec.batch <= spec.profile.operations)
                with self.assertRaises(ValueError):
                    replace(spec, batch=frozenset({"unregistered"}))
                with self.assertRaises(ValueError):
                    replace(spec, limit=None)
                with self.assertRaises(TypeError):
                    replace(spec, control=Mock())

    def test_all_modes_use_the_same_declaration_and_host_signature(self):
        for name in settings.SUITES:
            for mode in ("tool_only", "code_only", "hybrid"):
                with self.subTest(name=name, mode=mode), TemporaryDirectory() as folder:
                    spec = interface_for(name)
                    calls = []

                    def host(operation, arguments):
                        calls.append((operation, arguments))
                        return reply({"state": "ready"})

                    agent = Policy(spec, host, folder, mode, requires_image=False)
                    self.assertTrue(call(agent, "observe")["success"])
                    self.assertEqual(len(calls), 1)
                    self.assertEqual(agent.tool["name"], "robot")
                    self.assertEqual("tool" in agent.commands, mode != "code_only")
                    self.assertEqual("batch" in agent.commands, mode != "code_only")
                    self.assertEqual("execute" in agent.commands, mode != "tool_only")
                    expected = {"plan", "observe", "finish"}
                    if mode != "tool_only":
                        expected.add("execute")
                    if mode != "code_only":
                        expected.update({"tool", "batch"})
                    self.assertEqual(set(agent.commands), expected)

    def test_only_individual_operations_reach_the_controller(self):
        with TemporaryDirectory() as folder:
            host = Mock(return_value=reply({"ok": True}))
            agent = Policy(interface_for("libero"), host, folder, "hybrid")
            agent.observed = True
            segment = {"id": "a", "estimated_actions": 5, "code": "result = observe()"}
            self.assertFalse(call(agent, "execute", segment=segment)["success"])
            self.assertFalse(call(agent, "restore", checkpoint="guess")["success"])
            host.assert_not_called()
            code = "a=call({'op':'gripper','command':'open'})\nif a['ok']:\n    result=call({'op':'gripper','command':'close'})"
            response = call(agent, "execute", goal="check", code=code)
            self.assertTrue(response["success"], response)
            self.assertEqual(
                [c.args for c in host.call_args_list],
                [
                    ("gripper", {"arguments": {"command": command}, "program": True})
                    for command in ("open", "close")
                ],
            )
            self.assertEqual(agent.used, 2)
            self.assertTrue(call(agent, "finish")["success"])
            self.assertTrue(agent.closed)
            self.assertEqual(host.call_count, 2)

    def test_disabled_query_cannot_partially_execute_a_batch(self):
        with TemporaryDirectory() as folder, patch("roz.benchmarks.libero.policy.command") as host:
            Path(folder, "run.json").write_text(
                json.dumps({"information_access": {"sensors": "rgb"}})
            )
            session = session_policy(folder)
            session.observed = True
            calls = [
                {"op": "measure"},
                {"op": "propose_contact_alignment"},
            ]
            self.assertFalse(call(session, "batch", calls=calls)["success"])
            host.assert_not_called()
            narrowed = replace(session.spec, batch=frozenset())
            tool, notes = narrowed.describe("hybrid")
            commands = tool["inputSchema"]["properties"]["command"]["enum"]
            self.assertNotIn("batch", commands)
            self.assertNotIn("compare_candidates", commands)
            self.assertNotIn("batch", notes)

    def test_four_adapters_share_the_session_and_observation_gate(self):
        for name in settings.SUITES:
            with self.subTest(name=name), TemporaryDirectory() as folder:
                host = Mock(return_value=reply({"ready": True}))
                session = Policy(interface_for(name), host, folder, "hybrid")
                client = Mock()
                session.run(client, "任务原句", timeout=10)
                args, kwargs = client.run.call_args
                self.assertEqual(args[2], [session.tool])
                self.assertEqual(args[3], session.handle)
                self.assertTrue(kwargs["initial_observation"])
                self.assertEqual(kwargs.get("max_tools"), session.spec.limit)
                self.assertLessEqual(
                    {"observe", "tool", "execute", "finish"}, set(session.commands)
                )

                for op, payload in (
                    ("unknown", {}),
                    ("execute", {}),
                    ("tool", {}),
                    ("batch", {"calls": []}),
                    ("finish", {}),
                    ("observe", {"resend": 1}),
                ):
                    self.assertFalse(call(session, op, **payload)["success"])
                host.assert_not_called()
                self.assertFalse(call(session, "observe")["success"])
                self.assertFalse(session.observed)
                self.assertFalse(call(session, "execute")["success"])
                host.assert_called_once()

                frame = {"type": "inputImage", "imageUrl": "data:image/png;base64,YWJj"}
                host.return_value = reply({"ready": True}, [frame])
                self.assertEqual(call(session, "observe")["contentItems"][1:], [frame])
                self.assertTrue(session.observed)
                same = call(session, "observe")["contentItems"]
                self.assertEqual(len(same), 1)
                self.assertTrue(json.loads(same[0]["text"])["images_unchanged"])
                self.assertEqual(call(session, "observe", resend=True)["contentItems"][1:], [frame])
                host.return_value = reply({"closed": True})
                self.assertTrue(call(session, "finish")["success"])
                self.assertTrue(session.closed)
                host.reset_mock()
                self.assertFalse(call(session, "observe")["success"])
                host.assert_not_called()

    def test_state_only_observation_is_reserved_for_tabletop(self):
        with (
            TemporaryDirectory() as folder,
            patch("roz.benchmarks.libero.policy.command", return_value={"observation": {}}),
        ):
            for backend in ("libero-swap-can", "tabletop", "other"):
                with self.subTest(backend=backend):
                    Path(folder, "run.json").write_text(json.dumps({"backend": backend}))
                    session = session_policy(folder)
                    self.assertIs(type(session), Policy)
                    self.assertEqual(call(session, "observe")["success"], backend == "tabletop")

    def test_independent_catalogs(self):
        with patch.object(benchmarks, "read", wraps=benchmarks.read) as read:
            self.assertEqual(set(benchmarks.inventory(suite="robotwin")), {"robotwin"})
            self.assertEqual(
                [entry.args[0] for entry in read.call_args_list],
                ["configs/robotwin/tasks.json", "configs/robotwin/run.json"],
            )
        with self.assertRaises(ValueError):
            interface_for("../not_a_suite")

    def test_shared_modules_do_not_bind_a_specific_suite(self):
        # envs 负责组装本地仿真后端。各套适配器不得互相导入。
        for path in SOURCE.rglob("*.py"):
            parts = path.relative_to(SOURCE).parts
            if parts[0] == "envs":
                continue
            owner = parts[1] if parts[0] == "benchmarks" else None
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ImportFrom):
                    names = [(node.module or "") + "." + a.name for a in node.names]
                elif isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                else:
                    continue
                for name in names:
                    if name.startswith("roz.benchmarks."):
                        suite = name.split(".")[2]
                        if suite in settings.SUITES:
                            self.assertEqual(owner, suite, f"{path} imports {name}")

    def test_cartesian_weights_require_cartesian_control(self):
        self.assertEqual(binding(["libero-swap-can"])[1], "OSC_POSE")
        with self.assertRaises(ValueError):
            binding(["libero-swap-can-joint"])
