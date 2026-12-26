import json
import tempfile
import unittest
from pathlib import Path
from urllib.request import urlopen

from roz.envs.tabletop import Tabletop
from roz.benchmarks.libero.adapter import INTERFACE
from roz.runtime.segments.catalog import tool_catalog
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server, start_thread


class TerminalUITests(unittest.TestCase):
    def test_terminal_card_cannot_leak_during_active_or_merely_sealed_episode(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Runtime(Path(tmp) / "run", Tabletop(1, 100))
            server = make_server(r)
            start_thread(server)

            def get(path):
                with urlopen(server.base_url + path) as response:
                    return json.load(response)

            try:
                self.assertFalse(get("/api/terminal")["available"])
                r.seal_grade()
                self.assertFalse(get("/api/terminal")["available"])
                # Raw grading detail remains private even when the human card is available.
                grade = r.records.root / "private/terminal-grade.json"
                value = json.loads(grade.read_text())
                value["check"]["evidence"] = {"hidden": "SCENE_CANARY"}
                grade.write_text(json.dumps(value))
                r.finish()
                summary = get("/api/terminal")
                self.assertTrue(summary["available"])
                self.assertEqual(summary["status"], "FAIL")
                self.assertNotIn("SCENE_CANARY", json.dumps(summary))
                self.assertEqual(get("/api/state")["task"]["status"], "NOT_CHECKED")
            finally:
                server.shutdown()
                server.server_close()

    def test_uncertain_backend_cannot_produce_terminal_pass(self):
        from roz.contracts import Check, Verdict

        with tempfile.TemporaryDirectory() as tmp:
            r = Runtime(Path(tmp) / "run", Tabletop(1, 100))
            r.healthy = False
            r.backend.check = lambda predicate: Check(Verdict.PASS, "would be misleading")
            r.seal_grade()
            grade = json.loads((r.records.root / "private/terminal-grade.json").read_text())
            self.assertEqual(grade["check"]["status"], "UNKNOWN")

    def test_catalog_describes_condition_and_excludes_disabled_memory(self):
        tools = tool_catalog({"privileged": False, "task_prior": False}, INTERFACE)
        names = {t["name"]: t for t in tools}
        self.assertIn("observed occupied cells", names["check_collision"]["description"])
        self.assertIn("triangulate", names)
        self.assertNotIn("search_experience", names)
        self.assertNotIn("record_model_call", names)
        self.assertIn(
            "search_experience", {t["name"] for t in tool_catalog({"task_prior": True}, INTERFACE)}
        )

    def test_offline_card_accepts_confirmed_supervisor_termination_without_finish_event(self):
        import subprocess
        import sys

        from roz.records.store import atomic_json

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "run"
            r = Runtime(root, Tabletop(1, 100))
            r.seal_grade()
            atomic_json(
                root / "supervisor.json",
                {"status": "operator_stopped", "termination_confirmed": False},
            )
            p = subprocess.Popen(
                [sys.executable, "-m", "roz", "view", "--run", str(root), "--port", "0"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                url = json.loads(p.stdout.readline())["viewer"]

                def get():
                    with urlopen(url + "/api/terminal") as response:
                        return json.load(response)

                self.assertFalse(get()["available"])
                atomic_json(
                    root / "supervisor.json",
                    {"status": "operator_stopped", "termination_confirmed": True},
                )
                self.assertTrue(get()["available"])
                self.assertEqual(get()["status"], "FAIL")
                atomic_json(
                    root / "supervisor.json", {"status": "running", "termination_confirmed": True}
                )
                self.assertFalse(get()["available"])
            finally:
                p.terminate()
                p.communicate(timeout=5)
