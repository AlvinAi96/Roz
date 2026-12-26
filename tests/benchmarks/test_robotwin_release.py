"""无仿真依赖的 RoboTwin 封存和独立回放检查。"""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class EpisodeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.result = dict(
            status="completed",
            task="sample",
            native="FAIL",
            end_reason="model_finish",
            steps=1,
            seed=7,
        )
        self.events = [
            {"action": [0.0] * 14, "before": 0},
            {"tracking": {s: {"joints": [0.0] * 6} for s in ("left", "right")}},
        ]

    def write(self):
        raw = "\n".join(map(json.dumps, self.events)).encode()
        (self.root / "events.jsonl").write_bytes(raw)
        self.result["events_sha256"] = hashlib.sha256(raw).hexdigest()
        (self.root / "result.json").write_text(json.dumps(self.result))

    def test_reject_incomplete_or_changed_trace_before_simulation(self):
        from scripts.robotwin.replay import replay

        with patch("scripts.robotwin.replay.start") as start:
            self.write()
            (self.root / "events.jsonl").write_bytes(b"")
            self.assertRaises(ValueError, replay, self.root)
            self.result.update(status="failed", native="UNKNOWN")
            self.write()
            self.assertRaises(ValueError, replay, self.root)
            self.result.update(status="completed", native="FAIL")
            self.events[0]["before"] = 3
            self.write()
            self.assertRaises(ValueError, replay, self.root)
            self.events[0]["before"] = 0
            self.events.pop()
            self.write()
            self.assertRaises(ValueError, replay, self.root)
            start.assert_not_called()

    def test_port_replays_actual_seed_and_reads_verdict_after_motion(self):
        from scripts.robotwin.replay import replay

        self.write()
        with (
            patch("scripts.robotwin.replay.start") as start,
            patch("scripts.robotwin.replay.RobotPort") as factory,
            patch("scripts.robotwin.replay.score_final") as judge,
        ):
            env = start.return_value
            env.take_action_cnt = 1
            port = factory.return_value
            port.remaining_steps = 1
            for side in ("left", "right"):
                getattr(env.robot, f"get_{side}_arm_real_jointState").return_value = [0.0] * 7

            def check_after_submit(robot, reason):
                port.submit.assert_called_once()
                self.assertEqual(reason, "model_finish")
                return "FAIL"

            judge.side_effect = check_after_submit
            report = replay(self.root)
            self.assertEqual(report["max_joint_error"], 0.0)
            self.assertTrue(report["sealed_digest"])
            start.assert_called_once_with("sample", 7)
            env.take_action.assert_not_called()
            env.close_env.assert_called_once()

    def test_missing_digest_fails_before_opening_native_scene(self):
        from scripts.robotwin.replay import replay

        self.write()
        del self.result["events_sha256"]
        (self.root / "result.json").write_text(json.dumps(self.result))
        with patch("scripts.robotwin.replay.start") as start:
            with self.assertRaisesRegex(ValueError, "摘要"):
                replay(self.root)
            start.assert_not_called()
