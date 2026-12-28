"""用相同的公开回执检查三种操作协议的存档、篡改拒绝和调试分支。"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from roz.benchmarks import interface_for
from roz.checks.common.budget import deadline
from roz.contracts import Limits
from roz.runtime.budget import Budget
from roz.runtime.checkpoint.archive import Archive
from roz.runtime.checkpoint.branch import Branch, Source, listing
from roz.runtime.checkpoint.record import receive, recording
from roz.runtime.policy import Policy, reply


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.root = self.path / "original"
        self.root.mkdir()
        self.secret = "HIDDEN_PHYSICAL_STATE"

    def session(self, suite="behavior", *, remote=False, capture=None, retries=1):
        spec = interface_for(suite)
        op = {
            "behavior": {"left": 1},
            "robotwin": {"op": "open", "side": "left"},
            "robodojo": {"hold": 2},
        }[suite]
        saved = []

        def data():
            saved.append(True)
            return 7, 100, {self.secret: np.arange(3), "key": {("x", 2): b"state"}}

        def handler(name, arguments):
            if remote:
                receive(self.root, data)
            return reply({"step": 7})

        with recording(
            self.root, spec, {"task": "demo", "seed": 1}, 90, None if remote else (capture or data)
        ) as before:
            policy = Policy(
                spec, handler, self.root, "hybrid", requires_image=False, before_action=before
            )
            policy.handle("robot", dict(command="observe", payload={}))
            self.assertFalse(saved)
            code = "\n".join([f"result = call({op!r})"] * retries)
            public, result = policy.handle(
                "robot", dict(command="execute", payload=dict(code=code))
            )
            self.assertTrue(public["success"])
            self.assertNotIn(self.secret, str((public, result)))
            self.assertFalse((Archive(self.root).root / "index.json").exists())
        self.assertNotIn(self.secret, (self.root / "policy-events.jsonl").read_text())
        return saved

    def test_three_sources_and_tickets_never_leak(self):
        for suite in ("robotwin", "behavior", "robodojo"):
            with self.subTest(suite=suite):
                self.root = self.path / suite
                self.root.mkdir()
                self.assertEqual(self.session(suite, remote=suite == "robodojo"), [True])
                self.assertEqual([r["segment"] for r in listing(self.root)], [2])
                run = Branch(self.root, 2, self.path / "debug")
                self.assertEqual(run.state["key"][("x", 2)], b"state")
                np.testing.assert_array_equal(run.state[self.secret], [0, 1, 2])
                self.assertFalse(
                    any(
                        p.stat().st_mode & 0o077
                        for p in Archive(self.root).root.rglob("*")
                        if p.is_file()
                    )
                )

    def test_twin_restore_preserves_identical_initial_state_and_checks_writes(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from roz.benchmarks.robotwin.checkpoint import capture, restore

        sim = Mock()
        sim.pack.return_value = b"seed"
        scene = SimpleNamespace(
            physx_system=sim, get_all_actors=lambda: [], get_all_articulations=lambda: []
        )
        env = SimpleNamespace(scene=scene, robot=SimpleNamespace(), step_lim=16, take_action_cnt=0)
        arm = np.ones(7)
        episode = SimpleNamespace(
            control=SimpleNamespace(read=lambda side: arm),
            count=3,
            camera={},
            before_motion=None,
            review=Mock(),
            objects=Mock(),
        )
        step, limit, state = capture(env, episode)
        branch = SimpleNamespace(state=state, ticket=dict(step=step, steps_limit=limit))
        restore(env, episode, branch)
        sim.unpack.assert_not_called()
        sim.pack.return_value = b"moved"  # 长度不同，拒绝恢复
        with self.assertRaises(ValueError):
            restore(env, episode, branch)
        sim.unpack.assert_not_called()
        sim.pack.return_value = b"diff"
        with self.assertRaisesRegex(ValueError, "写回"):
            restore(env, episode, branch)
        sim.unpack.assert_called_once_with(b"seed")
        sim.pack.return_value = b"seed"
        branch.ticket["step"] = 1
        restore(env, episode, branch)
        self.assertEqual(sim.unpack.call_count, 2)
        self.assertEqual(env.take_action_cnt, 1)
        arm[0] = 0
        with self.assertRaises(AssertionError):
            restore(env, episode, branch)

    def test_change_program_without_refunding_calls(self):
        self.session(retries=6)
        # 原短程序已发出五个操作。只能再发一个，不能换程序重得六个名额。
        request = {
            "command": "execute",
            "payload": {"code": "call({'right': 0})\nresult = call({'left': 1})"},
        }
        branch = Branch(self.root, 7, self.path / "debug", request)
        branch.begin()
        self.assertEqual(len(list(Archive(self.root).blobs.iterdir())), 2)
        actual = []

        def send(name, args):
            self.assertIsNotNone(deadline.get())
            actual.append(json.loads(args["program"]))
            return reply({"step": 8})

        spec = interface_for("behavior")
        result = branch.run(spec, send, lambda: 7 + len(actual), before={"step": 7})
        self.assertEqual(actual, [{"right": 0}])
        self.assertEqual(result["executed"], 1)
        self.assertEqual(result["steps_remaining"], 92)
        self.assertEqual(result["requests_remaining"], spec.limit - 2)
        self.assertEqual(result["operations_remaining"], spec.limit - 7)
        self.assertFalse(result["success"])
        self.assertLessEqual(result["seconds_remaining"], 90)
        self.assertIsNone(deadline.get())
        self.assertNotIn("native", result)
        self.assertFalse((branch.out / "result.json").exists())
        self.assertEqual(result["phase"], "development")
        self.assertNotIn(self.secret, str(result))
        with self.assertRaises(ValueError):
            Branch(self.root, 7, branch.out)
        with self.assertRaises(ValueError):
            Branch(self.root, 7, self.root / "debug")

    def test_corrupted_array_index_and_record_stop_before_action(self):
        self.session()
        archive = Archive(self.root)
        for path in (
            next(archive.blobs.iterdir()),
            archive.root / "002.json",
            self.root / "policy-events.jsonl",
            archive.root / "index.json",
        ):
            with self.subTest(name=path.name):
                original = path.read_bytes()
                path.write_bytes(original + b"x")
                with self.assertRaises(ValueError):
                    Branch(self.root, 2, self.path / "out")
                self.assertFalse((self.path / "out").exists())
                path.write_bytes(original)

    def test_capture_failure_does_not_enter_reply_or_forge_snapshot(self):
        def fail():
            raise ValueError(self.secret)

        self.session(capture=fail)
        self.assertEqual(listing(self.root)[0]["method"], "unavailable")
        with self.assertRaises(ValueError):
            Branch(self.root, 2, self.path / "out")
        self.assertNotIn(self.secret, str(Source(self.root).read(2)))

    def test_x5_initial_camera_files_must_match_recorded_observation(self):
        from types import SimpleNamespace
        from PIL import Image
        from roz.runtime.checkpoint.archive import digest
        from roz.benchmarks.robodojo.checkpoint import CAMERAS, recorded_view

        frame = np.zeros((8, 8, 3), dtype=np.uint8)
        hashes = {}
        for i, name in enumerate(CAMERAS):
            path = self.root / f"2-{name}.png"
            Image.fromarray(frame + i).save(path)
            hashes[name] = digest(path.read_bytes())
        branch = SimpleNamespace(
            source=SimpleNamespace(root=self.root), state=dict(frame=2, images=hashes)
        )
        view = recorded_view(branch)
        for i, name in enumerate(CAMERAS):
            np.testing.assert_array_equal(view[name]["color"], frame + i)
        Image.fromarray(frame + 99).save(path)
        with self.assertRaises(ValueError):
            recorded_view(branch)

    def test_unsealed_or_legacy_log_is_never_a_checkpoint(self):
        (self.root / "policy-events.jsonl").write_text("{}\n")
        with self.assertRaisesRegex(ValueError, "已封存"):
            listing(self.root)

    def test_no_pickle_or_arbitrary_paths(self):
        archive = Archive(self.root)
        with self.assertRaises(ValueError):
            archive.pack(np.array([object()], dtype=object))
        for data in [["bytes", "../run.json"], ["eval", "x"], ["array", "|O", [2], "x"]]:
            with self.assertRaises(ValueError):
                archive.unpack(data)

    def test_unconfirmed_exhausted_or_inconsistent_budget(self):
        import time

        bill = Budget(Limits(), time.monotonic(), actions=2, programs=3, actions_confirmed=2)
        original = bill.snapshot()
        for bad in (
            {"actions_unconfirmed": 1},
            {"seconds_remaining": 0},
            {"seconds_remaining": float("nan")},
            {"programs_used": 0},
            {"actions_remaining": 9999},
        ):
            with self.assertRaises(ValueError):
                Budget(Limits(), time.monotonic()).resume_before_program({**original, **bad}, 3)
        with self.assertRaises(ValueError):
            bill.resume_before_program(original, 3)


class SingleArmOperationTests(unittest.TestCase):
    """用 CPU 桌面环境和真实套接字核验单臂操作、回执和快照。"""

    def setUp(self):
        from roz.envs.tabletop import Tabletop
        from roz.runtime.session import Runtime

        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "run"
        self.runtime = Runtime(
            self.root, Tabletop(2, 32), Limits(32, 6, 91, 5), failure_checkpoints=True
        )
        self.runtime.records.artifact("private/provenance.json", {"seed": 2, "backend": "tabletop"})

    def run_policy(self, operations):
        from roz.benchmarks.libero.policy import session_policy
        from roz.runtime.transport import make_server, start_thread

        server = make_server(self.runtime)
        start_thread(server)
        try:
            policy = session_policy(self.root)

            def send(cmd, **payload):
                response, record = policy.handle("robot", dict(command=cmd, payload=payload))
                self.assertNotIn("snapshot", json.dumps(record))
                return response["success"], record

            with recording(self.root, policy.spec, None, 90) as policy.handler.save:
                self.assertTrue(send("observe")[0])
                operations(send)
                self.assertTrue(send("finish")[0])
        finally:
            server.shutdown()
            server.server_close()
            self.runtime.finish("test")

    def test_recover_before_each_call_and_replace_without_refund(self):
        from types import SimpleNamespace
        from roz.runtime.checkpoint.branch import replay
        from roz.runtime.policy.replay import replay as check_program

        def act(send):
            self.assertTrue(send("tool", op="step", action=[0, 0, 0, -1], repeat=2)[0])
            ok, result = send(
                "execute",
                code="a=call({'op':'step','action':[0,0,0,-1]})\nresult=call({'op':'step','action':[0,0,-0.01,-1]})",
            )
            self.assertTrue(ok, result)
            self.assertEqual(result["calls"], 2)
            self.assertEqual(result["result"]["after"]["env_step"], 4)

        self.run_policy(act)
        self.assertEqual(self.runtime.programs, 1)
        self.assertEqual(
            [(t["segment"], t["step"]) for t in listing(self.root)], [(2, 0), (3, 2), (4, 3)]
        )
        self.assertEqual(check_program(self.root, 3)["replayed"], 2)
        original = (self.root / "policy-events.jsonl").read_bytes()
        fix = self.root.parent / "fix.json"
        fix.write_text(json.dumps({"op": "step", "action": [0, 0, 0, 0], "repeat": 2}))
        for i, (number, request, used) in enumerate(((3, None, 1), (4, fix, 2))):
            report = replay(
                SimpleNamespace(
                    source=self.root,
                    segment=number,
                    request=request,
                    run=self.root.parent / f"debug{i}",
                    from_actions=False,
                )
            )
            self.assertTrue(report["success"], report)
            self.assertEqual(report["source_env_step"], 2 + i)
            self.assertEqual(report["executed"], used)
            self.assertEqual(report["operations_remaining"], interface_for("libero").limit - number)
            self.assertEqual(report["restored"]["programs_used"], i)
            self.assertLessEqual(report["seconds_remaining"], 90)
        self.assertEqual((self.root / "policy-events.jsonl").read_bytes(), original)

    def test_deny_partial_batch_program_escape_and_reserved_steps(self):
        def act(send):
            for command in ("context", "checkpoint", "restore", "compare_candidates"):
                self.assertFalse(send(command)[0])
            self.assertFalse(send("batch", calls=[{"op": "task_context"}, {"op": "step"}])[0])
            self.assertFalse(send("execute", segment={"code": "result=5"})[0])
            self.assertFalse(send("tool", op="step", action=[0, 0, 0, -1], repeat=28)[0])
            self.assertFalse(self.runtime.visual_execution)
            self.assertIsNone(self.runtime.active)
            self.assertEqual(self.runtime.actions, 0)
            self.assertTrue(send("tool", op="step", action=[0, 0, 0, -1], repeat=27)[0])
            self.assertEqual(self.runtime.actions_confirmed, 27)
            self.assertFalse(
                send("execute", code="result=call({'op':'step','action':[0,0,0,-1]})")[0]
            )
            self.assertEqual(self.runtime.actions, 27)
            self.assertFalse(self.runtime.visual_execution)

        self.run_policy(act)
