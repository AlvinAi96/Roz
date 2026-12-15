import json
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from roz.contracts import Limits
from roz.envs.tabletop import Tabletop
from roz.runtime.access import AccessPolicy
from roz.runtime.budget import BudgetExceeded
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server, start_thread


class AccessTests(unittest.TestCase):
    def test_all_four_conditions_keep_switches_independent(self):
        for privileged in (False, True):
            for task_prior in (False, True):
                with (
                    self.subTest(privileged=privileged, task_prior=task_prior),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    r = Runtime(
                        Path(tmp) / "run",
                        Tabletop(1, 30),
                        Limits(30, 2, 30, 2),
                        access=AccessPolicy(privileged, task_prior),
                    )
                    observation = r.observe()["observation"]
                    self.assertEqual("cube" in observation, privileged)
                    self.assertEqual(r.meta["experience"]["mode"] == "disabled", not task_prior)

    def test_step_context_and_native_checks_do_not_leak_canary(self):
        with tempfile.TemporaryDirectory() as tmp:
            backend = Tabletop(1, 30)
            original = backend.observe
            backend.observe = lambda: {
                **original(),
                "objects": {"hidden": "SECRET_CANARY"},
                "reward": "SECRET_CANARY",
                "regions": {"target": "SECRET_CANARY"},
                "attached": "SECRET_CANARY",
                "camera_calibration": {"width": 32, "hidden_objects": "SECRET_CANARY"},
            }
            r = Runtime(Path(tmp) / "run", backend, Limits(30, 2, 30, 2))
            values = [
                r.observe(),
                r.step([0, 0, 0, -1]),
                r.context(),
                r.check({"kind": "grasped"}),
                r.check({"kind": "task_success"}, "task"),
            ]
            self.assertNotIn("SECRET_CANARY", json.dumps(values))
            self.assertEqual(values[-1]["status"], "UNKNOWN")
            self.assertEqual(r.check({"kind": "eef_at", "position": [0, 0, 0.3]})["status"], "PASS")

    def test_cross_task_store_is_never_opened_in_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            forbidden = Path(tmp) / "forbidden"
            forbidden.mkdir()
            r = Runtime(Path(tmp) / "run", Tabletop(1, 30), experience_path=forbidden)
            self.assertEqual(r.tool("search_experience", {"query": "SECRET"})["matches"], [])
            self.assertEqual(list(forbidden.iterdir()), [])

    def test_agent_context_hides_benchmark_identifier_but_report_retains_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            backend = Tabletop(1, 30)
            backend.name = "libero-task:libero_10:0:joint"
            r = Runtime(Path(tmp) / "run", backend, Limits(30, 2, 30, 2))
            self.assertEqual(r.context()["backend"], "libero")
            self.assertNotIn("libero_10", json.dumps(r.tool("task_context", {})))
            self.assertEqual(r.meta["backend"], backend.name)

    def test_restricted_policy_cannot_spoof_model_accounting(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Runtime(Path(tmp) / "run", Tabletop(1, 30))
            with self.assertRaises(RuntimeError):
                r.tool(
                    "record_model_call",
                    {
                        "call_id": "forged",
                        "provider": "codex-cli",
                        "model": "fake",
                        "request": {},
                        "response": "fake",
                        "usage": {"input_tokens": 0},
                    },
                )
            self.assertEqual(r.accounting.summary()["reported_calls"], 0)

    def test_grade_is_hidden_and_irreversibly_seals_episode(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Runtime(Path(tmp) / "run", Tabletop(1, 30))
            checkpoint = r.checkpoint()["checkpoint"]
            self.assertEqual(r.seal_grade(), {"sealed": True})
            self.assertEqual(r.task.status, "NOT_CHECKED")
            self.assertTrue((r.records.root / "private/terminal-grade.json").is_file())
            with self.assertRaises(BudgetExceeded):
                r.step([0, 0, 0, -1])
            with self.assertRaises(BudgetExceeded):
                r.restore(checkpoint, "try again")
            self.assertNotIn("native terminal", (r.records.root / "events.jsonl").read_text())

    def test_http_denies_checkpoint_private_and_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Runtime(Path(tmp) / "run", Tabletop(1, 30))
            checkpoint = r.checkpoint()["checkpoint"]
            r.seal_grade()
            (r.records.root / "artifacts/frames/private-symlink.json").symlink_to(
                r.records.root / "private/terminal-grade.json"
            )
            server = make_server(r)
            start_thread(server)
            try:
                for path in [
                    f"/artifacts/checkpoints/{checkpoint}.json",
                    "/artifacts/private/terminal-grade.json",
                    "/artifacts/artifacts/frames/../private/terminal-grade.json",
                    "/artifacts/host.json",
                    "/artifacts/artifacts/frames/private-symlink.json",
                    "/artifacts/artifacts/frames/%2e%2e/checkpoints/" + checkpoint + ".json",
                ]:
                    with self.subTest(path=path), self.assertRaises(HTTPError):
                        urlopen(server.base_url + path)
            finally:
                server.shutdown()
                server.server_close()

    def test_native_exception_text_is_not_public(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Runtime(Path(tmp) / "run", Tabletop(1, 30))
            r.backend.step = lambda action: (_ for _ in ()).throw(
                ValueError("SECRET_LAYOUT_CANARY")
            )
            with self.assertRaises(RuntimeError) as failure:
                r.tool("step", {"action": [0, 0, 0, -1]})
            self.assertNotIn("SECRET_LAYOUT_CANARY", str(failure.exception))
            self.assertNotIn("SECRET_LAYOUT_CANARY", (r.records.root / "events.jsonl").read_text())

    def test_invalid_policy_rejected(self):
        for kwargs in [
            {"privileged": "false"},
            {"task_prior": 1},
            {"sensors": "native"},
            {"privileged": True, "trusted_code": True},
            {"task_prior": True, "trusted_code": True},
        ]:
            with self.assertRaises(ValueError):
                AccessPolicy(**kwargs)

    def test_privileged_switch_alone_does_not_enable_filesystem_python(self):
        import os
        from unittest.mock import patch

        from roz.runtime.client import command

        for privileged in (False, True):
            with self.subTest(privileged=privileged), tempfile.TemporaryDirectory() as tmp:
                r = Runtime(
                    Path(tmp) / "run", Tabletop(1, 30), access=AccessPolicy(privileged=privileged)
                )
                r.set_plan(
                    [{"id": "boundary", "goal": "file import must fail in both observation modes"}]
                )
                server = make_server(r)
                start_thread(server)
                try:
                    result = command(
                        r.records.root,
                        {
                            "command": "execute",
                            "segment": {
                                "id": "boundary",
                                "code": 'import os\nresult=os.listdir("/")',
                                "estimated_actions": 0,
                                "timeout_s": 3,
                                "preconditions": [],
                                "postconditions": [{"kind": "eef_at", "position": [0, 0, 0.3]}],
                            },
                        },
                    )
                    self.assertEqual(result["program"]["status"], "FAIL")
                    self.assertIn("unsupported syntax: Import", result["program_output"]["stderr"])
                finally:
                    server.shutdown()
                    server.server_close()


if __name__ == "__main__":
    unittest.main()
