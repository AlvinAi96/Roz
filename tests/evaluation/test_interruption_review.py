"""Recovery preserves the started attempt and never promotes a raw native PASS."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class InterruptionReviewTests(unittest.TestCase):
    def module(self):
        p = Path(__file__).resolve().parents[2] / "scripts/review/review_interrupted_case.py"
        spec = importlib.util.spec_from_file_location("interruption_review", p)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_deadline_and_conservative_failure_are_preserved_without_replay(self):
        m = self.module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan_path = root / "plan.json"
            directory = root / "cases/case-02"
            directory.mkdir(parents=True)
            case = {"id": "case-02", "backend": "tabletop", "seed": 4, "source_group": "fixture"}
            plan = {"plan_id": "original", "cases": [case], "limits": {"seconds": 30}}
            actual_read = Path.read_bytes

            def read(path):
                if str(path) == "/proc/123/cmdline":
                    return (
                        b"python\0-m\0roz.eval.trial_worker\0--plan\0"
                        + str(plan_path).encode()
                        + b"\0--case\0case-02\0"
                    )
                return actual_read(path)

            with (
                patch.object(m, "verify_plan", return_value=plan),
                patch.object(
                    m, "process_info", return_value={"parent": 1, "start": 9, "state": "S"}
                ),
                patch.object(m, "observe_owned", return_value={123: 9}),
                patch.object(m, "terminate_tree") as stop,
                patch.object(m, "load_run_report", return_value={"task": {"status": "PASS"}}),
                patch.object(m.time, "time", return_value=200),
                patch.object(Path, "read_bytes", read),
            ):
                result = m.review(plan_path, "case-02", 123, 100, 143)
            self.assertEqual(result["task_status"], "PASS")
            self.assertFalse(result["eligible"])
            self.assertEqual(result["execution_status"], "interrupted")
            audit = json.loads((directory / "interruption-review.json").read_text())
            self.assertEqual(audit["original_deadline"], 130)
            self.assertTrue(audit["deadline_expired"])
            self.assertTrue((directory / "seal.json").is_file())
            self.assertTrue(stop.called)

    def test_a_sealed_attempt_cannot_be_reviewed_or_replayed(self):
        m = self.module()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            d = p / "cases/case-02"
            d.mkdir(parents=True)
            (d / "seal.json").write_text("{}")
            with (
                patch.object(m, "verify_plan", return_value={"cases": [{"id": "case-02"}]}),
                patch.object(m, "process_info") as info,
                patch.object(m, "terminate_tree") as stop,
            ):
                with self.assertRaisesRegex(ValueError, "unsealed"):
                    m.review(p / "plan.json", "case-02", 123, 100, 143)
            info.assert_not_called()
            stop.assert_not_called()
