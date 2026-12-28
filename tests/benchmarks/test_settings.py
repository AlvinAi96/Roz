"""用临时配置测试入口、模型声明和真实执行前的权限检查。"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

from roz import settings
from roz.records.provenance import CONFIG_FILES, provenance
from roz.runtime.policy import mode
from scripts import benchmarks
from scripts.libero.run import specification
from scripts.robotwin import run as twin


class SettingsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        root = self.folder / "configs"
        for name in CONFIG_FILES:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(settings.ROOT / name, root / name)
        for target in (
            patch.object(settings, "ROOT", root),
            patch.object(benchmarks, "ROOT", self.folder),
            patch.dict(os.environ),
        ):
            target.start()
            self.addCleanup(target.stop)
        os.environ.pop("ROZ_POLICY_MODE", None)

    def change(self, filename, update):
        path = settings.ROOT / filename
        data = settings.read(path)
        update(data)
        path.write_text(json.dumps(data))

    def test_local_files_are_not_collected_for_provenance(self):
        original = provenance()
        # 如果尝试读取这些文件，断开的链接会令测试失败。
        for name in (
            "auth.json",
            "libero/credentials.json",
            "behavior/secrets.yaml",
            "examples/local.yaml",
        ):
            (settings.ROOT / name).symlink_to("missing-fixture")
        self.assertEqual(provenance(), original)

    def test_invalid_values_fail_before_launch(self):
        for suite, update in [
            ("robotwin", lambda c: c.update(start_seed=True)),
            ("robotwin", lambda c: c["limits"].update(calls=0)),
            ("behavior", lambda c: c.update(seeds=[1, 1])),
            ("behavior", lambda c: c.update(seeds=[c["smoke_seed"]])),
            ("robodojo", lambda c: c["limits"].update(action_wait=391)),
            ("robodojo", lambda c: c["limits"].update(host_seconds=c["limits"]["seconds"])),
            ("libero", lambda c: c.update(information_access={"privileged": True})),
            ("libero", lambda c: c.update(failure_checkpoints="false")),
            ("libero", lambda c: c["limits"].update(reserve=c["limits"]["actions"])),
        ]:
            name = f"{suite}/run.json"
            path = settings.ROOT / name
            original = path.read_bytes()
            with self.subTest(suite=suite):
                self.change(name, update)
                with self.assertRaisesRegex(ValueError, "run.json"):
                    settings.run_config(suite)
            path.write_bytes(original)

    def test_json_and_policy_are_strict(self):
        path = settings.ROOT / "policy.json"
        for data in ['{"mode":1,"mode":2}', '{"x":NaN}', "[]"]:
            path.write_text(data)
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, "policy.json"):
                settings.policy()
        with self.assertRaises(ValueError):
            settings.suite_dir("../../other")

    def test_model_and_limits_reach_libero(self):
        self.change(
            "policy.json", lambda c: c.update(mode="tool_only", model_reasoning_effort="high")
        )
        self.change("libero/run.json", lambda c: c["limits"].update(programs=7))
        spec = specification("spatial-06-36", self.folder / "run", self.folder, None)
        self.assertEqual(spec["policy"]["codex_model_config"]["model_reasoning_effort"], "high")
        self.assertEqual(spec["limits"]["programs"], 7)
        self.assertEqual(mode(), "tool_only")
        with patch.dict(os.environ, ROZ_POLICY_MODE="code_only"):
            self.assertEqual(mode(), "code_only")
        self.assertEqual(mode(), "tool_only")

    def test_task_subset_is_explicit(self):
        folder = "scripts/robodojo/protocol"
        source = Path(__file__).resolve().parents[2] / folder / "tasks.json"
        (self.folder / folder).mkdir(parents=True)
        shutil.copy(source, self.folder / folder)
        self.change("robotwin/tasks.json", lambda c: c.update(tasks=["lift_pot"]))
        self.change("robotwin/run.json", lambda c: c.update(start_seed=4))
        self.change("behavior/run.json", lambda c: c.update(seeds=[2]))
        with self.assertRaisesRegex(ValueError, "--custom"):
            benchmarks.inventory()
        rows = benchmarks.inventory(standard=False)
        self.assertEqual(rows["robotwin"], [dict(number=1, task="lift_pot", seed=4)])
        self.assertEqual(len(rows["behavior"]), 2)
        with patch.object(twin, "task_names", return_value=("lift_pot", "other")):
            self.assertEqual(twin.configured_tasks(), ["lift_pot"])
        with (
            patch.object(twin, "task_names", return_value=("other",)),
            self.assertRaises(ValueError),
        ):
            twin.configured_tasks()

    def test_new_session_uses_the_same_config_for_disclosure_and_execution(self):
        self.change("policy.json", lambda c: c.update(mode="tool_only"))
        self.change("robotwin/run.json", lambda c: c["limits"].update(calls=9))
        self.change(
            "robotwin/tools.json", lambda c: c["allow"]["verification/common"].remove("alignment")
        )
        code = textwrap.dedent("""
            import sys, json
            from pathlib import Path
            from roz import settings
            settings.ROOT = Path(sys.argv[1])
            from roz.benchmarks.__main__ import effective
            from roz.benchmarks.robotwin.adapter import INTERFACE, validate
            from roz.checks.common.access import Denied
            cfg = effective("robotwin")
            blocked = False
            try:
                validate("dual", {"op": "alignment"})
            except Denied:
                blocked = True
            print(json.dumps([cfg, INTERFACE.limit, sorted(INTERFACE.batch), blocked]))
        """)
        out = subprocess.check_output(
            [sys.executable, "-B", "-c", code, str(settings.ROOT)], text=True
        )
        cfg, limit, queries, blocked = json.loads(out)
        self.assertEqual(limit, 9)
        self.assertEqual(cfg["run"]["limits"]["calls"], limit)
        self.assertEqual(cfg["interface"]["enabled"]["verification/common"], ["compare"])
        self.assertNotIn("execute", cfg["interface"]["commands"])
        self.assertNotIn("alignment", queries)
        self.assertTrue(blocked)
        self.assertTrue(all(Path(path).is_file() for path in cfg["skills"]))
