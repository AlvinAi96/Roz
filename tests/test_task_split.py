import unittest

from roz.eval.plan import scene_key, split_check


class TaskSplitTests(unittest.TestCase):
    def test_different_seed_does_not_satisfy_task_holdout(self):
        case = {"backend": "libero-butter", "seed": 11, "source_group": "eval"}
        source = {
            "scene_key": scene_key({"backend": "libero-butter", "seed": 7}),
            "source_group": "development",
        }
        self.assertFalse(split_check([case], [source], [])["task_family_disjoint"])
        with self.assertRaisesRegex(ValueError, "task-family leakage"):
            split_check([case], [source], [], True)
        case["backend"] = "libero-stove"
        self.assertTrue(split_check([case], [source], [], True)["task_family_disjoint"])

    def test_missing_development_seed_is_retained_and_excludes_all_task_states(self):
        import json
        import tempfile
        from pathlib import Path

        from roz.eval.plan import development_ledger

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "old"
            root.mkdir()
            (root / "run.json").write_text(
                json.dumps({"phase": "development", "backend": "libero-butter"})
            )
            ledger = development_ledger([tmp])
            self.assertEqual(len(ledger), 1)
            self.assertTrue(ledger[0]["scene_key"].endswith(":seed=*"))
            self.assertIsNone(ledger[0]["metadata"].get("seed"))
            with self.assertRaisesRegex(ValueError, "unknown development layout"):
                split_check(
                    [{"backend": "libero-butter", "seed": 41, "source_group": "new"}], ledger, []
                )
            self.assertTrue(
                split_check(
                    [{"backend": "libero-stove", "seed": 41, "source_group": "new"}],
                    ledger,
                    [],
                    True,
                )["task_family_disjoint"]
            )
            (root / "run.json").write_text(
                json.dumps({"phase": "development", "backend": "unsupported"})
            )
            with self.assertRaises(ValueError):
                development_ledger([tmp])
