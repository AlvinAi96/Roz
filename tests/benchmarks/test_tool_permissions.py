"""四套入口的声明和权限，不启动模型或仿真。"""

import ast
from contextlib import nullcontext
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace

from roz.skills import robot_skill
from roz import settings
from roz.benchmarks import load
from roz.benchmarks.behavior import adapter as mobile
from roz.benchmarks.libero import adapter as single
from roz.benchmarks.robodojo import adapter as dojo
from roz.benchmarks.robotwin import adapter as twin
from roz.records.provenance import provenance
from roz.benchmarks.libero import control
from roz.runtime.access import AccessPolicy
from roz.runtime.segments import worker


class RegistryTests(unittest.TestCase):
    def test_shared_skill_and_isolated_supplements(self):
        common = robot_skill().strip()
        for name in ["batch", "plan_motion", "jaw_deferred", "dual(", "program=", "finish"]:
            self.assertNotIn(name, common)
        for adapter in [single, twin, dojo, mobile]:
            profile = adapter.PROFILE
            text = adapter.INTERFACE.profile.instructions()
            for section in ["目标", "适用条件", "输入与输出", "操作与检查", "失败处理", "验证证据"]:
                self.assertEqual(text.count("## " + section), 2)
            self.assertTrue(text.startswith(common))
            self.assertEqual(text.count(" 操作补充"), 1)
            self.assertIn(profile.benchmark + " 操作补充", text)
            for token in ["0.765", "0.773", "桌面z", "record_model_call", "search_experience"]:
                self.assertNotIn(token, text)
        self.assertNotIn("base", dojo.PROFILE.operations)
        self.assertNotIn("left", single.PROFILE.operations)
        self.assertNotIn("gripper", twin.PROFILE.operations)
        self.assertNotIn("move", mobile.PROFILE.operations)

    def test_bad_profile_fails_during_load(self):
        folder = settings.suite_dir("robodojo")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "robodojo"
            p.mkdir()
            for field, bad in [
                ("arms", ["left"]),
                ("requires", ["mobile_base"]),
                ("allow", {"action/single": ["left"]}),
                ("allow", {"action/multi": ["missing"]}),
                ("allow", {"action/multi": ["left", "left"]}),
                ("skill_requires", ["base"]),
            ]:
                data = json.loads((folder / "tools.json").read_text())
                data[field] = bad
                (p / "tools.json").write_text(json.dumps(data))
                with (
                    self.subTest(field=field, bad=bad),
                    patch.object(settings, "ROOT", p.parent),
                    self.assertRaises(ValueError),
                ):
                    load(
                        p / "adapter.py",
                        arms=dojo.PROFILE.arms,
                        supported=dojo.SUPPORTED,
                        capabilities={"dual_arm"},
                        private=(dojo.RULE,),
                        sources=(*dojo.RULE.inputs, "steps", "remaining", "reserve"),
                    )

    def test_programs_do_not_share_permissions(self):
        def request(program):
            return dict(goal="观察", program=program)

        self.assertEqual(dojo.parse_program("robot", request("[]")), [])
        self.assertEqual(mobile.parse_program("robot", request("{}")), {})
        self.assertIn("base", mobile.parse_program("robot", request('{"base":[0,0,0]}')))
        for adapter, program in [
            (dojo, "{}"),
            (mobile, "[]"),
            (dojo, '{"base":[0,0,0]}'),
            (mobile, '{"hold":4}'),
            (dojo, '{"hold":2,"hold":4}'),
            (mobile, '{"left":1,"success":1}'),
            (dojo, '{"reward":1}'),
            (dojo, '{"hold":NaN}'),
        ]:
            with self.subTest(program=program), self.assertRaises(ValueError):
                adapter.parse_program("robot", request(program))
        with self.assertRaises(ValueError):
            mobile.parse_program("dual", request("{}"))

    def test_dual_declaration_matches_dispatch(self):
        self.assertEqual(set(twin.SUPPORTED), twin.PROFILE.operations)
        self.assertIn("measure_rim", twin.QUERIES)
        for adapter in (single, mobile, dojo):
            self.assertNotIn("measure_rim", adapter.PROFILE.operations)
            with self.assertRaises(ValueError):
                adapter.PROFILE.require("measure_rim")
        for args in [
            dict(op="gripper"),
            dict(op="open", side="panda"),
            dict(op="look", reward=True),
            dict(op="preview", candidates=[{"middle": []}]),
            dict(op="look", queries=[{"hidden_pose": 1}]),
        ]:
            with self.assertRaises(ValueError):
                twin.validate("dual", args)

    def test_dual_rejection_before_actuation(self):
        from roz.benchmarks.robotwin.episode import Episode

        port = Mock()
        with tempfile.TemporaryDirectory() as tmp:
            ep = Episode(port, Path(tmp))
            reply, _ = ep.handle("dual", dict(op="move", side="panda"))
            self.assertFalse(reply["success"])
            port.submit.assert_not_called()
            port.control.plan.assert_not_called()

    def test_single_declared_tools_and_programs(self):
        def entries(module, variable):
            tree = ast.parse(Path(module.__file__).read_text())
            table = next(
                node.value
                for node in ast.walk(tree)
                if isinstance(node, ast.Assign)
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == variable
            )
            return {k.value for k in table.keys}

        self.assertEqual(entries(control, "methods"), single.PROFILE.operations)
        self.assertEqual(
            entries(worker, "namespace") - {"__name__", "execute"}, single.PROFILE.operations
        )
        self.assertFalse(
            single.INTERFACE.batch & {"step", "gripper", "execute_joint_path", "record_model_call"}
        )
        tools = {item["name"]: item["category"] for item in single.tool_catalog({})}
        for key in ["check_grasp", "check_place", "verify_target"]:
            self.assertEqual(tools[key], "state_result_check")
        self.assertNotIn("save_experience", tools)
        self.assertIn("save_experience", single.interface({"task_prior": True}).profile.operations)
        with self.assertRaises(ValueError):
            control.dispatch(SimpleNamespace(adapter=single), "left", {})

    def test_single_session_instructions(self):
        for sensors in ("rgb", "rgbd"):
            enabled = single.session_tools({"sensors": sensors}, vla=False, learned=False)
            text = single.interface({"sensors": sensors}).profile.instructions()
            self.assertEqual(single.interface({"sensors": sensors}).profile.operations, enabled)
            self.assertEqual("adjust_view" in text, sensors == "rgbd")
            self.assertNotIn("run_vla", text)
            self.assertNotIn("execute_learned_policy", text)
        self.assertIn("run_vla", single.session_tools({}, vla=True, learned=False))

    def test_libero_capture_suggestion_is_optional_and_scoped(self):
        frame = dict(
            metadata=dict(camera="robot0_eye_in_hand", calibration=dict(width=256, height=256))
        )
        current = Mock(return_value=frame)
        runtime = SimpleNamespace(
            adapter=single,
            access=AccessPolicy(),
            vla_socket=None,
            learning=SimpleNamespace(models={}),
            tool_lock=nullcontext(),
            guard=Mock(),
            tool=Mock(),
            measurements=SimpleNamespace(current=current),
            backend=SimpleNamespace(capture_resolutions=(256, 512)),
        )
        # 夹具只提供公开相机能力和当前帧，不提供任务编号、真值或判据。
        empty = dict(obs_id="frame", status="PASS", candidates=[])
        geometry = dict(obs_id="frame", status="UNKNOWN", candidate_id="item")
        args = dict(obs_id="frame", target="object")
        hint = dict(op="capture", camera="robot0_eye_in_hand", resolution=512)
        for name, receipt in (("measure", empty), ("prepare_grasp", geometry)):
            runtime.tool.reset_mock()
            runtime.tool.return_value = receipt
            result = control.invoke(runtime, name, args)
            self.assertEqual(result, {**receipt, "retry_capture": hint})
            self.assertNotIn("retry_capture", receipt)
            runtime.tool.assert_called_once_with(name, args)
            current.assert_called_with("frame")
        for name, receipt in (
            ("measure", dict(empty, candidates=[{}])),
            ("measure", dict(empty, status="UNKNOWN")),
            ("prepare_grasp", dict(geometry, status="PASS")),
            ("prepare_grasp", dict(geometry, attempts=[{"status": "UNKNOWN"}])),
            ("prepare_grasp", dict(obs_id="frame", status="UNKNOWN")),
        ):
            runtime.tool.return_value = receipt
            self.assertIs(control.invoke(runtime, name, args), receipt)
        runtime.tool.return_value = empty
        for policy in (AccessPolicy(sensors="rgb"), AccessPolicy(privileged=True)):
            runtime.access = policy
            self.assertIs(control.invoke(runtime, "measure", args), empty)
        runtime.access = AccessPolicy()
        with patch.object(single, "session_tools", return_value={"measure"}):
            self.assertIs(control.invoke(runtime, "measure", args), empty)
        runtime.backend.capture_resolutions = (256,)
        self.assertIs(control.invoke(runtime, "measure", args), empty)
        runtime.backend.capture_resolutions = (256, 512)
        frame["metadata"]["calibration"] = dict(width=512, height=512)
        self.assertIs(control.invoke(runtime, "measure", args), empty)
        current.return_value = None
        self.assertIs(control.invoke(runtime, "measure", args), empty)

    def test_libero_parameters_stay_in_the_authorized_guide(self):
        from roz.benchmarks.libero.prompts import guide
        from roz.tools.planning.common.relative_placement import RELATIONS

        for tool, terms in (
            ("prepare_grasp", ("obs_id", "target", "pixel_xy")),
            ("gripper", ("preset", "opening_m")),
            ("grasp_candidates", ("auto", "surface", "cylinder")),
            ("propose_relative_placement", RELATIONS),
        ):
            self.assertNotIn(tool + ":", guide(set()))
            for word in terms:
                self.assertIn(word, guide({tool}))
        for other in (twin, dojo, mobile):
            self.assertNotIn("retry_capture", other.INTERFACE.profile.instructions())

    def test_source_fingerprint(self):
        files = provenance()
        for adapter in [single, dojo, mobile, twin]:
            key = adapter.PROFILE.benchmark
            for name in [
                f"configs/{key}/tools.json",
                f"skills/{key}/SKILL.md",
                f"benchmarks/{key}/adapter.py",
            ]:
                self.assertIn(name, files)

    def test_no_cross_registration_after_restricted_profile(self):
        from roz.benchmarks.libero.policy import session_policy

        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "run.json").write_text("{}")
            broker = session_policy(tmp)
            broker.observed = True  # 检查第二道权限检查，不依赖首帧缺失来拒绝。
            with patch("roz.benchmarks.libero.policy.command") as call:
                for name in (
                    "left",
                    "execute",
                    "model-call",
                    "restore",
                    "save_experience",
                    "record_model_call",
                ):
                    response, _ = broker.handle(
                        "robot", {"command": "tool", "payload": {"op": name}}
                    )
                    self.assertFalse(response["success"])
                call.assert_not_called()

    def test_tool_modules_have_one_canonical_package(self):
        import roz.tools
        from roz.functions.kinematics import pose_ik
        from roz.tools.action.single import gripper
        from roz.tools.perception.common import measurement
        from roz.tools.verification.common import grasp_check

        self.assertEqual(len(roz.tools.__path__), 1)
        for module in (pose_ik, gripper, measurement, grasp_check):
            with self.subTest(name=module.__name__):
                actual = Path(module.__file__).relative_to(Path(roz.tools.__file__).parents[2])
                self.assertEqual(actual.with_suffix("").parts, tuple(module.__name__.split(".")))

    def test_camera_transform_ignores_simulator_extrinsics(self):
        import numpy as np
        from roz.benchmarks.robotwin.backend import RobotPort

        port = RobotPort.__new__(RobotPort)
        port._env = Mock()
        port._env._roz_head = dict(forward=[1, 0, 0], left=[0, 1, 0], position=[1, 2, 3])
        camera = dict(rgb=np.zeros((2, 2, 3)), depth=np.ones((2, 2)), intrinsic_cv=np.eye(3))
        port._env.get_obs.return_value = {"observation": {"head_camera": camera}}
        before = port.capture()
        camera.update(extrinsic_cv=np.full((3, 4), 999), object_pose="forbidden", success=True)
        after = port.capture()
        self.assertEqual(set(after), {"rgb", "depth", "intrinsic_cv", "extrinsic_cv"})
        for key in before:
            np.testing.assert_array_equal(before[key], after[key])
