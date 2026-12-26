"""Unix 套接字的跨进程调用、权限、主机隔离与断线语义。"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from roz.envs.tabletop import Tabletop
from roz.runtime.client import Client, SessionError
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server, start_thread


class SessionProtocolTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def start(self, name):
        runtime = Runtime(self.root / name, Tabletop(1, 100))
        server = make_server(runtime)
        start_thread(server)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return runtime, Client(runtime.session_path)

    def test_isolation_and_call_linkage(self):
        a, left = self.start("left")
        b, right = self.start("right")
        self.assertNotEqual(left.path, right.path)
        self.assertEqual(Path(left.path).stat().st_mode & 0o777, 0o600)
        left.call("step", action=[0, 0, 0, -1], call_id="step-01")
        self.assertEqual(left.call("observe")["observation"]["steps"], 1)
        self.assertEqual(right.call("observe")["observation"]["steps"], 0)
        with self.assertRaises(SessionError) as raised:
            left.call("step", action=[0, 0, 0, -1], call_id="step-01")
        self.assertEqual(raised.exception.code, "DUPLICATE_CALL")
        self.assertEqual(a.actions, 1)
        self.assertEqual(b.actions, 0)
        events = [
            json.loads(line) for line in (a.records.root / "events.jsonl").read_text().splitlines()
        ]
        action = next(e for e in events if e["kind"] == "action")
        self.assertEqual((action["call_id"], action["env_step"]), ("step-01", 1))

    def test_step_budget_rejects_before_submission(self):
        runtime, client = self.start("budget")
        with self.assertRaises(SessionError) as caught:
            client.call("step", action=[0, 0, 0, -1], repeat=1000)
        self.assertEqual(caught.exception.code, "BUDGET_EXCEEDED")
        self.assertEqual(caught.exception.incident["code"], "REQUEST_TOO_LONG")
        self.assertEqual(caught.exception.incident["available_steps"], 950)
        self.assertEqual(runtime.actions, 0)
        runtime.usage.started -= 6000
        with self.assertRaises(SessionError) as expired:
            client.call("step", action=[0, 0, 0, -1])
        self.assertEqual(expired.exception.incident, {"code": "DEADLINE_REACHED"})
        self.assertEqual(runtime.actions, 0)

    def test_cli_and_python_share_session(self):
        session, client = self.start("cli")
        client.call("step", action=[0, 0, 0, -1])
        result = subprocess.check_output(
            [sys.executable, "-m", "roz", "observe"], env={**os.environ, "ROZ_SESSION": client.path}
        )
        self.assertEqual(json.loads(result)["observation"]["steps"], 1)

    def test_unavailable_invalid_and_expired_worker(self):
        with self.assertRaises(SessionError) as caught:
            Client(self.root / "missing").call("observe")
        self.assertEqual(caught.exception.code, "SESSION_UNAVAILABLE")
        session, client = self.start("test")
        for peer, arguments in [
            (client, {"action": [1, 2]}),
            (Client(client.path, segment_token="expired"), {"action": [0, 0, 0, -1]}),
        ]:
            with self.assertRaises(SessionError) as caught:
                peer.call("step", **arguments)
            self.assertEqual(caught.exception.code, "INVALID_ARGUMENT")
        self.assertEqual(session.actions, 0)

    def test_sent_disconnect_is_not_retried(self):
        path = str(self.root / "loss.sock")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
            server.bind(path)
            server.listen()
            seen = []

            def drop():
                conn, _ = server.accept()
                with conn, conn.makefile("rb") as stream:
                    seen.append(json.loads(stream.readline()))

            thread = threading.Thread(target=drop, daemon=True)
            thread.start()
            with self.assertRaises(SessionError) as caught:
                Client(path, timeout=1).call("step", call_id="lost", action=[0, 0, 0, -1])
            thread.join(2)
            self.assertEqual(caught.exception.code, "RESULT_UNKNOWN")
            self.assertEqual([row["call_id"] for row in seen], ["lost"])

    def test_manipulation_requires_an_admitted_program(self):
        session, client = self.start("manipulation")
        operations = (
            ("grasp_visible", {"target_id": 1, "candidate_id": "a"}),
            (
                "place_visible",
                {"target_id": 1, "held_candidate_id": "a", "destination_id": "b", "relation": "on"},
            ),
            (
                "transfer_visible",
                {"target_id": 1, "candidate_id": "a", "destination_id": "b", "relation": "on"},
            ),
            (
                "translate_visible",
                {"contact_measurement_event": 1, "displacement_world": [0.05, 0.0, 0.0]},
            ),
        )
        for name, args in operations:
            with self.subTest(name=name):
                with self.assertRaises(SessionError) as caught:
                    client.call(name, **args)
                self.assertEqual(caught.exception.code, "INVALID_ARGUMENT")
        client.call("plan", stages=[{"id": "grasp", "goal": "核对受限调用入口"}])
        result = client.call(
            "execute",
            segment={
                "id": "grasp",
                "code": 'result = transfer_visible(1, "a", "b", "on")',
                "estimated_actions": 0,
                "timeout_s": 5,
                "preconditions": [],
                "postconditions": [{"kind": "grasp_check"}],
            },
        )
        self.assertEqual(result["program"]["status"], "PASS")
        output = json.loads(result["program_output"]["stdout"])
        self.assertEqual(output["result"]["step"], "admission")
        self.assertEqual(output["result"]["status"], "UNKNOWN")
        self.assertEqual(session.actions, 0)
