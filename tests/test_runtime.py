# Explicit legacy oracle regression; default boundary tests are in test_access.py.
import json
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from roz.contracts import Limits, Verdict
from roz.envs.tabletop import Tabletop
from roz.runtime.access import AccessPolicy
from roz.runtime.budget import Budget, BudgetExceeded
from roz.runtime.client import command
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server, start_thread


class RuntimeTests(unittest.TestCase):
    def test_replanning_preserves_only_the_unchanged_prefix(self):
        original = [
            {"id": "open", "goal": "open drawer"},
            {"id": "put", "goal": "place cup"},
            {"id": "close", "goal": "close drawer"},
        ]
        self.r.set_plan(original)
        for stage in self.r.plan:
            stage["status"] = "PASS"
        self.r.set_plan([{**stage, "title": "只改展示标题"} for stage in original])
        self.assertEqual(self.r.plan[0]["title"], "只改展示标题")
        self.assertTrue(all(stage["status"] == "PASS" for stage in self.r.plan))
        revised = [original[0], {"id": "put", "goal": "reobserve and place cup"}, original[2]]
        self.r.set_plan(revised)
        self.assertEqual(
            [stage["status"] for stage in self.r.plan], ["PASS", "NOT_CHECKED", "NOT_CHECKED"]
        )

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "run"
        self.r = Runtime(
            self.root,
            Tabletop(1, 100),
            Limits(100, 3, 30, 10),
            access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_budget_debits_actual_steps_and_rejects_whole_motion(self):
        self.r.step([0, 0, 0, -1], repeat=89)
        with self.assertRaises(BudgetExceeded):
            self.r.step([0, 0, 0, -1], repeat=2)
        self.assertEqual(self.r.actions, 89)
        self.assertEqual(self.r.backend.state["steps"], 89)

    def test_restore_preserves_cost_and_failure_experience(self):
        original = self.r.backend.snapshot()
        self.r.set_plan([{"id": "lift", "goal": "lift cube"}])
        checkpoint = self.r.checkpoint()["checkpoint"]
        self.r.step([0.01, 0, 0, -1], repeat=5)
        self.r.usage.start_program()
        self.r.usage.start_program()
        self.r.memory["failures"].append({"evidence": "failed branch"})
        result = self.r.restore(checkpoint, "approach was too far from object")
        self.assertEqual(self.r.backend.snapshot(), original)
        self.assertEqual((self.r.actions, self.r.programs), (5, 2))
        self.assertEqual(result["consistency"], "PASS")
        self.assertEqual(len(self.r.memory["failures"]), 2)
        self.assertEqual(self.r.task.status, Verdict.NOT_CHECKED)

    def test_restore_failure_blocks_future_motion(self):
        checkpoint = self.r.checkpoint()["checkpoint"]
        restore = self.r.backend.restore

        def broken(state):
            restore(state)
            self.r.backend.state["controller"][0] = 20

        self.r.backend.restore = broken
        with self.assertRaises(RuntimeError):
            self.r.restore(checkpoint, "test bad controller")
        self.assertFalse(self.r.healthy)
        with self.assertRaises(RuntimeError):
            self.r.step([0, 0, 0, -1])

    def test_evaluation_prohibits_rollback(self):
        checkpoint = self.r.checkpoint()["checkpoint"]
        self.r.meta["phase"] = "evaluation"
        with self.assertRaises(ValueError):
            self.r.restore(checkpoint, "retry")

    def test_unsupported_predicate_is_unknown(self):
        self.assertEqual(self.r.check({"kind": "unknown"})["status"], "UNKNOWN")
        with self.assertRaises(ValueError):
            self.r.check({"kind": "eef_at", "position": [0, 0, 0.3]}, "task")

    def test_motion_invalidates_task_result_and_facts(self):
        self.r.check({"kind": "task_success"}, "task")
        self.r.memory["facts"]["cube"] = "old measurement"
        self.r.step([0, 0, 0, -1])
        self.assertEqual(self.r.task.status, Verdict.NOT_CHECKED)
        self.assertEqual(self.r.memory["facts"], {})

    def test_deadline_and_wrap_up(self):
        self.r.usage.started -= 24
        self.assertTrue(self.r.budget()["wrap_up"])
        self.r.usage.started -= 7
        with self.assertRaises(BudgetExceeded):
            self.r.step([0, 0, 0, -1])

    def test_long_program_budget(self):
        self.assertEqual(Limits().programs, 16)
        for size in (17, 64, 128):
            self.assertEqual(Limits(programs=size).programs, size)
        usage = Budget(Limits(programs=128), time.monotonic())
        for number in range(1, 129):
            self.assertEqual(usage.start_program(), number)
        self.assertEqual(usage.snapshot()["programs_remaining"], 0)
        with self.assertRaises(BudgetExceeded):
            usage.start_program()

    def test_invalid_limits(self):
        for kw in (
            {"programs": 0},
            {"programs": 129},
            {"seconds": float("nan")},
            {"reserve": 1000},
            {"actions": True},
        ):
            with self.assertRaises(ValueError):
                Limits(**kw)


class HostTests(unittest.TestCase):
    def test_failed_new_stage_cannot_borrow_previous_trajectory_success(self):
        self.r.motion.last_execution = {
            "status": "PASS",
            "reason": "previous stage reached",
            "scene_revision": self.r.scene_revision,
            "branch": self.r.branch,
        }
        result = self.segment(
            "raise RuntimeError('IK unknown before any motion')",
            preconditions=[{"kind": "trajectory_complete"}],
            postconditions=[{"kind": "trajectory_complete"}],
        )
        self.assertEqual(result["program"]["status"], "FAIL")
        self.assertEqual(result["subtask"]["status"], "NOT_CHECKED")
        self.assertEqual(self.r.actions, 0)

    def test_replay_links_gate_measurements_to_accepted_and_rejected_submissions(self):
        from roz.records.execution import execution_trace
        from roz.records.store import read_events

        self.segment(preconditions=[{"kind": "unimplemented"}])
        self.segment(preconditions=[])
        runs = execution_trace(read_events(self.r.records.root / "events.jsonl")[0])["submissions"]
        rejected, admitted = runs
        self.assertEqual(rejected["status"], "rejected")
        (gate,) = rejected["preconditions"]["checks"]
        self.assertEqual(gate["predicate"]["kind"], "unimplemented")
        self.assertEqual(gate["result"]["status"], "UNKNOWN")
        self.assertNotIn("program", rejected)
        self.assertEqual(admitted["preconditions"]["state"], "undeclared")
        self.assertEqual(admitted["postconditions"]["state"], "recorded")

    def test_stop_bypasses_active_command_and_allows_explicit_next_program(self):
        import threading

        original = self.r.backend.step

        def slow(action):
            time.sleep(0.015)
            return original(action)

        self.r.backend.step = slow
        results = []
        thread = threading.Thread(
            target=lambda: results.append(self.segment("step([0,0,0,-1],repeat=100)"))
        )
        thread.start()
        deadline = time.monotonic() + 3
        while self.r.actions < 2 and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertGreaterEqual(self.r.actions, 2)
        before = time.monotonic()
        receipt = command(self.root, {"command": "stop", "reason": "test cooperative action stop"})
        self.assertLess(time.monotonic() - before, 0.5)
        self.assertEqual(receipt["status"], "PASS")
        thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(results[0]["program"]["status"], "FAIL")
        used = self.r.actions
        self.assertLess(used, 100)
        time.sleep(0.05)
        self.assertEqual(self.r.actions, used)
        self.assertTrue(self.r.healthy)
        following = self.segment("step([0,0,0,-1])")
        self.assertEqual(following["program"]["status"], "PASS")
        self.assertEqual(self.r.actions, used + 1)

    def test_idle_stop_does_not_poison_next_submission(self):
        receipt = command(self.root, {"command": "stop"})
        self.assertFalse(receipt["program_active"])
        self.assertEqual(self.segment()["program"]["status"], "PASS")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "run"
        self.r = Runtime(
            self.root,
            Tabletop(1, 200),
            Limits(200, 3, 10, 10),
            access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
        )
        self.server = make_server(self.r)
        start_thread(self.server)
        command(self.root, {"command": "plan", "stages": [{"id": "lift", "goal": "lift cube"}]})

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def segment(self, code="result=True", **extra):
        return command(
            self.root,
            {
                "command": "execute",
                "segment": {
                    "id": "lift",
                    "code": code,
                    "preconditions": [],
                    "postconditions": [{"kind": "task_success"}],
                    "estimated_actions": 0,
                    "timeout_s": 2,
                    **extra,
                },
            },
        )

    def test_python_success_is_not_physical_success(self):
        result = self.segment()
        self.assertEqual(result["program"]["status"], "PASS")
        self.assertEqual(result["subtask"]["status"], "FAIL")
        self.assertEqual(self.r.task.status, Verdict.NOT_CHECKED)

    def test_false_precondition_rejects_without_charging_program(self):
        result = self.segment(preconditions=[{"kind": "grasped"}])
        self.assertEqual(result["program"]["status"], "NOT_CHECKED")
        self.assertEqual(self.r.programs, 0)

    def test_unknown_precondition_rejects(self):
        result = self.segment(preconditions=[{"kind": "unimplemented"}])
        self.assertEqual(result["program"]["status"], "NOT_CHECKED")

    def test_unchecked_postcondition_cannot_pass_a_stage(self):
        result = self.segment(postconditions=[{"kind": "measurement_valid"}])
        self.assertEqual(result["program"]["status"], "PASS")
        self.assertEqual(result["subtask"]["status"], "NOT_CHECKED")

    def test_exception_is_recorded(self):
        result = self.segment("raise RuntimeError('test failure')")
        self.assertEqual(result["program"]["status"], "FAIL")
        self.assertIn("test failure", (self.root / "artifacts/segments/001/stderr.txt").read_text())

    def test_infinite_program_is_killed_and_run_remains_usable(self):
        started = time.monotonic()
        result = self.segment("while True: pass", timeout_s=0.2)
        self.assertLess(time.monotonic() - started, 2)
        self.assertEqual(result["program"]["reason"], "program deadline exceeded")
        next_result = self.segment("result=observe()['observation']['steps']")
        self.assertEqual(next_result["program"]["status"], "PASS")

    def test_program_cap_and_nonfinite_timeout(self):
        with self.assertRaises((ValueError, RuntimeError)):
            self.segment(timeout_s=float("inf"))
        for _ in range(3):
            self.segment()
        with self.assertRaises(RuntimeError):
            self.segment()
        self.assertEqual(self.r.programs, 3)

    def test_token_and_credentials_not_public(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(self.server.base_url + "/artifacts/host.json")
        self.assertEqual(ctx.exception.code, 404)
        req = urllib.request.Request(self.server.base_url + "/command", data=b"{}")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code, 403)
        self.assertEqual((self.root / "host.json").stat().st_mode & 0o777, 0o600)

    def test_json_artifact_download_is_raw_json_not_double_encoded(self):
        with urllib.request.urlopen(self.server.base_url + "/artifacts/run.json") as response:
            value = json.load(response)
        self.assertEqual(value["run_id"], self.r.meta["run_id"])

    def test_actions_recorded_and_source_preserved(self):
        self.segment("step([0,0,0,-1], repeat=3)")
        self.assertEqual(self.r.actions, 3)
        events = [json.loads(l) for l in (self.root / "events.jsonl").read_text().splitlines()]
        action = next(e for e in events if e["kind"] == "action")
        self.assertEqual(action["actual_steps"], 3)
        self.assertTrue((self.root / "artifacts/segments/001/program.py").exists())


if __name__ == "__main__":
    unittest.main()
