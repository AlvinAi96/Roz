"""只使用本地轻量环境验证 YAML、真实子进程隔离、脚本和清理。"""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from roz.runtime.client import Client
from roz.runtime.config import load_yaml, task_options

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "configs/examples"


class TaskConfigTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_device_and_task_resolve_without_model_startup(self):
        settings = task_options(EXAMPLES / "libero_agent.yaml")
        self.assertEqual((settings.backend, settings.seed), ("libero-swap-can", 0))
        self.assertEqual(settings.agent, "codex")
        self.assertEqual(settings.render_env["MUJOCO_EGL_DEVICE_ID"], "0")
        self.assertEqual(settings.render_env["CUDA_VISIBLE_DEVICES"], "0")

    def test_manual_and_fixed_program_examples_resolve_without_simulation(self):
        manual = task_options(EXAMPLES / "libero_manual.yaml")
        self.assertEqual((manual.agent, manual.backend), ("manual", "libero-swap-can-joint"))
        spec = load_yaml(EXAMPLES / "libero_programs.yaml")
        self.assertEqual(spec["policy"]["kind"], "restricted_program")
        program = (EXAMPLES / spec["policy"]["file"]).resolve()
        self.assertEqual(program, ROOT / "examples/can_to_basket.py")
        self.assertTrue(program.is_file())
        self.assertEqual(
            [(EXAMPLES / path).resolve() for path in spec["development_roots"]], [ROOT / "runs"]
        )

    def test_reject_ambiguous_or_invalid_config(self):
        path = self.root / "task.yaml"
        for text in (
            "agent: manual\nagent: codex",
            "seeds: 0",
            "seed: -1",
            "render: {gpu: 0}",
            "limits: {seconds: true}",
            "agent: false",
        ):
            path.write_text("backend: tabletop\n" + text)
            with self.subTest(text=text), self.assertRaises(ValueError):
                task_options(path)

    def launch(self, run):
        worker = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "roz",
                "run",
                "--config",
                str(EXAMPLES / "tabletop.yaml"),
                "--run",
                str(run),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        def stop():
            if worker.poll() is None:
                worker.terminate()
            worker.communicate(timeout=10)

        self.addCleanup(stop)
        deadline = time.monotonic() + 8
        while not (run / "host.json").exists():
            if worker.poll() is not None or time.monotonic() > deadline:
                self.fail("宿主未就绪")
            time.sleep(0.02)
        client = Client(json.loads((run / "host.json").read_text())["session"], timeout=5)
        return worker, client

    def test_two_hosts_and_file_execution(self):
        a, b = [self.launch(self.root / ("nested-" * 16) / name) for name in ("left", "right")]
        self.assertNotEqual(a[0].pid, b[0].pid)
        result = json.loads(
            subprocess.check_output(
                [sys.executable, "-m", "roz", "exec", str(ROOT / "examples/first_step.py")],
                env={**os.environ, "ROZ_SESSION": a[1].path},
                timeout=10,
            )
        )
        self.assertEqual(result["program"]["status"], "PASS")
        self.assertEqual(result["subtask"]["status"], "NOT_CHECKED")
        self.assertEqual(json.loads(result["program_output"]["stdout"])["result"], [0, 1])
        for (worker, client), steps in [(a, 1), (b, 0)]:
            self.assertEqual(client.call("observe")["observation"]["steps"], steps)
            client.call("finish", close_host=True)
            out, err = worker.communicate(timeout=8)
            self.assertEqual(worker.returncode, 0, err)
            self.assertEqual(json.loads(out)["session"], client.path)
            self.assertFalse(Path(client.path).exists())
