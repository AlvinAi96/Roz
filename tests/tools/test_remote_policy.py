import json
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from roz.envs.tabletop import Tabletop
from roz.records.store import atomic_json, digest
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime
from roz.tools.action.single.learned import binding, load
from roz.tools.action.single.remote_policy import ROLE


class UnconfiguredPolicyTests(unittest.TestCase):
    def test_missing_policy_is_unknown_without_actions(self):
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


class RemotePolicyTests(unittest.TestCase):
    plan_request = {"command": "plan", "stages": [{"id": "reach", "goal": "fixture reach"}]}
    execute_request = {
        "command": "execute",
        "segment": {
            "id": "reach",
            "code": "result=execute_learned_policy('fixture-remote','reach',[.02,0,.3],max_steps=2)",
            "preconditions": [],
            "postconditions": [{"kind": "eef_at", "position": [0.02, 0, 0.3], "tolerance": 0.006}],
            "estimated_actions": 2,
            "timeout_s": 5,
        },
    }

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.requests = []
        self.mode = "good"
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                owner.requests.append(request)
                if owner.mode == "timeout":
                    time.sleep(0.15)
                actions = [[0.02, 0, 0, -1.0]]
                if owner.mode == "bounds":
                    actions = [[9.0, 0, 0, -1.0]]
                if owner.mode == "overlong":
                    actions = actions * 3
                value = {
                    "actions": actions,
                    "done": True,
                    "model": "fixture-action-provider",
                    "model_sha256": "1" * 64,
                }
                if owner.mode == "wrong_model":
                    value["model"] = "wrong"
                if owner.mode == "hidden_extra":
                    value["objects"] = "MUST_NOT_BE_FORWARDED"
                body = json.dumps(value).encode()
                self.send_response(200)
                self.end_headers()
                try:
                    self.wfile.write(body)
                except BrokenPipeError:
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def manifest(self, **changes):
        dim, controller, bounds = binding(["tabletop"])
        value = {
            "schema": 1,
            "kind": "http_action_policy",
            "id": "fixture-remote",
            "backends": ["tabletop"],
            "controller": controller,
            "action_dim": dim,
            "action_bounds": bounds,
            "error_bounds_m": None,
            "instruction_role": ROLE,
            "training": {
                "method": "external_provider",
                "source": "test-only deterministic HTTP fixture, not a VLA model",
                "scope": "transport validation only; no policy-performance or learned-weight claim",
                "wall_s": None,
            },
            "endpoint": f"http://127.0.0.1:{self.server.server_port}/v1/act",
            "timeout_s": 1.0,
            "max_chunk": 2,
            "observation_profile": "proprio",
            "declared_model": "fixture-action-provider",
            "model_sha256": "1" * 64,
            "task_prior": False,
            "privileged_inputs": False,
            "camera": "agentview",
            **changes,
        }
        value["content_sha256"] = digest(value)
        path = self.root / ("policy-" + str(len(list(self.root.glob("*.json")))) + ".json")
        atomic_json(path, value)
        return path

    def test_declared_local_provider_executes_real_bounded_actions_without_scene_truth(self):
        r = Runtime(self.root / "run", Tabletop(1, 100), learned_paths=[self.manifest()])
        result = r.tool(
            "execute_learned_policy",
            {
                "policy_id": "fixture-remote",
                "instruction": "reach supplied point",
                "goal": [0.02, 0, 0.3],
                "max_steps": 2,
            },
        )
        self.assertEqual(result["status"], "PASS", result)
        self.assertEqual(result["actual_steps"], 1)
        self.assertEqual(r.actions, 1)
        self.assertEqual(r.actions_confirmed, 1)
        self.assertNotIn("cube", self.requests[0]["observation"])
        self.assertNotIn("attached", self.requests[0]["observation"])
        self.assertEqual(r.accounting.summary()["reported_calls"], 1)
        self.assertIsNone(r.accounting.summary()["reported_cost_usd"])

    def test_invalid_chunks_and_model_versions_do_not_actuate(self):
        for index, mode in enumerate(
            ("bounds", "overlong", "wrong_model", "hidden_extra", "timeout")
        ):
            self.mode = mode
            r = Runtime(
                self.root / ("run-" + str(index)),
                Tabletop(1, 100),
                learned_paths=[self.manifest(timeout_s=0.03)],
            )
            result = r.tool(
                "execute_learned_policy",
                {
                    "policy_id": "fixture-remote",
                    "instruction": "bounded call",
                    "goal": [0.02, 0, 0.3],
                    "max_steps": 2,
                },
            )
            self.assertEqual(result["status"], "UNKNOWN", result)
            self.assertEqual(r.actions, 0)
            self.assertEqual(r.learning.rejected, 1)
            self.assertNotIn("MUST_NOT_BE_FORWARDED", (r.records.root / "events.jsonl").read_text())

    def test_prior_privilege_endpoint_and_sensor_contracts_are_explicit(self):
        for changes in ({"task_prior": True}, {"privileged_inputs": True}):
            with self.assertRaises(ValueError):
                Runtime(
                    self.root / ("rejected-" + str(len(list(self.root.iterdir())))),
                    Tabletop(1, 100),
                    learned_paths=[self.manifest(**changes)],
                )
        with self.assertRaises(ValueError):
            load(self.manifest(endpoint="http://example.com/v1/act"))
        with self.assertRaises(ValueError):
            load(self.manifest(endpoint="http://user:password@127.0.0.1/v1/act"))
        r = Runtime(
            self.root / "rgb-only",
            Tabletop(1, 100),
            access=AccessPolicy(sensors="rgb"),
            learned_paths=[self.manifest(observation_profile="rgbd")],
        )
        self.assertEqual(
            r.tool(
                "execute_learned_policy",
                {"policy_id": "fixture-remote", "instruction": "inspect", "max_steps": 2},
            )["status"],
            "UNKNOWN",
        )
        self.assertEqual(self.requests, [])

    def test_unsupported_manifest_rejected_before_dispatch(self):
        with self.assertRaisesRegex(ValueError, "http_action_policy"):
            load(self.manifest(kind="linear_cartesian_delta"))
        self.assertEqual(self.requests, [])

    def test_program_records_provider_identity_and_checks_registered_manifest(self):
        from roz.runtime.client import command
        from roz.runtime.transport import make_server, start_thread

        root = self.root / "run"
        runtime = Runtime(
            root,
            Tabletop(1, 100),
            learned_paths=[self.manifest()],
            access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
        )
        server = make_server(runtime)
        start_thread(server)
        try:
            command(root, self.plan_request)
            result = command(root, self.execute_request)
            self.assertEqual(result["program"]["status"], "PASS", result)
            self.assertEqual(result["subtask"]["status"], "PASS", result)
            self.assertEqual(runtime.task.status, "NOT_CHECKED")
            events = [json.loads(line) for line in (root / "events.jsonl").read_text().splitlines()]
            policy = next(e for e in events if e["kind"] == "learned_policy_finished")
            self.assertEqual(policy["result"]["model_sha256"], "1" * 64)
            self.assertEqual(policy["result"]["actual_steps"], 1)
            artifact = runtime.meta["learned_policies"][0]["artifact"]
            (root / artifact).write_text("{}")
            with self.assertRaisesRegex(ValueError, "artifact changed"):
                runtime.learning.verify()
        finally:
            server.shutdown()
            server.server_close()

    def freeze_provider(self, body, usage):
        from roz.eval.plan import freeze

        manifest = self.manifest()
        policy = self.root / "adapter.py"
        policy.write_text(
            "import sys\n"
            "from pathlib import Path\n"
            "from roz.runtime.client import command\n"
            "root = Path(sys.argv[sys.argv.index('--run')+1])\n" + body
        )
        (self.root / "dev").mkdir()
        spec = {
            "development_roots": ["dev"],
            "cases": [{"id": "a", "backend": "tabletop", "seed": 101}],
            "policy": {"kind": "scripted_reference", "model_usage": usage, "file": policy.name},
            "learned_policies": [manifest.name],
            "limits": {"actions": 100, "reserve": 10, "seconds": 20},
        }
        atomic_json(self.root / "spec.json", spec)
        frozen = freeze(self.root / "spec.json", self.root / "eval")
        self.assertEqual(frozen["learned_policies"][0]["id"], "fixture-remote")
        manifest.unlink()
        return self.root / "eval/plan.json", frozen

    def test_frozen_model_identity_and_trial_registration(self):
        from roz.eval.batch import run
        from roz.eval.plan import verify_plan

        path, frozen = self.freeze_provider(
            f"command(root, {self.plan_request!r})\ncommand(root, {self.execute_request!r})\n",
            "reported",
        )
        verify_plan(path)
        report = run(path)
        self.assertEqual(report["cases"][0]["execution_status"], "completed")
        self.assertEqual(report["cases"][0]["task_status"], "FAIL")
        cost = report["cases"][0]["report"]
        self.assertEqual(cost["learned_policy"]["inferences"], 1)
        self.assertEqual(cost["model"]["reported_calls"], 1)
        (path.parent / frozen["learned_policies"][0]["path"]).write_text("{}")
        with self.assertRaisesRegex(ValueError, "learned policy changed"):
            verify_plan(path)

    def test_trial_rejects_changed_registered_manifest_even_without_inference(self):
        from roz.eval.batch import run

        path, _ = self.freeze_provider(
            "(root / 'artifacts/learned_policies/fixture-remote.json').write_text('{}')\n",
            "not_used",
        )
        report = run(path)
        self.assertEqual(report["cases"][0]["execution_status"], "protocol_error")
        self.assertIsNone(report["success_rate"])


if __name__ == "__main__":
    unittest.main()
