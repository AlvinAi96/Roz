# Explicit legacy oracle regression; default boundary tests are in test_access.py.
import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from roz.contracts import Limits
from roz.envs.tabletop import Tabletop
from roz.memory.library import EvidenceError, ExperienceStore, collect_case
from roz.runtime.access import AccessPolicy
from roz.runtime.client import command
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server, start_thread


class ExperienceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "library.sqlite3"
        self.r = Runtime(
            self.root / "source",
            Tabletop(1, 100),
            Limits(100, 5, 60, 10),
            experience_path=self.db,
            access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
        )
        self.server = make_server(self.r)
        start_thread(self.server)
        command(
            self.r.records.root,
            {"command": "plan", "stages": [{"id": "grasp", "goal": "verify a cube grasp"}]},
        )
        self.failure = command(
            self.r.records.root,
            {
                "command": "execute",
                "segment": {
                    "id": "grasp",
                    "estimated_actions": 0,
                    "timeout_s": 5,
                    "preconditions": [],
                    "postconditions": [{"kind": "grasped"}],
                    "code": "result = True",
                },
            },
        )
        self.final = command(self.r.records.root, {"command": "check"})
        events = self.events()
        self.segment = next(e["id"] for e in events if e["kind"] == "segment_finished")
        self.draft = {
            "summary": "empty grasp needs fresh observation before retry",
            "conditions": {"stage": "grasp", "object": "cube"},
            "evidence_events": [self.segment, self.final["evidence_event"]],
            "approach": "observe and remeasure before changing grasp pose",
            "possible_cause": "possible stale target; hypothesis not causally established",
        }

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def events(self):
        return [
            json.loads(line)
            for line in (self.r.records.root / "events.jsonl").read_text().splitlines()
        ]

    def add(self, draft=None):
        return self.r.experiences.store.add(self.r.records.root, draft or self.draft)

    def target(self, name="target", phase="development", backend=None):
        return Runtime(
            self.root / name,
            backend or Tabletop(9, 100),
            Limits(100, 5, 60, 10),
            phase=phase,
            experience_path=self.db,
            access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
        )

    def test_outcomes_come_from_host_not_agent_summary(self):
        saved = self.add(
            {
                **self.draft,
                "summary": "task succeeded (incorrect agent interpretation)",
                "selected_task_status": "PASS",
            }
        )
        doc = self.r.experiences.store.get(saved["id"])
        self.assertEqual(doc["selected_task_status"], "FAIL")
        self.assertIn(
            {"scope": "program", "status": "PASS"},
            [{k: o[k] for k in ("scope", "status")} for o in doc["outcomes"]],
        )
        self.assertIn(
            {"scope": "subtask", "status": "FAIL"},
            [{k: o[k] for k in ("scope", "status")} for o in doc["outcomes"]],
        )
        self.assertIn("interpretation", doc["content_kind"])
        self.assertIn("artifacts/segments/001/program.py", doc["files"])
        # Omitting the final task-check event must not invent a task verdict.
        partial = self.add({**self.draft, "evidence_events": [self.segment]})
        partial_doc = self.r.experiences.store.get(partial["id"])
        self.assertEqual(partial_doc["selected_task_status"], "NOT_CHECKED")
        self.assertIsNone(partial_doc["selected_task_check"])

    def test_duplicate_cases_and_parallel_writers_are_idempotent(self):
        first = self.add()
        second = self.add(
            {**self.draft, "evidence_events": list(reversed(self.draft["evidence_events"]))}
        )
        self.assertEqual(first["id"], second["id"])
        with ThreadPoolExecutor(max_workers=4) as executor:
            values = list(executor.map(lambda _: self.add(), range(4)))
        self.assertTrue(all(v["id"] == first["id"] for v in values))
        docs, rejected = self.r.experiences.store.documents()
        self.assertEqual((len(docs), len(rejected)), (1, 0))

    def test_evidence_survives_original_artifact_removal(self):
        saved = self.add()
        (self.r.records.root / "artifacts/segments/001/program.py").unlink()
        doc = self.r.experiences.store.get(saved["id"])
        self.assertEqual(doc["selected_task_status"], "FAIL")
        target = self.target()
        result = target.tool(
            "search_experience",
            {"query": "empty grasp", "context": {"stage": "grasp", "object": "cube"}},
        )
        self.assertEqual(result["matches"][0]["id"], saved["id"])
        detached = target.records.root / result["matches"][0]["artifact"]
        self.assertTrue(detached.is_file())
        self.assertEqual(
            (detached.parent / "files/artifacts/segments/001/program.py").read_text(),
            "result = True",
        )

    def test_condition_and_backend_filtering_do_not_silently_generalize(self):
        self.add()
        target = self.target()
        self.assertEqual(target.tool("search_experience", {"query": "empty grasp"})["matches"], [])
        context = {"stage": "grasp", "object": "cube"}
        self.assertEqual(
            len(
                target.tool("search_experience", {"query": "empty grasp", "context": context})[
                    "matches"
                ]
            ),
            1,
        )
        self.assertEqual(
            target.tool(
                "search_experience",
                {"query": "empty grasp", "context": {**context, "object": "cup"}},
            )["matches"],
            [],
        )
        backend = Tabletop(1, 100)
        backend.name = "different-body-fixture"
        other = self.target("other", backend=backend)
        self.assertEqual(
            other.tool("search_experience", {"query": "empty grasp", "context": context})[
                "matches"
            ],
            [],
        )
        with self.assertRaises(ValueError):
            target.tool(
                "search_experience", {"query": "empty grasp", "context": {"backend": "other"}}
            )

    def test_chinese_query_can_retrieve_conditional_lesson(self):
        saved = self.add({**self.draft, "summary": "空抓后需要重新观察杯沿并测量位置"})
        result = self.target().tool(
            "search_experience",
            {"query": "空抓 杯沿", "context": {"stage": "grasp", "object": "cube"}},
        )
        self.assertEqual(result["matches"][0]["id"], saved["id"])

    def test_corrupt_library_evidence_is_rejected(self):
        saved = self.add()
        path = (
            self.r.experiences.store.blobs / saved["id"] / "files/artifacts/segments/001/program.py"
        )
        path.write_text("tampered source")
        result = self.target().tool(
            "search_experience",
            {"query": "empty grasp", "context": {"stage": "grasp", "object": "cube"}},
        )
        self.assertEqual(result["matches"], [])
        self.assertEqual(result["rejected"][0]["id"], saved["id"])
        with self.assertRaises(EvidenceError):
            self.r.experiences.store.get(saved["id"])

    def test_sql_document_edit_cannot_bypass_checksum(self):
        saved = self.add()
        with self.r.experiences.store.connect() as db:
            raw = db.execute("SELECT document FROM cases WHERE id=?", (saved["id"],)).fetchone()[0]
            value = json.loads(raw)
            value["selected_task_status"] = "PASS"
            db.execute("UPDATE cases SET document=? WHERE id=?", (json.dumps(value), saved["id"]))
        docs, rejected = self.r.experiences.store.documents()
        self.assertEqual(docs, [])
        self.assertEqual(rejected[0]["id"], saved["id"])

    def test_evaluation_freezes_evidence_and_never_learns_from_itself(self):
        saved = self.add()
        evaluation = self.target("evaluation", phase="evaluation")
        new = self.add({**self.draft, "summary": "speciallatekeyword fresh correction"})
        context = {"stage": "grasp", "object": "cube"}
        self.assertEqual(
            evaluation.tool(
                "search_experience", {"query": "speciallatekeyword", "context": context}
            )["matches"],
            [],
        )
        self.assertEqual(
            len(
                self.target("after").tool(
                    "search_experience", {"query": "speciallatekeyword", "context": context}
                )["matches"]
            ),
            1,
        )
        # A later modification of the shared library cannot modify the frozen copy.
        (
            self.r.experiences.store.blobs / saved["id"] / "files/artifacts/segments/001/program.py"
        ).write_text("changed after snapshot")
        result = evaluation.tool("search_experience", {"query": "empty grasp", "context": context})
        self.assertEqual(result["matches"][0]["id"], saved["id"])
        self.assertEqual(result["mode"], "frozen")
        with self.assertRaises(ValueError):
            evaluation.tool("save_experience", self.draft)
        with self.assertRaises(ValueError):
            self.r.experiences.store.add(evaluation.records.root, self.draft)

    def test_frozen_manifest_tampering_is_detected(self):
        self.add()
        evaluation = self.target("evaluation", phase="evaluation")
        (evaluation.records.root / "experience_snapshot.json").write_text("{}")
        with self.assertRaises(EvidenceError):
            evaluation.tool(
                "search_experience",
                {"query": "empty grasp", "context": {"stage": "grasp", "object": "cube"}},
            )

    def test_retrieval_survives_branch_restore_but_facts_do_not_revive(self):
        self.add()
        target = self.target()
        observation = target.observe()
        target.tool(
            "remember",
            {
                "key": "old pose",
                "value": [0, 0, 0],
                "evidence_event": observation["evidence_event"],
            },
        )
        checkpoint = target.checkpoint()["checkpoint"]
        target.tool(
            "search_experience",
            {"query": "empty grasp", "context": {"stage": "grasp", "object": "cube"}},
        )
        target.step([0, 0, 0, -1])
        restored = target.restore(checkpoint, "keep the lesson but reacquire physical measurements")
        context = target.tool("task_context", {})
        self.assertEqual(len(context["experience_uses"]), 1)
        self.assertEqual(context["facts"], {})
        # 原观测已失效，恢复返回的观测必须来自新分支。
        latest = context["last_observation"]
        self.assertNotEqual(latest["event"], observation["evidence_event"])
        self.assertEqual(latest["event"], restored["observation_event"])
        self.assertEqual(latest["branch"], restored["branch"])
        self.assertTrue(latest["current"])
        self.assertEqual(target.actions, 1)

    def test_bad_source_and_fabricated_references_cannot_be_promoted(self):
        with self.assertRaises(EvidenceError):
            self.add({**self.draft, "evidence_events": [99999]})
        observation = self.r.observe()
        with self.assertRaises(EvidenceError):
            self.add({**self.draft, "evidence_events": [observation["evidence_event"]]})
        (self.r.records.root / "artifacts/segments/001/program.py").write_text(
            "changed after execution"
        )
        with self.assertRaises(EvidenceError):
            self.add()

    def test_artifact_escape_is_rejected_without_copying_credentials(self):
        evil = self.r.event("observation", frame="../../host.json")
        with self.assertRaises(EvidenceError):
            self.add({**self.draft, "evidence_events": [self.segment, evil["id"]]})

    def test_http_generated_code_can_retrieve_and_export_experience(self):
        self.add()
        result = command(
            self.r.records.root,
            {
                "command": "execute",
                "segment": {
                    "id": "grasp",
                    "estimated_actions": 0,
                    "timeout_s": 5,
                    "preconditions": [],
                    "postconditions": [{"kind": "eef_at", "position": [0, 0, 0.3]}],
                    "code": "c=task_context()\nfound=search_experience('empty grasp', {'stage':'grasp','object':'cube'})\nassert len(found['matches'])==1\nresult=save_experience('empty grasp source exported through worker', {'stage':'grasp'}, ["
                    + str(self.segment)
                    + "])",
                },
            },
        )
        self.assertEqual(result["program"]["status"], "PASS")
        self.assertEqual(result["subtask"]["status"], "PASS")
        context = command(self.r.records.root, {"command": "context"})
        self.assertEqual(context["recent_history"][-1]["program"]["status"], "PASS")
        self.assertEqual(context["recent_history"][-1]["evidence_event"], result["evidence_event"])
        self.assertNotIn("checks", context["recent_history"][-1]["subtask"])
        self.assertEqual(len(context["experience_uses"]), 1)


class EmptyExperienceTests(unittest.TestCase):
    def test_empty_evaluation_does_not_create_shared_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "missing.sqlite3"
            r = Runtime(
                root / "eval",
                Tabletop(1, 100),
                phase="evaluation",
                experience_path=db,
                access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
            )
            self.assertFalse(db.exists())
            self.assertEqual(r.tool("search_experience", {"query": "grasp"})["matches"], [])
