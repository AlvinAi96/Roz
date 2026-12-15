"""检查记录关联、封存和断电后的读取，不依赖外部模型。"""

import json
import tempfile
import unittest
from pathlib import Path

from roz.envs.tabletop import Tabletop
from roz.records.database import connection
from roz.records.store import read_events
from roz.records.terminal import terminal_summary
from roz.runtime.client import Client
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server


class RunRecordTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "run"
        self.runtime = Runtime(self.root, Tabletop(1, 100))
        self.path = self.root / "run.sqlite"

    def test_program_calls_and_branches(self):
        server = make_server(self.runtime)
        self.addCleanup(server.server_close)
        client = Client(self.runtime.session_path, timeout=5)
        checkpoint = client.call("checkpoint", label="分支起点")["checkpoint"]
        client.call("plan", stages=[{"id": "probe", "goal": "走一步"}])
        segment = {
            "id": "probe",
            "code": "step([0.01,0,0,-1])",
            "estimated_actions": 1,
            "preconditions": [],
            "postconditions": [{"kind": "not_declared"}],
        }
        client.call("execute", segment=segment, call_id="run-segment")
        branch = client.call("restore", checkpoint=checkpoint, reflection="验证分支来源")
        client.call("restore", checkpoint=checkpoint, reflection="再次从起点恢复")
        client.call("finish")
        self.assertFalse(terminal_summary(self.root, False)["available"])
        self.runtime.finish()
        self.assertEqual(terminal_summary(self.root, True)["status"], "FAIL")
        with connection(self.path, readonly=True) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(
                db.execute(
                    "SELECT parent,restored_from FROM branches WHERE id=?", (self.runtime.branch,)
                ).fetchone(),
                ("main", branch["branch"]),
            )
            row = db.execute("""SELECT s.directory,s.program_status,s.subtask_status,c.tool,c.status,e.env_step
                FROM events e JOIN segments s ON s.number=e.segment_no JOIN calls c ON c.call_id=e.call_id
                WHERE e.kind='action'""").fetchone()
            self.assertEqual(
                row, ("artifacts/segments/001", "PASS", "NOT_CHECKED", "step", "OK", 1)
            )
            self.assertTrue((self.root / row[0] / "program.py").is_file())
            self.assertEqual(
                db.execute("SELECT terminal_status,execution_status FROM run").fetchone(),
                ("FAIL", "completed"),
            )

    def test_unanswered_call_and_readonly_fallback(self):
        self.runtime.event("call_started", call_id="interrupted", tool="step")
        with connection(self.path, readonly=True) as db:
            self.assertEqual(db.execute("SELECT status FROM calls").fetchone()[0], "RESULT_UNKNOWN")
        export = self.root / "events.jsonl"
        events = read_events(export)[0]
        export.unlink()
        self.assertEqual(read_events(export), (events, True))
        self.assertFalse(export.exists())
        legacy = self.root / "old"
        legacy.mkdir()
        (legacy / "events.jsonl").write_text(json.dumps(events[0]) + "\n")
        self.assertEqual(read_events(legacy / "events.jsonl"), (events[:1], False))

    def test_cost_threshold_is_advisory_and_unknowns_stay_unknown(self):
        from roz.contracts import Limits
        from roz.records.accounting import load_run_report

        root = self.root.parent / "cost"
        runtime = Runtime(root, Tabletop(1, 100), Limits(cost_warning_usd=0.01))
        runtime.accounting.record("a", "test", "test", {}, response="ok")
        self.assertIsNone(runtime.context()["model_cost"]["reported_cost_usd"])
        for request in ("b", "b", "c"):
            receipt = runtime.accounting.record(
                request, "test", "test", {}, response="ok", cost_usd=0.012
            )
            self.assertTrue(receipt["cost_warning"])
        runtime.step([0, 0, 0, -1])
        runtime.finish()
        report = load_run_report(root)
        self.assertEqual(report["model"]["known_cost_usd_sum"], 0.024)
        self.assertTrue(report["model"]["warning"])
        self.assertIsNone(report["model"]["reported_cost_usd"])
        self.assertEqual(
            sum(event["kind"] == "cost_warning" for event in read_events(root / "events.jsonl")[0]),
            1,
        )

    def test_altered_export_cannot_replace_database(self):
        export = self.root / "events.jsonl"
        export.write_text(export.read_text().replace("run_started", "run_finished"))
        with self.assertRaises(ValueError):
            read_events(export)

    def test_check_links_same_frame_candidates_and_roles(self):
        for obs in ("before", "now"):
            self.runtime.event(
                "rgbd_capture",
                capture=dict(
                    obs_id=obs,
                    camera="front",
                    artifacts=dict(rgb=obs + ".png", calibration="calibration.json"),
                ),
            )
        samples = [
            dict(obs_id=obs, candidate_id=cid)
            for obs, cid in [("before", "a"), ("now", "b"), ("now", "c")]
        ]
        event = self.runtime.event(
            "place_check", result={"observations": samples, "status": "UNKNOWN"}
        )
        with connection(self.path, readonly=True) as db:
            rows = db.execute(
                "SELECT role,obs_id,candidate_id FROM check_observations WHERE event_id=? ORDER BY role",
                (event["id"],),
            ).fetchall()
            self.assertEqual(
                rows, [("after", "now", "b"), ("basket", "now", "c"), ("first", "before", "a")]
            )
