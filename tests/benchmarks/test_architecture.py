"""同一模型入口的四套真实注册和最小宿主，测试不需要安装仿真器。"""

import ast
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from roz import settings
from roz.benchmarks import interface_for
from roz.benchmarks.libero.policy import session_policy
from roz.runtime.policy import Policy, reply
from roz.tools.action.single.learned import binding
from scripts import benchmarks

SOURCE = Path(__file__).resolve().parents[2] / "src/roz"


def call(session, command, **payload):
    response, _ = session.handle("robot", {"command": command, "payload": payload})
    return response


class ArchitectureTests(unittest.TestCase):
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
