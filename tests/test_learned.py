# Explicit legacy oracle regression; default boundary tests are in test_access.py.
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from roz.contracts import Limits
from roz.envs.tabletop import Tabletop
from roz.memory.library import EvidenceError, collect_case
from roz.records.store import atomic_json, digest
from roz.runtime.access import AccessPolicy
from roz.runtime.budget import BudgetExceeded
from roz.runtime.session import Runtime
from roz.tools.action.single.learned import fit, load


class UnconfiguredPolicyTests(unittest.TestCase):
    def test_missing_policy_is_unknown_without_actions_or_numeric_import(self):
        with tempfile.TemporaryDirectory() as temp:
            r = Runtime(
                Path(temp) / "run",
                Tabletop(1, 100),
                access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
            )
            result = r.tool(
                "execute_learned_policy",
                {"policy_id": "missing", "instruction": "reach", "goal": [0, 0, 0.32]},
            )
            self.assertEqual(result["status"], "UNKNOWN")
            self.assertEqual(r.actions, 0)
            self.assertEqual(r.meta["learned_policies"], [])


@unittest.skipUnless(
    importlib.util.find_spec("numpy"), "optional learned-controller numeric dependency"
)
class LearnedPolicyTests(unittest.TestCase):
    def setUp(self):
        import numpy as np

        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        rng = np.random.default_rng(71)
        rows = []
        for _ in range(100):
            error = rng.uniform(-0.025, 0.025, 3).tolist()
            grip = float(rng.choice([-1, 1]))
            rows.append(
                {
                    "error_xyz": error,
                    "gripper": grip,
                    "action": [value * 0.8 for value in error] + [grip],
                }
            )
        self.dataset = self.root / "teacher.json"
        atomic_json(
            self.dataset,
            {"source": "synthetic scripted teacher; not robot demonstrations", "examples": rows},
        )
        self.model_path = self.root / "policy.json"
        self.model = fit(self.dataset, self.model_path, "fixture-reach", ["tabletop"])
        self.r = Runtime(
            self.root / "run",
            Tabletop(1, 100),
            Limits(100, 4, 30, 10),
            learned_paths=[self.model_path],
            access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
        )

    def tearDown(self):
        self.temp.cleanup()

    def run_policy(self, **kwargs):
        return self.r.tool(
            "execute_learned_policy",
            {
                "policy_id": "fixture-reach",
                "instruction": "reach the structured goal",
                "goal": [0.015, -0.012, 0.31],
                "max_steps": 20,
                **kwargs,
            },
        )

    def test_fit_and_closed_loop_reach_are_separate_from_task_success(self):
        result = self.run_policy()
        self.assertEqual(result["status"], "PASS", result)
        self.assertGreater(result["actual_steps"], 0)
        self.assertEqual(result["actual_steps"], self.r.actions_confirmed)
        self.assertLess(self.model["training"]["training_rmse"], 1e-12)
        self.assertEqual(self.model["training"]["rank"], 5)
        self.assertEqual(self.r.task.status, "NOT_CHECKED")
        self.assertEqual(result["stop_check"]["status"], "PASS")
        self.assertIn("no language understanding", result["instruction_role"])
        events = [
            json.loads(line)
            for line in (self.r.records.root / "events.jsonl").read_text().splitlines()
        ]
        actions = {e["id"] for e in events if e["kind"] == "action"}
        self.assertTrue(
            actions.issubset({ref["evidence_event"] for ref in result["source_evidence"]})
        )
        self.assertEqual(
            sum(e["kind"] == "learned_policy_inference" for e in events), result["actual_steps"]
        )

    def test_outside_training_domain_rejects_without_actuation(self):
        result = self.run_policy(goal=[0.1, 0, 0.3])
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertIn("training domain", result["reason"])
        self.assertEqual(self.r.actions, 0)

    def test_caps_reserve_and_unknown_policy_do_not_dispatch(self):
        with self.assertRaises(BudgetExceeded):
            self.run_policy(max_steps=95)
        self.assertEqual(self.r.actions, 0)
        self.assertEqual(self.run_policy(policy_id="not-configured")["status"], "UNKNOWN")
        for kwargs in ({"gripper": True}, {"max_steps": True}, {"tolerance": float("nan")}):
            with self.assertRaises(ValueError):
                self.run_policy(**kwargs)

    def test_file_copy_survives_source_removal_and_detects_registered_tampering(self):
        self.model_path.unlink()
        self.r.meta["learned_policies"][0]["error_bounds_m"][1][0] = 1.0
        self.assertEqual(self.run_policy(goal=[0.1, 0, 0.3])["status"], "UNKNOWN")
        self.assertEqual(self.r.actions, 0)
        self.assertEqual(self.run_policy()["status"], "PASS")
        path = self.r.records.root / "artifacts/learned_policies/fixture-reach.json"
        path.write_text("{}")
        before = self.r.actions
        with self.assertRaisesRegex(ValueError, "artifact changed"):
            self.run_policy()
        self.assertEqual(self.r.actions, before)

    def test_unsafe_finite_output_is_rejected_instead_of_saturated(self):
        unsafe = json.loads(self.model_path.read_text())
        unsafe["id"] = "unsafe"
        unsafe["weights"][0][0] = 1000.0
        unsafe["content_sha256"] = digest(
            {k: v for k, v in unsafe.items() if k != "content_sha256"}
        )
        path = self.root / "unsafe.json"
        atomic_json(path, unsafe)
        runtime = Runtime(
            self.root / "unsafe-run",
            Tabletop(1, 100),
            learned_paths=[path],
            access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
        )
        result = runtime.tool(
            "execute_learned_policy",
            {"policy_id": "unsafe", "instruction": "fixture", "goal": [0.01, 0, 0.3]},
        )
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(runtime.actions, 0)
        self.assertIn("action bounds", result["reason"])

    def test_rank_deficiency_checksum_and_controller_contracts_reject(self):
        with self.assertRaises(ValueError):
            fit(self.dataset, self.root / "joint.json", "wrong", ["robosuite-lift-joint"])
        with self.assertRaises(ValueError):
            fit(self.dataset, self.root / "mix.json", "wrong", ["tabletop", "robosuite-lift"])
        flat = json.loads(self.dataset.read_text())
        for row in flat["examples"]:
            row["gripper"] = -1.0
        path = self.root / "flat.json"
        atomic_json(path, flat)
        with self.assertRaisesRegex(ValueError, "rank deficient"):
            fit(path, self.root / "flat-model.json", "flat", ["tabletop"])
        self.model_path.write_text("{}")
        with self.assertRaises(ValueError):
            load(self.model_path)

    def test_generated_program_uses_registered_model_and_exports_weight_evidence(self):
        from roz.runtime.client import command
        from roz.runtime.transport import make_server, start_thread

        root = self.r.records.root
        server = make_server(self.r)
        start_thread(server)
        try:
            command(
                root,
                {"command": "plan", "stages": [{"id": "reach", "goal": "learned fixture reach"}]},
            )
            result = command(
                root,
                {
                    "command": "execute",
                    "segment": {
                        "id": "reach",
                        "code": "result=execute_learned_policy('fixture-reach','reach',[.015,-.012,.31],max_steps=20)",
                        "preconditions": [],
                        "postconditions": [
                            {
                                "kind": "eef_at",
                                "position": [0.015, -0.012, 0.31],
                                "tolerance": 0.006,
                            }
                        ],
                        "estimated_actions": 20,
                        "timeout_s": 5,
                    },
                },
            )
            self.assertEqual(result["program"]["status"], "PASS", result)
            self.assertEqual(result["subtask"]["status"], "PASS", result)
            self.assertEqual(self.r.task.status, "NOT_CHECKED")
            events = [json.loads(line) for line in (root / "events.jsonl").read_text().splitlines()]
            policy = next(e for e in events if e["kind"] == "learned_policy_finished")
            draft = {
                "summary": "fixture learned goal reach",
                "conditions": {},
                "evidence_events": [policy["id"]],
            }
            case = collect_case(root, draft)
            self.assertIn("artifacts/learned_policies/fixture-reach.json", case["files"])
            self.assertEqual(case["selected_task_status"], "NOT_CHECKED")
            (root / "artifacts/learned_policies/fixture-reach.json").write_text("{}")
            with self.assertRaises(EvidenceError):
                collect_case(root, draft)
        finally:
            server.shutdown()
            server.server_close()

    def test_frozen_model_identity_and_trial_registration(self):
        from roz.eval.batch import run
        from roz.eval.plan import freeze, verify_plan

        policy = self.root / "adapter.py"
        policy.write_text(
            "import sys;from roz.runtime.client import command\nr=sys.argv[sys.argv.index('--run')+1]\ncommand(r,{'command':'plan','stages':[{'id':'reach','goal':'fixture reach'}]})\ncommand(r,{'command':'execute','segment':{'id':'reach','code':\"result=execute_learned_policy('fixture-reach','reach',[.015,-.012,.31],max_steps=20)\",'estimated_actions':20,'timeout_s':5,'preconditions':[],'postconditions':[{'kind':'eef_at','position':[.015,-.012,.31],'tolerance':.006}]}})\n"
        )
        (self.root / "dev").mkdir()
        spec = {
            "development_roots": ["dev"],
            "cases": [{"id": "a", "backend": "tabletop", "seed": 101}],
            "policy": {
                "kind": "scripted_reference",
                "model_usage": "not_used",
                "file": "adapter.py",
            },
            "learned_policies": ["policy.json"],
            "limits": {"actions": 100, "reserve": 10, "seconds": 20},
        }
        atomic_json(self.root / "spec.json", spec)
        frozen = freeze(self.root / "spec.json", self.root / "eval")
        self.assertEqual(frozen["policy"]["entry"], "policy/adapter.py")
        self.assertEqual(frozen["learned_policies"][0]["id"], "fixture-reach")
        self.model_path.unlink()
        path = self.root / "eval/plan.json"
        verify_plan(path)
        report = run(path)
        self.assertEqual(report["cases"][0]["execution_status"], "completed")
        self.assertEqual(report["cases"][0]["task_status"], "FAIL")
        self.assertGreater(report["cases"][0]["report"]["learned_policy"]["inferences"], 0)
        (path.parent / frozen["learned_policies"][0]["path"]).write_text("{}")
        with self.assertRaisesRegex(ValueError, "learned policy changed"):
            verify_plan(path)

    def test_trial_rejects_changed_registered_weight_copy_even_without_inference(self):
        from roz.eval.batch import run
        from roz.eval.plan import freeze

        policy = self.root / "mutating.py"
        policy.write_text(
            "import sys;from pathlib import Path\nr=Path(sys.argv[sys.argv.index('--run')+1])\n(r/'artifacts/learned_policies/fixture-reach.json').write_text('{}')\n"
        )
        (self.root / "empty-dev").mkdir()
        spec = {
            "development_roots": ["empty-dev"],
            "cases": [{"id": "a", "backend": "tabletop", "seed": 101}],
            "policy": {
                "kind": "scripted_reference",
                "model_usage": "not_used",
                "file": "mutating.py",
            },
            "learned_policies": ["policy.json"],
            "limits": {"seconds": 20},
        }
        atomic_json(self.root / "mutating-spec.json", spec)
        freeze(self.root / "mutating-spec.json", self.root / "invalid-eval")
        report = run(self.root / "invalid-eval/plan.json")
        self.assertEqual(report["cases"][0]["execution_status"], "protocol_error")
        self.assertIsNone(report["success_rate"])

    def test_one_sided_training_does_not_authorize_opposite_direction_extrapolation(self):
        data = json.loads(self.dataset.read_text())
        for row in data["examples"]:
            row["error_xyz"][0] = abs(row["error_xyz"][0]) + 0.001
            row["action"][0] = 0.8 * row["error_xyz"][0]
        source = self.root / "one-sided.json"
        atomic_json(source, data)
        path = self.root / "one-sided-model.json"
        fit(source, path, "one-sided", ["tabletop"])
        runtime = Runtime(
            self.root / "one-sided-run",
            Tabletop(1, 100),
            learned_paths=[path],
            access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
        )
        result = runtime.tool(
            "execute_learned_policy",
            {
                "policy_id": "one-sided",
                "instruction": "opposite direction",
                "goal": [-0.01, 0, 0.3],
                "max_steps": 20,
            },
        )
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertIn("training domain", result["reason"])
        self.assertEqual(runtime.actions, 0)
