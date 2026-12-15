"""Real parent/child deadline tests; fixtures never claim robot performance."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from roz.records.accounting import load_run_report
from roz.runtime.client import command


class HostDeadlineTests(unittest.TestCase):
    def launch(self, root, seconds=2, code=None):
        if code is None:
            cmd = [
                sys.executable,
                "-m",
                "roz",
                "host",
                "--run",
                str(root),
                "--port",
                "0",
                "--seconds",
                str(seconds),
            ]
        else:
            cmd = [sys.executable, "-c", code, str(root), str(seconds)]
        return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    def ready(self, p, root):
        deadline = time.monotonic() + 5
        while not (root / "host.json").exists():
            if p.poll() is not None:
                self.fail(p.stderr.read().decode())
            if time.monotonic() > deadline:
                self.fail("host never became ready")
            time.sleep(0.01)

    def test_idle_host_is_killed_at_lifetime_deadline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "idle"
            p = self.launch(root, 1)
            self.ready(p, root)
            self.assertEqual(command(root, {"command": "observe"})["observation"]["action_dim"], 4)
            p.communicate(timeout=5)
            report = load_run_report(root)
            self.assertEqual(report["execution_status"], "timeout")
            self.assertTrue(report["terminal"])
            self.assertLess(report["wall_s"], 3)
            self.assertEqual(report["actions_exact"], 0)
            again = self.launch(root, 1)
            again.communicate(timeout=5)
            self.assertNotEqual(again.returncode, 0)

    def test_native_initialization_block_is_supervised(self):
        # Patch factory in the worker, preserving the actual supervisor launcher.
        code = """import sys
from roz.cli import parser
import roz.runtime.host as host
original=host.subprocess.Popen
def launch(*a,**k):
 return original([sys.executable,'-c','import time;time.sleep(60)'],**k)
host.subprocess.Popen=launch
sys.exit(host.supervise(parser().parse_args(['host','--run',sys.argv[1],'--seconds',sys.argv[2]])))
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "blocked"
            p = self.launch(root, 0.5, code)
            p.communicate(timeout=5)
            receipt = json.loads((root / "supervisor.json").read_text())
            self.assertEqual(receipt["status"], "timeout")
            self.assertTrue(receipt["termination_confirmed"])
            self.assertFalse((root / "run.json").exists())
            self.assertEqual(load_run_report(root)["execution_status"], "timeout")

    def test_interrupted_inflight_step_preserves_unknown_confirmation(self):
        code = """import sys
from roz.cli import parser
import roz.runtime.host as host
original=host.subprocess.Popen
worker='''import time
import roz.envs
from roz.envs.tabletop import Tabletop
class Blocked(Tabletop):
 def step(self,action): time.sleep(60)
roz.envs.create_backend=lambda name,seed,horizon:Blocked(seed,horizon)
import roz.runtime.factory
roz.runtime.factory.create_backend=roz.envs.create_backend
from roz.runtime.host import main
main()
'''
def launch(*a,**k): return original([sys.executable,'-c',worker],**k)
host.subprocess.Popen=launch
sys.exit(host.supervise(parser().parse_args(['host','--run',sys.argv[1],'--port','0','--seconds',sys.argv[2]])))
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "inflight"
            p = self.launch(root, 1.5, code)
            self.ready(p, root)
            command(
                root,
                {
                    "command": "plan",
                    "stages": [{"id": "blocked", "goal": "fixture native-call stall"}],
                },
            )
            try:
                command(
                    root,
                    {
                        "command": "execute",
                        "segment": {
                            "id": "blocked",
                            "code": "step([0,0,0,-1])",
                            "estimated_actions": 1,
                            "timeout_s": 30,
                            "preconditions": [],
                            "postconditions": [{"kind": "task_success"}],
                        },
                    },
                )
            except (RuntimeError, OSError):
                pass
            p.communicate(timeout=5)
            report = load_run_report(root)
            self.assertEqual(report["execution_status"], "timeout")
            self.assertEqual(report["actions_debited"], 1)
            self.assertEqual(report["actions_confirmed"], 0)
            self.assertIsNone(report["actions_exact"])

    def test_operator_interrupt_records_terminal_supervision(self):
        import signal

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "interrupted"
            p = self.launch(root, 30)
            self.ready(p, root)
            p.send_signal(signal.SIGTERM)
            p.communicate(timeout=5)
            report = load_run_report(root)
            self.assertEqual(report["execution_status"], "operator_stopped")
            self.assertTrue(report["terminal"])

    def test_operator_signals_do_not_unwind_a_worker_wait(self):
        # Inject each signal from inside the supervisor's Popen.wait. Raising
        # asynchronously here may strand a lock and hang cleanup indefinitely.
        code = """import os, signal, sys
from pathlib import Path
from roz.cli import parser
import roz.runtime.host as host
wait=host.subprocess.Popen.wait
marker=Path(sys.argv[1])/'wait-returned'
def inject(self,timeout=None):
    if timeout is not None and not marker.exists():
        os.kill(os.getpid(),signal.SIGTERM)
        os.kill(os.getpid(),signal.SIGINT)
        marker.touch()
    return wait(self,timeout=timeout)
host.subprocess.Popen.wait=inject
sys.exit(host.supervise(parser().parse_args(['host','--run',sys.argv[1],'--port','0','--seconds',sys.argv[2]])))
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "cancelled"
            p = self.launch(root, 30, code)
            try:
                _, err = p.communicate(timeout=5)
            finally:
                if p.poll() is None:
                    p.kill()
                    p.communicate()
            self.assertEqual(p.returncode, 0, err)
            self.assertTrue((root / "wait-returned").exists())
            receipt = json.loads((root / "supervisor.json").read_text())
            self.assertEqual(receipt["status"], "operator_stopped")
            self.assertTrue(receipt["termination_confirmed"])
            self.assertIsNotNone(receipt["worker_exit_code"])

    def test_cli_finish_closes_standalone_host_after_sealing(self):
        """封存后仍可记录模型用量，用户的 finish 命令才结束独立宿主。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "finished"
            p = self.launch(root, 30)
            try:
                self.ready(p, root)
                self.assertEqual(command(root, {"command": "finish"}), {"sealed": True})
                self.assertIsNone(p.poll())
                result = subprocess.run(
                    [sys.executable, "-m", "roz", "finish", "--run", str(root)],
                    capture_output=True,
                    timeout=5,
                    check=True,
                )
                self.assertEqual(json.loads(result.stdout), {"sealed": True})
                _, err = p.communicate(timeout=5)
                self.assertEqual(p.returncode, 0, err)
                self.assertEqual(load_run_report(root)["execution_status"], "completed")
            finally:
                if p.poll() is None:
                    p.terminate()
                    p.communicate(timeout=5)
