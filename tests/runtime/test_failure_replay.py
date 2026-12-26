import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from roz.envs import create_backend
from roz.records.store import read_events
from roz.runtime.client import Client
from roz.runtime.ipc import SessionServer
from roz.runtime.segments.replay import replay
from roz.runtime.session import Runtime
from roz.tools.verification.common.visual_progress import relative_motion


class FailureReplayTests(unittest.TestCase):
    def test_only_failed_program_has_private_snapshot_and_is_replayed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "source"
            runtime = Runtime(root, create_backend("tabletop", 1, 100), failure_checkpoints=True)
            runtime.records.artifact("private/provenance.json", {"seed": 1, "backend": "tabletop"})
            server = SessionServer(runtime, stop_host=lambda: None, standalone=False)
            runtime.session_path = server.path
            check = {"kind": "eef_at", "position": [2, 2, 2]}
            try:
                runtime.set_plan([{"id": "test", "goal": "confirm checkpoint isolation"}])
                client = Client(server.path)
                base = dict(
                    id="test", estimated_actions=1, timeout_s=10, code="result = step([0,0,0,-1])"
                )
                start = runtime.backend.observe()["eef"]
                passed = client.call(
                    "execute",
                    segment={
                        **base,
                        "preconditions": [{**check, "role": "diagnostic"}],
                        "postconditions": [{"kind": "eef_at", "position": start}],
                    },
                )
                self.assertEqual(passed["subtask"]["status"], "PASS")
                diagnostic = client.call(
                    "execute",
                    segment={
                        **base,
                        "preconditions": [],
                        "postconditions": [{**check, "role": "diagnostic"}],
                    },
                )
                self.assertEqual(diagnostic["subtask"]["status"], "NOT_CHECKED")
                failed = client.call(
                    "execute",
                    segment={
                        **base,
                        "preconditions": [],
                        "postconditions": [check],
                    },
                )
                self.assertEqual(failed["subtask"]["status"], "FAIL")
            finally:
                server.close()
                runtime.finish()
                runtime.backend.close()
            self.assertEqual(
                [f.name for f in (root / "private").glob("failure-*.json")], ["failure-003.json"]
            )
            events = read_events(root / "events.jsonl")[0]
            self.assertEqual(sum(e["kind"] == "failure_checkpoint_capture" for e in events), 3)
            result = replay(
                SimpleNamespace(
                    run=str(Path(tmp) / "debug"),
                    source=str(root),
                    segment=3,
                    request=None,
                    from_actions=False,
                    sam3_socket=None,
                    pyroki_socket=None,
                )
            )
            self.assertEqual(result["prefix_actions"], 0)
            self.assertEqual(result["source_env_step"], 2)
            self.assertEqual(result["result"]["subtask"]["status"], "FAIL")

    def test_visible_movement_uses_reference_and_marks_missing_evidence_unknown(self):
        def row(revision, capture, x):
            return dict(
                status="PASS",
                branch="main",
                scene_revision=revision,
                capture_id=capture,
                surface={"median_world": [x, 0, 0]},
            )

        sensing = SimpleNamespace(
            measurements={
                1: row(1, "a", 0),
                2: row(1, "a", 0.2),
                3: row(2, "b", 0.1),
                4: row(2, "b", 0.27),
            },
            captures={key: {"metadata": {"camera": "agentview"}} for key in ("a", "b")},
        )
        runtime = SimpleNamespace(sensing=sensing, branch="main", scene_revision=2)
        predicate = dict(object_before=1, reference_before=2, object_after=3, reference_after=4)
        result = relative_motion(runtime, predicate)
        self.assertEqual(result.status, "PASS")
        self.assertAlmostEqual(result.evidence["displacement_m"], 0.03)
        sensing.measurements.pop(4)
        self.assertEqual(relative_motion(runtime, predicate).status, "UNKNOWN")
