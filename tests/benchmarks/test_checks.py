"""检查声明、模型视图和实际拒绝路径。全程离线。"""

import json
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from roz.benchmarks.libero.policy import session_policy
from roz.benchmarks import load
from roz.benchmarks.behavior import adapter as mobile
from roz.benchmarks.behavior.checks.protocol import first_observation
from roz.benchmarks.libero import adapter as single
from roz.benchmarks.libero.checks.coverage import coverage
from roz.benchmarks.robodojo import adapter as dojo
from roz.benchmarks.robodojo.checks.scene import initial, layout
from roz.benchmarks.robotwin import adapter as twin
from roz.benchmarks.robotwin.checks.tracking import tracking
from roz.checks.__main__ import HERE, render
from roz.checks.common.access import AccessConflict
from roz.checks.common.budget import check_steps, check_time
from roz.checks.common.model_stream import disconnected
from roz.checks.registry import bind, COMMON
from roz.checks.schema import Disposition, Paused
from roz.runtime.segments.robot_api import dispatch


class CheckTests(unittest.TestCase):
    def test_generated_and_scoped(self):
        self.assertEqual(render(), (HERE / "README.md").read_text())
        rules = {}
        for adapter in (single, mobile, dojo, twin):
            profile = adapter.PROFILE
            private = {adapter.RULE}
            if adapter is twin:
                private.update((twin.DESCENT, twin.WRIST, twin.FINGERS))
            self.assertEqual(set(profile.checks.rules) - set(COMMON), private)
            for rule in profile.checks.rules:
                rules[rule.code] = rule
                self.assertEqual(rule.code in profile.instructions(), bool(rule.hint))
        self.assertEqual(len(rules), 12)
        guide = render()
        for code in rules:
            self.assertEqual(guide.count(f"<code>{code}</code>"), 1)
        for rule in COMMON:
            self.assertIn(rule.code, (HERE / "common/README.md").read_text())
        self.assertEqual(
            {r.code for r in rules.values() if r.disposition == Disposition.PAUSE},
            {"ACCESS_CONFIG_CONFLICT", "STREAM_LOST", "SCENE_MISMATCH", "DEADLINE_REACHED"},
        )
        checks = twin.PROFILE.checks
        self.assertEqual(checks.active({"move"}, twin.RULE.stage), (twin.RULE,))
        self.assertNotIn(twin.RULE, checks.active({"look"}))
        self.assertEqual(checks.active({"shift"}, twin.DESCENT.stage), (twin.DESCENT,))
        self.assertNotIn(twin.DESCENT, checks.active({"move", "open", "look"}))
        for command in ("move", "preview"):
            self.assertEqual(checks.active({command}, twin.WRIST.stage), (twin.WRIST,))
            self.assertEqual(checks.active({command}, twin.FINGERS.stage), (twin.FINGERS,))
        self.assertNotIn(twin.WRIST, checks.active({"shift", "trial", "place", "open"}))
        self.assertNotIn("REQUEST_TOO_LONG", mobile.PROFILE.instructions())

    def test_dependencies_fail_closed(self):
        required = [r.code for r in mobile.PROFILE.checks.rules]
        for codes, sources in [
            (required[:-1], mobile.RULE.inputs),
            (required + [required[0]], mobile.RULE.inputs),
            (required[:-1] + [dojo.RULE.code], mobile.RULE.inputs),
            (required, ("program",)),
        ]:
            with self.assertRaises(AccessConflict) as caught:
                bind(codes, (mobile.RULE,), sources, (), mobile.SUPPORTED)
            self.assertIsNone(caught.exception.event.public())

    def test_optional_absent(self):
        profile = load(
            single.__file__,
            arms=("panda",),
            capabilities=("joint_control",),
            private=(single.RULE,),
            diagnostics=single.DIAGNOSTICS,
            sources=("steps", "remaining", "reserve", "visual_execution"),
            supported=single.SUPPORTED - {"check_grasp"},
        )
        self.assertNotIn("check_grasp", profile.operations)
        self.assertIn("已移除", profile.listing())
        with patch.object(single, "PROFILE", profile):
            self.assertNotIn("check_grasp", single.instructions(profile.operations))

    def test_private_evidence_and_tool_rejection(self):
        with TemporaryDirectory() as root:
            Path(root, "run.json").write_text("{}")
            broker = session_policy(root)
            broker.observed = True  # 此例只测试通过首帧检查后的权限。
            reply, _ = broker.handle(
                "robot", dict(command="tool", payload={"name": "save_experience"})
            )
            visible = json.loads(reply["contentItems"][0]["text"])["incident"]
            self.assertEqual(visible["code"], "ACCESS_DENIED")
            self.assertIn("capture", visible["available"])
            self.assertNotIn("save_experience", str(visible))
        for tool in single.DIAGNOSTICS:
            self.assertIsNone(coverage(False, tool))
            result = dispatch(
                SimpleNamespace(visual_execution=True, interface=single.INTERFACE), tool, {}
            )
            self.assertEqual(result["status"], "NOT_CHECKED")
            self.assertEqual(result["incident"]["action"], "SKIP_DIAGNOSTIC")

    def test_boundaries(self):
        self.assertIsNone(check_steps(5, 7, 2))
        self.assertEqual(check_steps(6, 7, 2).public()["available_steps"], 5)
        self.assertIsNone(check_time(0.01))
        self.assertIsNone(check_time(0).public())
        self.assertIsNone(disconnected(True, None, False))
        self.assertFalse(disconnected(False, 7, False).host()["evidence"]["replay"])
        self.assertIsNone(first_observation(False, {}))
        self.assertIsNone(first_observation(True, {"base": []}))
        self.assertEqual(first_observation(False, {"base": []}).public()["code"], "OBSERVE_FIRST")
        for func, args in [
            (check_steps, (True, 3)),
            (check_time, (float("nan"),)),
            (first_observation, (None, {})),
            (disconnected, (None, None, False)),
            (coverage, (None, "check")),
        ]:
            with self.assertRaises(ValueError):
                func(*args)

    def test_tracking(self):
        for arm in ("left", "right"):
            self.assertIsNone(tracking(arm, 35, 20, 7))
            for mm, deg in [(35.0001, 0), (0, 21)]:
                event = tracking(arm, mm, deg, 7)
                self.assertEqual(event.public()["action"], "STOP_SEGMENT")
                self.assertNotIn("limits", event.public())
                self.assertEqual(event.host()["evidence"]["limits"], [35, 20])
            for value in [float("nan"), None, -1]:
                with self.assertRaises(ValueError):
                    tracking(arm, value, 0, 1)

    def test_scene_host_only(self):
        self.assertIsNone(initial(0, 0, 1, 1))
        self.assertIsNone(layout([0], "sample_0.json", "sample"))
        for event in [
            initial(0, 1, 1, 1),
            layout([0], None, "sample"),
            layout([1], "sample_0.json", "sample"),
        ]:
            self.assertIsNone(event.public())
            self.assertEqual(event.rule.code, "SCENE_MISMATCH")
        manager = SimpleNamespace(
            idx=0,
            eval_seed=0,
            num_envs=1,
            task_name="sample",
            seed_info=[dict(scene_layout="sample_0.json")],
        )
        fake = SimpleNamespace(SeedManager=SimpleNamespace(get_seeds=Mock(return_value=[0])))
        with (
            patch.dict(sys.modules, {"env.seed_manager.seed_manager": fake}),
            TemporaryDirectory() as root,
            patch.dict(os.environ, ROZ_DOJO_EPISODE_DIR=root),
        ):
            once = runpy.run_path(str(HERE.parents[2] / "scripts/robodojo/guard.py"))["once"]
            self.assertEqual(once(manager, 1), [0])
            with self.assertRaises(Paused):
                once(manager, 1)
            self.assertEqual(
                json.loads(Path(root, "scene-rejected.jsonl").read_text())["code"], "SCENE_MISMATCH"
            )

    def test_dojo_shorter_request(self):
        from roz.benchmarks.robodojo.joint.planner import Planner

        planner = Planner("", Path("."))
        planner.index, planner.remaining = 1, 3
        reply, data = planner._handle("robot", dict(goal="", program='{"hold":4}'))
        self.assertFalse(reply["success"])
        self.assertEqual(data["available_steps"], 3)
        self.assertTrue(planner.actions.empty())
