# Explicit legacy oracle regression; default boundary tests are in test_access.py.
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from roz.eval.batch import run
from roz.eval.evidence import load_plan, verify_results
from roz.eval.plan import freeze, scene_key, split_check, verify_plan
from roz.eval.report import aggregate
from roz.records.store import atomic_json
from roz.runtime.access import AccessPolicy


class EvaluationTests(unittest.TestCase):
    def test_explicit_resume_runs_only_unstarted_cases_and_keeps_failed_attempt(self):
        self.policy.write_text(
            "import sys\nif sys.argv[sys.argv.index('--case-json')+1].endswith('/a/case.json'):\n    raise RuntimeError('declared first-case failure')\n"
        )
        self.spec["cases"].append({"id": "b", "backend": "tabletop", "seed": 102})
        self.seal()
        path = self.root / "eval/plan.json"
        partial = run(path, max_cases=1)
        self.assertEqual(partial["executed_cases"], 1)
        self.assertIsNone(partial["success_rate"])
        self.assertEqual(partial["cases"][0]["execution_status"], "policy_error")
        summary = subprocess.check_output(
            [sys.executable, "-m", "roz", "evaluate", "report", "--plan", str(path), "--summary"],
            text=True,
        )
        self.assertIn("封存覆盖 1/2", summary)
        self.assertIn("全计划成功率 暂不可用（封存未齐）", summary)
        self.assertIn("b\tnot_run\tNOT_CHECKED\t否", summary)
        first = (path.parent / "cases/a/seal.json").read_bytes()
        complete = run(path, resume=True)
        self.assertEqual(complete["executed_cases"], 2)
        self.assertEqual(complete["cases"][0]["execution_status"], "policy_error")
        self.assertEqual((path.parent / "cases/a/seal.json").read_bytes(), first)
        self.assertEqual(complete["success_rate"], 0.0)

    def test_quota_deferral_creates_no_case_attempt_and_resume_checks_again(self):
        self.spec["quota_policy"] = {
            "provider": "codex-cli",
            "minimum_primary_remaining": 30,
            "minimum_secondary_remaining": 10,
        }
        self.seal()
        path = self.root / "eval/plan.json"
        with (
            patch("roz.eval.quota.admission", return_value={"admit": False, "reason": "waiting"}),
            patch("roz.eval.supervision.subprocess.Popen") as launch,
        ):
            partial = run(path)
            launch.assert_not_called()
        self.assertEqual(partial["executed_cases"], 0)
        self.assertFalse((path.parent / "cases/a").exists())
        state = json.loads((path.parent / "execution-state.json").read_text())
        self.assertEqual(state["status"], "waiting_for_quota")
        with patch("roz.eval.quota.admission", return_value={"admit": True}):
            complete = run(path, resume=True)
        self.assertEqual(complete["executed_cases"], 1)

    def test_concurrent_driver_and_unsealed_attempt_are_never_replayed(self):
        import fcntl

        self.seal()
        path = self.root / "eval/plan.json"
        with (path.parent / "execution.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaisesRegex(ValueError, "active"):
                run(path)
        (path.parent / "cases/a").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "unsealed"):
            run(path, resume=True)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "dev").mkdir()
        self.policy = self.root / "policy.py"
        self.policy.write_text(
            "import argparse; p=argparse.ArgumentParser(); p.add_argument('--run'); p.add_argument('--case-json'); a=p.parse_args()\n"
        )
        self.spec = {
            "name": "fixture",
            "development_roots": ["dev"],
            "cases": [{"id": "a", "backend": "tabletop", "seed": 101}],
            "information_access": {"privileged": True, "task_prior": True, "trusted_code": True},
            "limits": {"actions": 200, "reserve": 10, "seconds": 20, "programs": 4},
            "policy": {
                "file": "policy.py",
                "kind": "scripted_reference",
                "model_usage": "not_used",
            },
        }

    def tearDown(self):
        self.temp.cleanup()

    def seal(self, name="eval"):
        atomic_json(self.root / "spec.json", self.spec)
        return freeze(self.root / "spec.json", self.root / name)

    def test_controller_aliases_groups_and_missing_provenance_rejected(self):
        self.assertEqual(
            scene_key({"backend": "robosuite-lift", "seed": 1}),
            scene_key({"backend": "robosuite-lift-joint", "seed": 1}),
        )
        cases = [{"backend": "robosuite-lift-joint", "seed": 1, "source_group": "eval"}]
        ledger = [
            {
                "scene_key": scene_key({"backend": "robosuite-lift", "seed": 1}),
                "source_group": "dev",
            }
        ]
        with self.assertRaises(ValueError):
            split_check(cases, ledger, [])
        with self.assertRaises(ValueError):
            split_check(cases, [{"scene_key": "other", "source_group": "eval"}], [])
        with self.assertRaises(ValueError):
            split_check(cases, [], [{"source": {"metadata": {"backend": "robosuite-lift"}}}])
        with self.assertRaises(ValueError):
            split_check(
                cases, [], [{"source": {"metadata": {"backend": "robosuite-lift", "seed": 1}}}]
            )

    def test_declared_development_overlap_and_duplicate_cases(self):
        atomic_json(
            self.root / "dev/run.json", {"phase": "development", "backend": "tabletop", "seed": 101}
        )
        with self.assertRaisesRegex(ValueError, "leakage"):
            self.seal()
        (self.root / "dev/run.json").unlink()
        self.spec["cases"].append({**self.spec["cases"][0], "id": "b"})
        with self.assertRaisesRegex(ValueError, "duplicate scenario"):
            self.seal()

    def test_frozen_policy_and_runtime_drift_detection(self):
        plan = self.seal()
        path = self.root / "eval/plan.json"
        self.policy.write_text('raise RuntimeError("original changed")')
        self.assertEqual(verify_plan(path)["plan_id"], plan["plan_id"])
        with patch("roz.eval.plan.fingerprint", return_value={}):
            with self.assertRaisesRegex(ValueError, "drifted"):
                verify_plan(path)
        (path.parent / "policy/policy.py").write_text("pass")
        with self.assertRaisesRegex(ValueError, "policy file changed"):
            verify_plan(path)

    def test_new_development_overlap_is_rejected_after_freeze(self):
        self.seal()
        atomic_json(
            self.root / "dev/run.json", {"phase": "development", "backend": "tabletop", "seed": 101}
        )
        with self.assertRaisesRegex(ValueError, "leakage"):
            verify_plan(self.root / "eval/plan.json")

    def test_consumed_evaluation_feedback_is_development_without_rewriting_source(self):
        self.seal()
        previous = self.root / "eval/plan.json"
        run(previous)
        original = json.loads((previous.parent / "cases/a/run/run.json").read_text())
        self.spec["development_evaluations"] = ["eval/plan.json"]
        self.spec["cases"][0]["seed"] = 102
        next_plan = self.seal("next")
        ledger = next_plan["development_ledger"]
        self.assertEqual(len(ledger), 1)
        self.assertEqual(ledger[0]["source_kind"], "consumed evaluation feedback")
        self.assertEqual(ledger[0]["metadata"]["phase"], "evaluation")
        self.assertEqual(ledger[0]["report"]["task"]["status"], "FAIL")
        verify_plan(self.root / "next/plan.json")
        self.spec["cases"][0]["seed"] = 101
        with self.assertRaisesRegex(ValueError, "leakage"):
            self.seal("overlap")
        self.assertEqual(
            original, json.loads((previous.parent / "cases/a/run/run.json").read_text())
        )
        (previous.parent / "cases/a/run/state.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "integrity"):
            verify_plan(self.root / "next/plan.json")

    def test_consumed_partial_study_keeps_case_identity_when_unstarted_case_finishes(self):
        self.spec["cases"].append({"id": "b", "backend": "tabletop", "seed": 103})
        self.seal()
        previous = self.root / "eval/plan.json"
        partial = run(previous, max_cases=1)
        self.assertEqual(partial["executed_cases"], 1)
        self.spec["development_evaluations"] = ["eval/plan.json"]
        self.spec["cases"] = [{"id": "c", "backend": "tabletop", "seed": 102}]
        next_plan = self.seal("next")
        next_path = self.root / "next/plan.json"
        before = [(r["path"], r["sha256"]) for r in next_plan["development_ledger"]]
        verify_plan(next_path)
        # A partially initialized upstream run has no trustworthy seed yet.
        # Only immutable declared-case metadata may be used until sealing.
        pending = previous.parent / "cases/b/run"
        pending.mkdir(parents=True)
        atomic_json(pending / "run.json", {"backend": "tabletop"})
        verify_plan(next_path)
        (pending / "run.json").unlink()
        pending.rmdir()
        pending.parent.rmdir()
        completed = run(previous, resume=True)
        self.assertEqual(completed["executed_cases"], 2)
        verify_plan(next_path)
        from roz.eval.plan import development_ledger

        after = [
            (r["path"], r["sha256"]) for r in development_ledger([self.root / "dev"], [previous])
        ]
        self.assertEqual(before, after)
        # Growth is allowed, alteration of sealed evidence is still rejected.
        (previous.parent / "cases/b/run/state.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "integrity"):
            verify_plan(next_path)

    def test_host_checks_even_when_policy_reports_nothing(self):
        self.seal()
        path = self.root / "eval/plan.json"
        result = run(path)
        self.assertEqual(result["protocol_status"], "PASS")
        self.assertEqual(result["success_rate"], 0.0)
        self.assertEqual(result["cases"][0]["execution_status"], "completed")
        self.assertEqual(result["cases"][0]["task_status"], "FAIL")
        self.assertEqual(result["evaluation"]["reported_model_cost_usd_known_sum"], 0.0)
        with self.assertRaisesRegex(ValueError, "already started"):
            run(path)
        artifact = path.parent / "cases/a/run/state.json"
        artifact.write_text("{}")
        with self.assertRaisesRegex(ValueError, "integrity"):
            verify_results(path)

    def test_all_planned_cases_are_denominator_including_policy_failure(self):
        reference = Path(__file__).resolve().parents[1] / "examples/reference/tabletop_reference.py"
        # 两例都完成原生动作，第二例随后异常退出，保留宿主判定。
        self.policy.write_text(
            reference.read_text() + "\nimport sys\n"
            "with open(sys.argv[sys.argv.index('--case-json')+1]) as source:\n"
            "    if json.load(source)['id']=='b':\n"
            "        raise RuntimeError('intentional fixture failure')\n"
        )
        self.spec["cases"].append({"id": "b", "backend": "tabletop", "seed": 102})
        self.seal()
        path = self.root / "eval/plan.json"
        report = run(path)
        self.assertEqual(report["planned_cases"], 2)
        self.assertEqual(report["qualifying_successes"], 1)
        self.assertEqual(report["success_rate"], 0.5)
        self.assertEqual(report["cases"][1]["execution_status"], "policy_error")
        self.assertEqual(
            report["task_verdict_counts"], {"PASS": 2, "FAIL": 0, "UNKNOWN": 0, "NOT_CHECKED": 0}
        )
        summary = subprocess.check_output(
            [sys.executable, "-m", "roz", "evaluate", "report", "--plan", str(path), "--summary"],
            text=True,
        )
        self.assertIn("原生通过（已判定）2/2（100.0%）", summary)
        self.assertIn("全计划成功率 1/2（50.0%）", summary)
        self.assertIn("b\tpolicy_error\tPASS\t否", summary)
        # Nested segment artifacts are sealed as well as top-level receipts.
        nested = self.root / "eval/cases/a/run/artifacts/segments/001/result.json"
        nested.write_text("{}")
        with self.assertRaisesRegex(ValueError, "integrity"):
            verify_results(self.root / "eval/plan.json")

    def test_timeout_counts_as_failure_and_missing_cost_is_unknown(self):
        self.policy.write_text("import time;time.sleep(60)")
        self.spec["limits"]["seconds"] = 1.5
        self.spec["policy"]["model_usage"] = "unavailable"
        self.seal()
        report = run(self.root / "eval/plan.json")
        self.assertEqual(report["cases"][0]["execution_status"], "timeout")
        self.assertEqual(report["success_rate"], 0.0)
        self.assertFalse(report["evaluation"]["reported_model_cost_complete"])

    def test_missing_case_or_bad_plan_never_produces_valid_success_rate(self):
        self.seal()
        path = self.root / "eval/plan.json"
        plan, results = verify_results(path)
        self.assertIsNone(aggregate(plan, results)["success_rate"])
        broken = copy.deepcopy(plan)
        broken["cases"] = []
        atomic_json(path, broken)
        with self.assertRaisesRegex(ValueError, "checksum"):
            load_plan(path)

    def test_model_declaration_mismatch_invalidates_protocol(self):
        self.policy.write_text(
            "from roz.runtime.client import command\nimport sys\nrun=sys.argv[sys.argv.index('--run')+1]\ncommand(run,{'command':'model-call','call':{'call_id':'fake-test','provider':'fixture','model':'wrong-version','request':{},'response':'synthetic'}})\n"
        )
        self.spec["policy"].update(
            kind="external_coding_agent",
            model_usage="reported",
            model_versions={"fixture": "pinned-version"},
        )
        self.seal()
        report = run(self.root / "eval/plan.json")
        self.assertEqual(report["cases"][0]["execution_status"], "protocol_error")
        self.assertIsNone(report["success_rate"])

    def test_codex_model_must_match_frozen_declaration_before_creating_plan(self):
        self.spec["policy"].update(
            kind="external_coding_agent",
            model_usage="reported",
            model_versions={"codex-cli": "fixture-expected"},
        )
        inventory = {"public_model_config": {"model": "fixture-other"}, "launcher": "/fixture"}
        with patch("roz.agent.provider.launcher_fingerprint", return_value=inventory):
            with self.assertRaisesRegex(ValueError, "模型与 model_versions 声明不一致"):
                self.seal()
        self.assertFalse((self.root / "eval").exists())

    def test_codex_model_fingerprint_uses_frozen_profile_after_freeze(self):
        pinned = {"model": "fixture-expected", "model_reasoning_effort": "high"}
        self.spec["policy"].update(
            kind="external_coding_agent",
            model_usage="reported",
            model_versions={"codex-cli": pinned["model"]},
            codex_model_config=pinned,
        )

        def launcher(executable, *, model_config=None):
            return {"public_model_config": model_config, "launcher": executable}

        with patch("roz.agent.provider.launcher_fingerprint", side_effect=launcher) as read:
            plan = self.seal()
            self.assertEqual(plan["policy"]["codex_model_config"], pinned)
            self.assertEqual(verify_plan(self.root / "eval/plan.json"), plan)
        self.assertEqual(
            [call.kwargs["model_config"] for call in read.call_args_list], [pinned, pinned]
        )

    def test_experience_snapshot_tampering_is_rejected(self):
        from roz.contracts import Limits
        from roz.envs.tabletop import Tabletop
        from roz.memory.library import ExperienceStore
        from roz.runtime.session import Runtime

        r = Runtime(
            self.root / "dev/source",
            Tabletop(1, 100),
            Limits(100, 3, 30, 10),
            access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
        )
        r.meta["seed"] = 1
        r.records.artifact("run.json", r.meta)
        check = r.check({"kind": "task_success"}, "task")
        store = ExperienceStore(self.root / "source.sqlite3")
        store.add(
            r.records.root,
            {
                "summary": "fixture failure",
                "conditions": {},
                "evidence_events": [check["evidence_event"]],
            },
        )
        self.spec["experience_store"] = "source.sqlite3"
        plan = self.seal()
        self.assertEqual(len(plan["experience"]["cases"]), 1)
        path = self.root / "eval/plan.json"
        verify_plan(path)
        # Editing the source store after freeze does not change the copy.
        with store.connect() as db:
            db.execute("DELETE FROM cases")
        verify_plan(path)
        frozen = ExperienceStore(path.parent / "experience.sqlite3")
        with frozen.connect() as db:
            db.execute("DELETE FROM cases")
        with self.assertRaisesRegex(ValueError, "experience store changed"):
            verify_plan(path)
