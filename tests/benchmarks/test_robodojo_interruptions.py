"""只用模拟超时与临时日志，不启动模型或仿真。"""

import importlib.util
import os
import sys
import json
from pathlib import Path
import queue
import tempfile
import unittest
from unittest.mock import Mock, patch

from scripts.robodojo.incident import diagnose
from roz.benchmarks.robodojo.joint.planner import Planner, MeteredClient


class Interruptions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d = Path(temp.name)

    def test_terminal_event_wins_over_retry(self):
        (self.d / "policy.log").write_text("responseStreamDisconnected retry True")
        self.assertEqual(diagnose(self.d)["kind"], "unclassified")
        (self.d / "receipt.json").write_text(
            json.dumps({"error": "TimeoutError: model-policy deadline"})
        )
        self.assertEqual(diagnose(self.d)["kind"], "model_timeout")
        (self.d / "host.json").write_text('{"rc": -11}')
        self.assertEqual(diagnose(self.d)["kind"], "host_segfault")
        self.assertEqual(diagnose(self.d)["disconnects"], 1)

    def test_timeout_cancels_wait_and_blocks_late_action(self):
        p = Planner("", self.d)
        p.actions.get = Mock(side_effect=queue.Empty)
        with self.assertRaises(TimeoutError):
            p.get_action()
        self.assertEqual(diagnose(self.d)["kind"], "action_timeout")
        client = MeteredClient()
        client.cancel_event = p.cancel
        with self.assertRaises(InterruptedError):
            client.read(0)
        self.assertEqual(
            p._handle("robot", {"goal": "等待", "program": '{"hold":1}'})[1], {"closed": True}
        )
        self.assertFalse((self.d / "segments.jsonl").exists())

    def test_abort_during_request_never_dispatches(self):
        p = Planner("", self.d)
        p.index, p.remaining = 1, 8

        def cancel_after_parse(cmd):
            p.abort()
            return cmd

        with patch("roz.benchmarks.robodojo.joint.planner.flange", side_effect=cancel_after_parse):
            _, result = p._handle("robot", {"goal": "等待", "program": '{"hold":1}'})
        self.assertEqual(result, {"closed": True})
        self.assertFalse((self.d / "segments.jsonl").exists())
        with self.assertRaises(RuntimeError):
            p.get_action()

    def test_structured_incident_survives_cancellation(self):
        for code, kind in [("DEADLINE_REACHED", "model_timeout"), ("STREAM_LOST", "stream_lost")]:
            (self.d / "receipt.json").write_text(
                json.dumps({"status": "failed", "incident": {"code": code}})
            )
            self.assertEqual(diagnose(self.d)["kind"], kind)

    def test_shutdown_wakes_waiter(self):
        p = Planner("", self.d)
        p.abort()
        self.assertIsNone(p.frames.get_nowait())
        self.assertTrue(p.cancel.is_set())

    def test_inline_cameras_match_archive_without_readback(self):
        import base64
        import io
        import numpy as np
        from PIL import Image
        from roz.benchmarks.robodojo.joint.base import CAMERAS

        p = Planner("", self.d)
        observe = {"goal": "观察", "program": "[]"}
        for index in (1, 2):
            vision = {
                cam: {"color": np.full((4, 5, 3), index * 10 + channel, dtype=np.uint8)}
                for channel, cam in enumerate(CAMERAS)
            }
            p.frames.put(
                dict(vision=vision, state={}, cal={}, fingers={}, feedback={}, remaining=10)
            )
            args = observe if index == 1 else {"goal": "等待", "program": '{"hold":1}'}
            with patch.object(Path, "read_bytes", side_effect=AssertionError("不能回读存档")):
                outer, record = p._handle("robot", args)
                again, _ = p._handle("robot", observe)
            self.assertEqual(record["frame"], index)
            self.assertEqual(outer, again)
            self.assertEqual(len(outer["contentItems"]), 4)
            for cam, item in zip(CAMERAS, outer["contentItems"][1:]):
                raw = base64.b64decode(item["imageUrl"].split(",")[1], validate=True)
                self.assertEqual(raw, (self.d / f"{index}-{cam}.png").read_bytes())
                np.testing.assert_array_equal(
                    np.asarray(Image.open(io.BytesIO(raw))), vision[cam]["color"]
                )

    def test_frame_timeout(self):
        p = Planner("", self.d)
        p.frames.get = Mock(side_effect=queue.Empty)
        with self.assertRaises(TimeoutError):
            p._handle("robot", {"goal": "观察", "program": "[]"})
        self.assertEqual(diagnose(self.d)["kind"], "frame_timeout")

    def test_single_task_starts_without_model_probe(self):
        code = Path(__file__).resolve().parents[2] / "scripts" / "robodojo"
        spec = importlib.util.spec_from_file_location("dojo_run", code / "run.py")
        runner = importlib.util.module_from_spec(spec)
        with patch.object(sys, "path", [str(code), *sys.path]):
            spec.loader.exec_module(runner)
        (self.d / "runs").mkdir()
        runner.check_settings(self.d, prepare=True)
        runner.check_settings(self.d, prepare=False)
        with patch.object(runner, "LIMITS", {**runner.LIMITS, "calls": 1}):
            with self.assertRaisesRegex(ValueError, "配置"):
                runner.check_settings(self.d, prepare=False)
        env = dict.fromkeys(("WORK", "DOJO", "ASSETS", "SIM_PY"), str(self.d))
        env["OMNI_KIT_ACCEPT_EULA"] = "YES"
        with (
            patch.dict(os.environ, env),
            patch.object(sys, "argv", ["run.py", "run", "--task", "7"]),
            patch.object(runner, "check"),
            patch.object(runner, "setup"),
            patch.object(runner, "run") as run,
            patch.object(runner.subprocess, "run", side_effect=AssertionError),
            patch.object(runner.time, "sleep", side_effect=AssertionError),
        ):
            runner.main()
        run.assert_called_once_with(7, "push_T", self.d / "runs" / "push_T")
        self.assertFalse((self.d / "waiting.txt").exists())
