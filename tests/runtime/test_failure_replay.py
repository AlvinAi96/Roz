import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from roz.envs import create_backend
from roz.records.store import read_events
from roz.runtime.client import Client
from roz.runtime.ipc import SessionServer
from roz.runtime.segments.replay import replay
from roz.runtime.checkpoint.evidence import references, restore_evidence
from roz.runtime.checkpoint.archive import Archive
from roz.runtime.session import Runtime
from roz.tools.verification.common.visual_progress import relative_motion


class FailureReplayTests(unittest.TestCase):
    def test_recovery_uses_only_measured_geometry_from_before_the_segment(self):
        import numpy as np
        from roz.tools.planning.single.approach import read_current_region

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)

        def session(name):
            r = Runtime(Path(tmp.name) / name, create_backend("tabletop", 1, 100))
            self.addCleanup(r.backend.close)
            self.addCleanup(r.finish)
            return r

        src = session("source")
        calibration = dict(
            width=32,
            height=32,
            intrinsics=[[200, 0, 16], [0, 200, 16], [0, 0, 1]],
            T_base_from_camera=np.eye(4).tolist(),
            world_rotation=np.eye(3).tolist(),
            world_position=[0, 0, 1],
            camera_convention="mujoco_opengl",
            image_origin="top_left",
        )
        rgb = np.zeros((32, 32, 3), dtype=np.uint8)
        rgb[8:24, 10:22] = 110
        src.backend.capture_rgbd = lambda camera: (
            rgb,
            np.full((32, 32), 0.5),
            calibration,
            0.0,
        )
        view = src.sensing.capture()["capture_id"]
        measured = src.sensing.measure_region(view, [9, 7, 23, 25], [16, 16])
        ref = measured["evidence_event"]
        _, points = read_current_region(src, ref)
        candidate = src.measurements.save(
            src.sensing.captures[view], rgb[:, :, 0] > 0, 0.9, "visible", "patch", 1
        )
        saved = Archive(src.records.root).pack(references(src))
        start = src.event("test_boundary")
        future = src.sensing.capture()["capture_id"]
        events, _ = read_events(src.records.root / "events.jsonl")
        dst = session("replay")
        restore_evidence(dst, src.records.root, events, start, saved)
        self.assertIn(view, dst.sensing.captures)
        self.assertNotIn(future, dst.sensing.captures)
        np.testing.assert_equal(read_current_region(dst, ref)[1], points)
        self.assertEqual(dst.measurements.for_planning(candidate["candidate_id"]), candidate)
        dst.scene_revision += 1
        with self.assertRaises(ValueError):
            read_current_region(dst, ref)
        with self.assertRaises(ValueError):
            dst.measurements.for_planning(candidate["candidate_id"])
        (src.records.root / measured["artifacts"]["points_world"]).write_bytes(b"modified")
        with self.assertRaises(ValueError):
            restore_evidence(session("invalid"), src.records.root, events, start, saved)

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
            budget = result["budget_before"]
            self.assertEqual((budget["actions_used"], budget["programs_used"]), (2, 2))
            before = [e["budget"] for e in events if e["kind"] == "segment_started"][-1]
            self.assertLessEqual(budget["seconds_remaining"], before["seconds_remaining"])
            self.assertEqual(budget["actions_remaining"], before["actions_remaining"])
            self.assertEqual(budget["programs_remaining"], before["programs_remaining"] + 1)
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
