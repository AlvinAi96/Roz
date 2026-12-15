# Explicit legacy oracle regression; default boundary tests are in test_access.py.
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.envs.tabletop import Tabletop
from roz.memory.library import EvidenceError, collect_case
from roz.records.accounting import load_run_report, model_summary
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime


class AccountingTests(unittest.TestCase):
    def test_hard_killed_blocked_backend_preserves_unknown_action(self):
        from roz.runtime.processes import wait_owned

        root = Path(self.temp.name) / "blocked"
        code = "import sys,time;from roz.runtime.session import Runtime;from roz.envs.tabletop import Tabletop;r=Runtime(sys.argv[1],Tabletop(1,100));r.backend.step=lambda action:time.sleep(60);r.step([0,0,0,-1])"
        process = subprocess.Popen([sys.executable, "-c", code, str(root)], start_new_session=True)
        try:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                progress = root / "progress.json"
                if (
                    progress.exists()
                    and json.loads(progress.read_text())["budget"]["actions_used"] == 1
                ):
                    break
                time.sleep(0.01)
            else:
                self.fail("child never dispatched the blocked backend call")
            _, timeout = wait_owned(process, 0.1)
            self.assertTrue(timeout)
            report = load_run_report(root)
            self.assertEqual((report["actions_debited"], report["actions_confirmed"]), (1, 0))
            self.assertIsNone(report["actions_exact"])
            self.assertFalse(report["terminal"])
            self.assertIsNone(report["model"]["total_model_cost_usd"])
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "run"
        self.r = Runtime(
            self.root,
            Tabletop(1, 100),
            Limits(100, 3, 30, 10),
            access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_failed_call_retry_unknown_cost_and_idempotence(self):
        call = {
            "call_id": "request-1",
            "provider": "fixture",
            "model": "v1",
            "request": {"api_key": "PRIVATE", "prompt": "hello"},
            "error": "rate limit",
            "usage": {"input_tokens": 4},
            "cost_usd": None,
        }
        first = self.r.tool("record_model_call", call)
        self.assertEqual(first, self.r.tool("record_model_call", call))
        with self.assertRaises(ValueError):
            self.r.tool("record_model_call", {**call, "error": "different"})
        self.r.accounting.record(
            "request-2",
            "fixture",
            "v1",
            {"prompt": "retry"},
            response={"password": "PRIVATE", "text": "ok"},
            cost_usd=0.01,
            usage={"input_tokens": 5, "output_tokens": 2},
        )
        self.r.finish()
        report = load_run_report(self.root)
        self.assertEqual(report["model"]["reported_calls"], 2)
        self.assertEqual(report["model"]["reported_failures"], 1)
        self.assertEqual(report["model"]["known_cost_usd_sum"], 0.01)
        self.assertIsNone(report["model"]["reported_cost_usd"])
        self.assertIsNone(report["model"]["output_tokens"])
        self.assertNotIn("PRIVATE", (self.root / "events.jsonl").read_text())
        self.assertNotIn("PRIVATE", (self.root / first["artifact"]).read_text())

    def test_no_reporting_is_unknown_and_explicit_unused_is_zero(self):
        self.assertIsNone(model_summary([])["reported_cost_usd"])
        self.assertEqual(model_summary([], "not_used")["total_model_cost_usd"], 0)
        self.assertIsNone(model_summary([], "reported")["reported_cost_usd"])
        for kwargs in (
            {"usage": {"input_tokens": True}},
            {"cost_usd": float("nan")},
            {"usage": {"input_tokens": 1, "cached_input_tokens": 2}},
        ):
            with self.assertRaises(ValueError):
                self.r.accounting.record("a", "p", "m", {}, response="ok", **kwargs)

    def test_model_evidence_modified_before_promotion_is_rejected(self):
        receipt = self.r.accounting.record("a", "p", "m", {}, response="ok")
        draft = {
            "summary": "reported call",
            "conditions": {},
            "evidence_events": [receipt["evidence_event"]],
        }
        doc = collect_case(self.root, draft)
        self.assertEqual(doc["outcomes"][0]["scope"], "model_call")
        (self.root / receipt["artifact"]).write_text("{}")
        with self.assertRaises(EvidenceError):
            collect_case(self.root, draft)

    def test_failed_native_dispatch_is_debited_but_unconfirmed(self):
        self.r.check({"kind": "task_success"}, "task")
        with self.assertRaises(ValueError):
            self.r.step([0.5, 0, 0, -1])
        report = load_run_report(self.root)
        self.assertEqual((report["actions_debited"], report["actions_confirmed"]), (1, 0))
        self.assertIsNone(report["actions_exact"])
        self.assertEqual(
            json.loads((self.root / "progress.json").read_text())["task"]["status"], "NOT_CHECKED"
        )
        self.assertFalse(report["terminal"])

    def test_restore_and_stop_preserve_both_counters(self):
        checkpoint = self.r.checkpoint()["checkpoint"]
        self.r.step([0, 0, 0, -1], repeat=3)
        self.r.restore(checkpoint, "test branch")
        self.assertEqual((self.r.actions, self.r.actions_confirmed), (3, 3))
        self.r.request_stop()
        with self.assertRaises(RuntimeError):
            self.r.step([0, 0, 0, -1])
        self.r.finish("operator_stopped")
        self.r.finish()
        report = load_run_report(self.root)
        self.assertEqual(report["actions_exact"], 3)
        self.assertEqual(report["execution_status"], "operator_stopped")

    def test_torn_final_event_is_reported_without_repairing_original(self):
        path = self.root / "events.jsonl"
        with path.open("ab") as stream:
            stream.write(b'{"kind":"incomplete')
        before = path.read_bytes()
        self.assertTrue(load_run_report(self.root)["incomplete_event_tail"])
        self.assertEqual(path.read_bytes(), before)
        with path.open("ab") as stream:
            stream.write(b"\n")
        with self.assertRaises(ValueError):
            load_run_report(self.root)
