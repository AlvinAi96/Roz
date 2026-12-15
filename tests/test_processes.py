import json
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from roz.runtime.processes import process_info, signal_owned, wait_owned


class SupervisorTests(unittest.TestCase):
    def test_dedicated_supervisor_adopts_immediately_orphaned_child(self):
        with tempfile.TemporaryDirectory() as tmp:
            pidfile = Path(tmp) / "pid"
            code = "import subprocess,sys,os; from roz.runtime.processes import adopt_descendants,wait_owned; adopt_descendants(); p=subprocess.Popen([sys.executable,'-c',sys.argv[2],sys.argv[1]],start_new_session=True); wait_owned(p,5,adopted_parent=os.getpid())"
            policy = "import subprocess,sys; from pathlib import Path; p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'],start_new_session=True); Path(sys.argv[1]).write_text(str(p.pid))"
            process = subprocess.Popen(
                [sys.executable, "-c", code, str(pidfile), policy], start_new_session=True
            )
            exitcode, timeout = wait_owned(process, 10)
            self.assertEqual(exitcode, 0)
            self.assertFalse(timeout)
            child = process_info(int(pidfile.read_text()))
            self.assertTrue(child is None or child["state"] == "Z")

    def test_timeout_kills_child_in_separate_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            pidfile = Path(tmp) / "pid"
            code = "import subprocess,sys,time; from pathlib import Path; p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'],start_new_session=True); Path(sys.argv[1]).write_text(str(p.pid)); time.sleep(60)"
            process = subprocess.Popen(
                [sys.executable, "-c", code, str(pidfile)], start_new_session=True
            )
            _, timeout = wait_owned(process, 0.7)
            self.assertTrue(timeout)
            self.assertIsNotNone(process.poll())
            child = process_info(int(pidfile.read_text()))
            self.assertTrue(child is None or child["state"] == "Z")

    def test_reused_pid_identity_is_never_signalled(self):
        process = subprocess.Popen([sys.executable, "-c", "import time;time.sleep(60)"])
        try:
            info = process_info(process.pid)
            signal_owned(process.pid, info["start"] + 1, signal.SIGKILL)
            self.assertIsNone(process.poll())
        finally:
            process.kill()
            process.wait()
