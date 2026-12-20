"""无仿真依赖的 RoboTwin 发布包一致性检查。"""

import hashlib
import json
import math
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "artifacts/acceptance/robotwin-clean-50"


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
