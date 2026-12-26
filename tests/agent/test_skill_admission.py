"""用真实冻结与封存流程覆盖入库。测试只用轻量协议环境。"""

import json
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent

import yaml

from roz.envs.tabletop import Tabletop
from roz.eval.batch import run
from roz.eval.plan import freeze, verify_plan
from roz.memory.admission import admit
from roz.memory.library import ExperienceStore
from roz.memory.skills import SkillLibrary
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime


class SkillAdmissionTests(unittest.TestCase):
    def test_text_is_retrieved_by_same_local_adapter_before_admission(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            dev = Runtime(root / "development/observed", Tabletop(8, 100))
            dev.meta["seed"] = 8
            dev.records.artifact("run.json", dev.meta)
            evidence = dev.check({"kind": "eef_at", "position": [0, 0, 0], "tolerance": 0.001})
            dev.finish()
            store = ExperienceStore(root / "experience.sqlite3")
            entry = store.add(
                dev.records.root,
                {
                    "summary": "闭爪后抬升",
                    "approach": "先下降并闭爪，再抬升",
                    "evidence_events": [evidence["evidence_event"]],
                },
            )
            # 本地适配器只测试文本交付与检索证据，不启动生成模型。
            (root / "adapter.py").write_text(
                dedent(r"""
                import argparse
                from roz.runtime.client import command

                parser = argparse.ArgumentParser()
                parser.add_argument("--run", required=True)
                parser.add_argument("--case-json", required=True)
                run = parser.parse_args().run
                found = command(run, {"command": "tool", "name": "search_experience",
                                      "arguments": {"query": "抬升"}})
                approach = (found["matches"] or [{}])[0].get("approach")
                approved = found["verified_skills"]["matches"]
                command(run, {"command": "plan", "stages": [{"id": "lift", "goal": "检查抬升"}]})
                code = "result = step([0,0,0,-1])\n"
                if approach == "先下降并闭爪，再抬升" or (
                    approved and "先下降并闭爪，再抬升" in approved[0]["body"]
                ):
                    code = "step([0,0,-.028,-1],10)\nstep([0,0,0,1])\nresult=step([0,0,.03,1],4)\n"
                command(run, {"command": "execute", "segment": {
                    "id": "lift", "code": code, "estimated_actions": 15, "timeout_s": 5,
                    "preconditions": [], "postconditions": [
                        {"kind": "eef_at", "position": [0,0,0.1], "tolerance": 0.2},
                    ],
                }})
                """)
            )
            common = dict(
                cases=[dict(id="seed-9", backend="tabletop", seed=9)],
                development_roots=["development"],
                information_access={"task_prior": True},
                skill_admission=dict(min_rate=1, min_gain=1, max_actions=30),
                policy=dict(
                    kind="external_coding_agent",
                    file="adapter.py",
                    model_usage="unavailable",
                    model_versions={"offline-fixture": "1"},
                ),
            )
            for label, changes in (
                ("baseline", {}),
                ("candidate", {"experience_store": store.path.name}),
            ):
                config = root / f"{label}.json"
                config.write_text(json.dumps({**common, **changes}))
                freeze(config, root / label)
            for label in ("baseline", "candidate"):
                run(root / label / "plan.json")
            config = root / "admit.yaml"
            config.write_text(
                yaml.safe_dump(
                    {
                        "name": "lift-text",
                        "version": "1.0.0",
                        "summary": "闭爪后抬升的文字经验",
                        "conditions": {"backend": "tabletop"},
                        "baseline": "baseline/plan.json",
                        "candidate": "candidate/plan.json",
                        "experience_id": entry["id"],
                        "library": "skills",
                    },
                    allow_unicode=True,
                )
            )
            receipt = admit(config)
            self.assertEqual(receipt["validation"]["baseline_successes"], 0)
            self.assertEqual(receipt["validation"]["candidate_successes"], 1)
            self.assertEqual(receipt["registered"]["id"], "lift-text@1.0.0")
            text_eval = root / "text-eval.json"
            text_eval.write_text(
                json.dumps(
                    {
                        **common,
                        "cases": [{"id": "held-out-10", "backend": "tabletop", "seed": 10}],
                        "development_evaluations": ["baseline/plan.json", "candidate/plan.json"],
                        "skill_library": "skills",
                        "skill_versions": ["lift-text@1.0.0"],
                    }
                )
            )
            freeze(text_eval, root / "text-eval")
            result = run(root / "text-eval/plan.json")
            events = root / "text-eval/cases/held-out-10/run/events.jsonl"
            observed = next(
                row
                for row in map(json.loads, events.read_text().splitlines())
                if row["kind"] == "experience_retrieved"
            )
            self.assertEqual(observed["result"]["matches"], [])
            self.assertEqual(
                observed["result"]["verified_skills"]["matches"][0]["id"], "lift-text@1.0.0"
            )
            self.assertEqual(result["qualifying_successes"], 1)

    def test_paired_evidence_and_opt_in_retrieval(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            dev = Runtime(root / "development/observed", Tabletop(8, 100))
            dev.meta["seed"] = 8
            dev.records.artifact("run.json", dev.meta)
            dev.finish()
            base = root / "baseline.py"
            base.write_text("result = step([0,0,0,-1])\n")
            proposed = root / "candidate.py"
            proposed.write_text(
                "step([0,0,-.028,-1],10)\nstep([0,0,0,1])\nresult = step([0,0,.03,1],4)\n"
            )
            common = dict(
                cases=[dict(id=f"seed-{seed}", backend="tabletop", seed=seed) for seed in (9, 10)],
                development_roots=["development"],
                skill_admission=dict(min_rate=1, min_gain=0.5, max_actions=30),
            )
            for script in (base, proposed):
                state = root / (script.stem + ".yaml")
                state.write_text(
                    yaml.safe_dump(
                        {
                            **common,
                            "policy": dict(
                                kind="restricted_program", file=script.name, model_usage="not_used"
                            ),
                        }
                    )
                )
                freeze(state, root / script.stem)
            baseline = root / "baseline/plan.json"
            candidate = root / "candidate/plan.json"
            cfg = root / "admit.yaml"
            cfg.write_text(
                yaml.safe_dump(
                    dict(
                        name="fixed-lift",
                        version="1.0.0",
                        summary="轻量环境中的闭爪和抬升",
                        conditions={"backend": "tabletop"},
                        baseline=str(baseline),
                        candidate=str(candidate),
                        library="skills",
                    ),
                    allow_unicode=True,
                )
            )
            run(baseline)
            run(candidate, max_cases=1)
            with self.assertRaisesRegex(ValueError, "未结束"):
                admit(cfg)
            run(candidate, resume=True)
            result = admit(cfg)
            self.assertEqual(result["validation"]["candidate_successes"], 2)
            self.assertEqual(result["validation"]["baseline_successes"], 0)
            self.assertEqual(result["registered"]["id"], "fixed-lift@1.0.0")
            self.assertEqual(admit(cfg), result)

            with self.assertRaisesRegex(ValueError, "先验"):
                Runtime(root / "denied", Tabletop(3, 100), skill_library=root / "skills")
            opted_in = Runtime(
                root / "retrieve",
                Tabletop(3, 100),
                access=AccessPolicy(task_prior=True),
                skill_library=root / "skills",
            )
            reply = opted_in.tool("search_experience", dict(query="抬升"))
            verified = reply["verified_skills"]["matches"]
            self.assertEqual(verified[0]["body"], proposed.read_text())

            consumer = root / "consumer.py"
            consumer.write_text(
                'reply = search_experience("抬升")\n'
                'items = reply["verified_skills"]["matches"]\n'
                'assert_true(len(items) == 1 and items[0]["id"] == "fixed-lift@1.0.0")\n'
                'result = items[0]["body"]\n'
            )
            evaluation = root / "consumer.json"
            spec = {
                "cases": [{"id": "held-out-11", "backend": "tabletop", "seed": 11}],
                "development_roots": ["development"],
                "development_evaluations": ["baseline/plan.json", "candidate/plan.json"],
                "information_access": {"task_prior": True},
                "skill_library": "skills",
                "skill_versions": ["fixed-lift@1.0.0"],
                "policy": {
                    "kind": "restricted_program",
                    "file": "consumer.py",
                    "model_usage": "not_used",
                },
            }
            evaluation.write_text(json.dumps({**spec, "information_access": {}}))
            with self.assertRaisesRegex(ValueError, "任务先验"):
                freeze(evaluation, root / "consumer")
            evaluation.write_text(
                json.dumps(
                    {**spec, "cases": [{"id": "reused-9", "backend": "tabletop", "seed": 9}]}
                )
            )
            with self.assertRaisesRegex(ValueError, "leakage"):
                freeze(evaluation, root / "consumer")
            evaluation.write_text(json.dumps(spec))
            fixed = freeze(evaluation, root / "consumer")
            self.assertEqual(set(fixed["frozen_skills"]["entries"]), {"fixed-lift@1.0.0"})
            registered = root / "skills/fixed-lift/1.0.0/program.py"
            registered.write_text("# changed")
            self.assertEqual(
                SkillLibrary(root / "skills").search("抬升", {"backend": "tabletop"})["matches"], []
            )

            frozen_plan = root / "consumer/plan.json"
            run(frozen_plan)
            executed = root / "consumer/cases/held-out-11"
            self.assertEqual(
                json.loads((executed / "result.json").read_text())["execution_status"], "completed"
            )
            output = json.loads((executed / "run/artifacts/segments/001/stdout.txt").read_text())
            self.assertEqual(output["result"], proposed.read_text())
            frozen_program = root / "consumer/frozen_skills/fixed-lift/1.0.0/program.py"
            frozen_program.write_text("# changed snapshot")
            with self.assertRaisesRegex(ValueError, "摘要"):
                verify_plan(frozen_plan)

            seal = candidate.parent / "cases/seed-9/seal.json"
            broken = json.loads(seal.read_text())
            broken["result_hash"] = "0" * 64
            seal.write_text(json.dumps(broken))
            with self.assertRaisesRegex(ValueError, "integrity"):
                admit(cfg)
