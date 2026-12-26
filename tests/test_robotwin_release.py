"""无仿真依赖的 RoboTwin 发布包一致性检查。"""

import hashlib
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "artifacts/acceptance/robotwin-clean-50"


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
        from scripts.replay_robotwin import replay

        with patch("scripts.replay_robotwin.start") as start:
            self.write()
            (self.root / "events.jsonl").write_bytes(b"")
            self.assertRaises(ValueError, replay, None, None, run=self.root)
            self.result.update(status="failed", native="UNKNOWN")
            self.write()
            self.assertRaises(ValueError, replay, None, None, run=self.root)
            self.result.update(status="completed", native="FAIL")
            self.events[0]["before"] = 3
            self.write()
            self.assertRaises(ValueError, replay, None, None, run=self.root)
            self.events[0]["before"] = 0
            self.events.pop()
            self.write()
            self.assertRaises(ValueError, replay, None, None, run=self.root)
            start.assert_not_called()

    def test_port_replays_actual_seed_and_reads_verdict_after_motion(self):
        from scripts.replay_robotwin import replay

        self.write()
        with (
            patch("scripts.replay_robotwin.start") as start,
            patch("scripts.replay_robotwin.RobotPort") as factory,
            patch("scripts.replay_robotwin.score_final") as judge,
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
            report = replay(None, None, run=self.root)
            self.assertEqual(report["max_joint_error"], 0.0)
            self.assertTrue(report["sealed_digest"])
            start.assert_called_once_with("sample", 7)
            env.take_action.assert_not_called()
            env.close_env.assert_called_once()


class ReleaseTests(unittest.TestCase):
    def test_programs_and_usage(self):
        rows = json.loads((ROOT / "results.json").read_text())
        self.assertEqual([r["number"] for r in rows], list(range(1, 51)))
        self.assertEqual(len({r["task"] for r in rows}), 50)
        self.assertEqual(
            {ROOT / r["program"] for r in rows}, set((ROOT / "programs").glob("*.json"))
        )
        self.assertEqual(sum(r["native"] == "PASS" for r in rows), 40)
        self.assertEqual(sum(r["steps"] for r in rows), 2551)
        self.assertEqual(sum(r["usage"]["totalTokens"] for r in rows), 27628917)
        for row in rows:
            with self.subTest(task=row["task"]):
                raw = (ROOT / row["program"]).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), row["program_sha256"])
                plan = json.loads(raw)
                for key in ("task", "number", "instruction", "seed", "native"):
                    self.assertEqual(row[key], plan[key])
                self.assertIn(row["native"], ("PASS", "FAIL"))
                self.assertEqual(row["video"], Path(row["program"]).stem + ".mp4")
                self.assertEqual(
                    [s["seed"] for s in row["skipped_seeds"]], list(range(2, row["seed"]))
                )
                self.assertEqual(len(plan["steps"]), row["steps"])
                self.assertGreater(row["steps"], 0)
                for step in plan["steps"]:
                    for field, size in (("qpos", 14), ("feedback", 12)):
                        self.assertEqual(len(step[field]), size)
                        self.assertTrue(all(map(math.isfinite, step[field])))
                usage = row["usage"]
                self.assertEqual(usage["totalTokens"], usage["inputTokens"] + usage["outputTokens"])
                self.assertLessEqual(usage["cachedInputTokens"], usage["inputTokens"])
