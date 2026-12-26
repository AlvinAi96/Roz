"""清单只读，冻结单题时不加载旧实验或启动推理服务。"""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import benchmarks
from scripts.libero.run import specification


class BenchmarkInventoryTests(unittest.TestCase):
    def test_tabletop_example_uses_only_public_actions(self):
        """从用户样例冻结并检查执行结果，避免只看批次进程退出码。"""
        from roz.eval.batch import run
        from roz.eval.plan import freeze

        examples = Path(__file__).resolve().parents[2] / "examples"
        spec = json.loads((examples / "evaluation-tabletop.json").read_text())
        for key in ("privileged", "task_prior", "trusted_code"):
            self.assertFalse(spec.get("information_access", {}).get(key, False))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "dev").mkdir()
            spec["development_roots"] = ["dev"]
            spec["policy"]["file"] = str(examples / spec["policy"]["file"])
            source = root / "fixture.json"
            source.write_text(json.dumps(spec))
            freeze(source, root / "batch")
            report = run(root / "batch/plan.json")
            self.assertEqual(report["protocol_status"], "PASS")
            self.assertEqual(report["executed_cases"], 2)
            for case in report["cases"]:
                self.assertEqual(case["execution_status"], "completed")
                self.assertEqual(case["task_status"], "FAIL")
                self.assertEqual(case["report"]["actions_confirmed"], 1)

    def test_fixed_coverage(self):
        suites = benchmarks.inventory()
        self.assertEqual(
            {key: len(rows) for key, rows in suites.items()},
            {"libero": 40, "robotwin": 50, "robodojo": 34, "behavior": 50},
        )
        for suite, rows in suites.items():
            with self.subTest(suite=suite):
                self.assertEqual([row["number"] for row in rows], list(range(1, len(rows) + 1)))
                self.assertEqual(len({(row["task"], row["seed"]) for row in rows}), len(rows))
        self.assertEqual({row["seed"] for row in suites["robotwin"]}, {2})
        self.assertEqual({row["seed"] for row in suites["robodojo"]}, {0})
        self.assertEqual(
            [(row["task"], row["seed"]) for row in suites["behavior"]],
            [
                (task, seed)
                for seed in range(1, 26)
                for task in ("picking_up_trash", "turning_on_radio")
            ],
        )

    def test_invalid_manifest(self):
        read = benchmarks.read

        def invalid(path, update):
            def load(relative):
                data = read(relative)
                if path == relative:
                    update(data)
                return data

            with self.subTest(path=path), patch.object(benchmarks, "read", load):
                with self.assertRaises(ValueError):
                    benchmarks.inventory()

        invalid("configs/libero/tasks.json", lambda d: d["cases"][0].update(seed=3))
        invalid("configs/libero/tasks.json", lambda d: d["cases"][1].update(id=d["cases"][0]["id"]))
        invalid("configs/robotwin/tasks.json", lambda d: d["tasks"].pop())
        invalid("configs/robotwin/run.json", lambda d: d.update(start_seed=False))
        invalid("configs/robotwin/tasks.json", lambda d: d["tasks"].__setitem__(0, "../outside"))
        invalid("configs/robodojo/tasks.json", lambda d: d[0].update(description="modified"))

    def test_plan_selects_one_case_and_isolates_services(self):
        with tempfile.TemporaryDirectory() as tmp:
            dev = Path(tmp)
            out = dev / "new"
            spec = specification("spatial-06-36", out, dev, 0)
            self.assertEqual(len(spec["cases"]), 1)
            self.assertEqual(spec["cases"][0]["seed"], 36)
            self.assertEqual(spec["development_roots"], [str(dev.resolve())])
            self.assertEqual(spec["information_access"], {"sensors": "rgbd"})
            self.assertEqual(
                spec["policy"]["codex_model_config"]["model_reasoning_effort"], "medium"
            )
            (device,) = spec["devices"]
            self.assertEqual(device["render"]["gpu"], 0)
            self.assertEqual(Path(device["sam3_socket"]).parent, out)
            self.assertNotEqual(device["sam3_socket"], device["pyroki_socket"])
            self.assertFalse(out.exists())
            for key, gpu, dest in [
                ("absent", 0, out),
                ("spatial-06-36", -1, out),
                ("spatial-06-36", 0, out / ("a" * 110)),
            ]:
                with self.subTest(key=key, gpu=gpu), self.assertRaises(ValueError):
                    specification(key, dest, dev, gpu)
