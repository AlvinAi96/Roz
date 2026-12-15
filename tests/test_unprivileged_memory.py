import json
import tempfile
import unittest
from pathlib import Path

from roz.envs.tabletop import Tabletop
from roz.memory.library import ExperienceStore
from roz.records.store import atomic_json
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime


class EmbodiedFixture(Tabletop):
    def __init__(self, name="fixture-a", robot="fixture-arm"):
        super().__init__(1, 100)
        self.name = name
        self.robot = robot

    def observe(self):
        return {
            **super().observe(),
            "robot": self.robot,
            "controller": "FIXTURE_DELTA",
            "gripper_model": "fixture-gripper",
        }


class UnprivilegedMemoryTests(unittest.TestCase):
    def source(self, root, store, privileged=False):
        r = Runtime(
            root,
            EmbodiedFixture(),
            instruction="first declared task",
            access=AccessPolicy(privileged=privileged, task_prior=True),
            experience_path=store,
        )
        atomic_json(
            r.records.root / "private/provenance.json", {"backend": r.backend.name, "seed": 17}
        )
        check = r.check({"kind": "eef_at", "position": [0, 0, 0.3]})
        saved = r.tool(
            "save_experience",
            {
                "summary": "Observe FK before issuing Cartesian position goals",
                "conditions": {},
                "evidence_events": [check["evidence_event"]],
                "scope": "robot_controller",
            },
        )
        return r, saved

    def test_generic_transfer_binds_hardware_and_hides_private_source_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = root / "library.sqlite3"
            source, saved = self.source(root / "CANARY_SCENE_SEED_17", store)
            document = ExperienceStore(store).get(saved["id"])
            self.assertEqual(document["source"]["metadata"]["seed"], 17)
            self.assertNotIn("seed", json.loads((source.records.root / "run.json").read_text()))
            target = Runtime(
                root / "target",
                EmbodiedFixture("fixture-b"),
                instruction="a different task",
                phase="evaluation",
                access=AccessPolicy(task_prior=True),
                experience_path=store,
            )
            result = target.tool("search_experience", {"query": "Observe FK Cartesian goals"})
            self.assertEqual(len(result["matches"]), 1)
            self.assertEqual(result["matches"][0]["applicability_scope"], "robot_controller")
            self.assertNotIn("CANARY_SCENE_SEED_17", json.dumps(result))
            self.assertNotIn("metadata", result["matches"][0]["source"])
            wrong = Runtime(
                root / "wrong-hardware",
                EmbodiedFixture("fixture-c", "other-arm"),
                access=AccessPolicy(task_prior=True),
                experience_path=store,
            )
            self.assertEqual(
                wrong.tool("search_experience", {"query": "Observe FK Cartesian goals"})["matches"],
                [],
            )
            with self.assertRaises(RuntimeError):
                target.tool(
                    "search_experience", {"query": "Observe FK", "context": {"robot": "other-arm"}}
                )

    def test_oracle_experience_is_filtered_and_default_never_opens_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = root / "library.sqlite3"
            _, safe = self.source(root / "safe", store)
            _, oracle = self.source(root / "oracle", store, privileged=True)
            target = Runtime(
                root / "target",
                EmbodiedFixture("fixture-b"),
                phase="evaluation",
                access=AccessPolicy(task_prior=True),
                experience_path=store,
            )
            found = target.tool("search_experience", {"query": "Observe FK Cartesian goals"})
            self.assertEqual([m["id"] for m in found["matches"]], [safe["id"]])
            self.assertNotIn(oracle["id"], json.dumps(found))
            default = Runtime(root / "default", EmbodiedFixture("fixture-b"), experience_path=store)
            self.assertEqual(
                default.tool("search_experience", {"query": "Observe FK Cartesian goals"})[
                    "matches"
                ],
                [],
            )
            self.assertEqual(default.meta["experience"]["mode"], "disabled")
