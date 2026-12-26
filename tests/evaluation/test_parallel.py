"""用真实子进程和受限脚本检查批次隔离、续跑与配置漂移。"""

import json
import tempfile
import unittest
from pathlib import Path

import yaml

from roz.eval.batch import from_config
from roz.eval.evidence import verify_results
from roz.eval.schedule import deployment


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "dev").mkdir()
        self.config = self.root / "cases.yaml"
        self.out = self.root / "batch"
        self.program = self.root / "inspect.py"
        self.program.write_text('result = observe()["observation"]["eef"]\n')
        self.spec = dict(
            cases=[dict(id=f"c{i}", backend="tabletop", seed=i) for i in range(3)],
            policy=dict(kind="restricted_program", file="inspect.py", model_usage="not_used"),
            devices=[dict(concurrency=2)],
            development_roots=["dev"],
        )
        self.config.write_text(yaml.safe_dump(self.spec))

    def test_isolated_programs_and_resume(self):
        summary = from_config(self.config, self.out, max_cases=2)
        self.assertEqual(summary["executed_cases"], 2)
        self.assertIsNone(summary["success_rate"])
        plan, rows = verify_results(summary["plan"])
        self.assertEqual([x.get("slot") for x in rows], [0, 1, None])
        self.assertEqual(
            [x["execution_status"] for x in rows], ["completed", "completed", "not_run"]
        )
        for row in rows[:2]:
            root = self.out / "cases" / row["case"]["id"] / "run"
            segment = root / "artifacts/segments/001"
            self.assertEqual((segment / "program.py").read_text(), self.program.read_text())
            self.assertEqual(
                json.loads((segment / "result.json").read_text())["program"]["status"], "PASS"
            )
        self.assertLess(
            max(r["started_at"] for r in rows[:2]),
            min(r["started_at"] + r["wall_s"] for r in rows[:2]),
        )
        seal = self.out / "cases/c0/seal.json"
        old = seal.read_bytes()
        summary = from_config(self.config, self.out, resume=True)
        self.assertEqual(summary["executed_cases"], 3)
        self.assertEqual(old, seal.read_bytes())
        self.config.write_text(self.config.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "配置已变化"):
            from_config(self.config, self.out, resume=True)

    def test_device_mapping_and_model_identity(self):
        def render(n):
            return dict(backend="egl", gpu=n)

        spec = {"devices": [dict(render=render(1)), dict(render=render(2), concurrency=2)]}
        schedule = deployment(spec, self.spec["cases"])
        self.assertEqual(
            [slot["render_env"]["CUDA_VISIBLE_DEVICES"] for slot in schedule["slots"]],
            ["1", "2", "2"],
        )
        spec["devices"][0]["sam3_socket"] = "/tmp/sam3.sock"
        with self.assertRaisesRegex(ValueError, "权重"):
            deployment(spec, self.spec["cases"])
        spec["devices"][0]["sam3_model"] = dict(model="SAM 3", sha256="0" * 64, threshold=0.5)
        spec["devices"][0]["render"] = render(2)
        with self.assertRaisesRegex(ValueError, "同一"):
            deployment(spec, self.spec["cases"])

    def test_partial_time_overlap_excludes_resume_gap(self):
        from roz.eval.metrics import execution_windows

        rows = [
            dict(started_at=t, wall_s=d, execution_status="completed")
            for t, d in [(10, 4), (12, 5), (21, 3)]
        ]
        raw = execution_windows(rows)
        self.assertEqual(raw["active_s"], 10)
        self.assertEqual(raw["gap_s"], 4)
        self.assertEqual(raw["completed_per_hour"], 1080)

    def test_scenario_evidence_for_missing_development_seed(self):
        from roz.benchmarks.libero.tasks import LIBERO_TASKS
        from roz.eval.plan import development_ledger, split_check

        directory = self.root / "dev"
        backend = "libero-swap-can-joint"
        (directory / "run.json").write_text(
            json.dumps({"phase": "development", "backend": backend})
        )
        private = directory / "private"
        private.mkdir()
        record = dict(
            suite="LIBERO-PRO",
            task=LIBERO_TASKS[backend]["task"],
            controller="JOINT_POSITION",
            initial_state_index=0,
        )
        case = dict(id="same", backend=backend, seed=1, source_group="group")
        with self.assertRaisesRegex(ValueError, "unknown development"):
            split_check([case], development_ledger([directory]), [])
        (private / "scenario.json").write_text(json.dumps(record))
        ledger = development_ledger([directory])
        self.assertTrue(split_check([case], ledger, [])["scene_key_disjoint"])
        with self.assertRaisesRegex(ValueError, "leakage"):
            split_check([{**case, "seed": 0}], ledger, [])
        (private / "scenario.json").write_text(json.dumps({**record, "task": "unknown"}))
        with self.assertRaisesRegex(ValueError, "场景"):
            development_ledger([directory])
