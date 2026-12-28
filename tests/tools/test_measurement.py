"""只验证候选、投影和证据的协议。固定掩码不代表 SAM 3 的识别效果。"""

import base64
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from roz.benchmarks.libero.policy import session_policy
from roz.envs.tabletop import Tabletop
from roz.runtime.access import AccessPolicy
from roz.runtime.client import Client
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server, start_thread
from roz.tools.perception.common.measurement import visible_points


class Sensor(Tabletop):
    def capture_rgbd(self, camera):
        pose = np.eye(4)
        pose[0, 3] = 0.1 if camera == "side" else 0
        calibration = {
            "width": 32,
            "height": 32,
            "intrinsics": [[20, 0, 16], [0, 20, 16], [0, 0, 1]],
            "T_base_from_camera": pose.tolist(),
            "world_rotation": np.eye(3).tolist(),
            "world_position": pose[:3, 3].tolist(),
            "camera_convention": "mujoco_opengl",
            "image_origin": "top_left",
        }
        rgb = np.zeros((32, 32, 3), dtype=np.uint8)
        rgb[:, :, 0] = np.arange(32)
        return rgb, np.ones((32, 32)), calibration, 0.0


class FixedMasks:
    def segment(self, rgb, target):
        masks = []
        if target == "blue cup":
            for col in (3, 19):
                mask = np.zeros(rgb.shape[:2], dtype=bool)
                mask[8:16, col : col + 8] = True
                masks.append((mask, 0.95))
        return masks, {"model": "fixture"}


class MeasurementTests(unittest.TestCase):
    def runtime(self, sensors="rgbd"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Runtime(
            Path(tmp.name) / "run",
            Sensor(1, 100),
            segmenter=FixedMasks(),
            access=AccessPolicy(sensors=sensors),
        )

    def test_multiple_candidates_reuse_and_expiry(self):
        session = self.runtime()
        obs = session.tool("observe", {})
        args = {"obs_id": obs["obs_id"], "target": "blue cup"}
        result = session.tool("measure", args)
        repeated = session.tool("measure", args)
        self.assertTrue(repeated["reused_measurement"])
        self.assertEqual(repeated["evidence_event"], result["evidence_event"])
        self.assertEqual(repeated["candidates"], result["candidates"])
        left, right = result["candidates"]
        self.assertNotEqual(left["candidate_id"], right["candidate_id"])
        self.assertLess(left["visible_reference"][0], right["visible_reference"][0])
        self.assertEqual(
            len(session.tool("measure", {**args, "target": "absent"})["candidates"]), 0
        )
        self.assertTrue((session.records.root / left["artifacts"]["points_base"]).is_file())
        self.assertEqual(session.actions, 0)
        saved = session.checkpoint()
        session.step([0, 0, 0, -1])
        self.assertEqual(session.tool("measure", args)["status"], "UNKNOWN")
        session.restore(saved["checkpoint"], "核对分支隔离")
        with self.assertRaises(ValueError):
            session.measurements.for_planning(left["candidate_id"])

    def test_same_frame_region_reuses_measurement_and_expires_after_motion(self):
        session = self.runtime()
        capture = session.tool("capture", {})
        args = {"capture_id": capture["capture_id"], "bbox_xyxy": [8, 8, 24, 24]}
        first = session.tool("measure_region", args)
        second = session.tool("measure_region", args)
        self.assertTrue(second["reused_measurement"])
        self.assertEqual(first["evidence_event"], second["evidence_event"])
        session.step([0, 0, 0, -1])
        self.assertEqual(session.tool("measure_region", args)["status"], "UNKNOWN")

    def test_identical_rgb_reuses_mask_and_measures_current_depth(self):
        session = self.runtime()
        first = session.tool("capture", {})["obs_id"]
        segmenter = session.measurements.segmenter
        with patch.object(segmenter, "segment", wraps=segmenter.segment) as segment:
            before = session.measurements.measure(first, "blue cup")
            session.step([0, 0, 0, -1])
            second = session.tool("capture", {})["obs_id"]
            session.sensing.captures[second]["depth"] *= 0.8
            after = session.measurements.measure(second, "blue cup")
            self.assertEqual(segment.call_count, 1)
        self.assertTrue(after["reused_segmentation"])
        self.assertEqual(after["candidates"][0]["obs_id"], second)
        self.assertAlmostEqual(after["candidates"][0]["visible_reference"][2], 0.8)
        self.assertNotEqual(before["evidence_event"], after["evidence_event"])
        self.assertEqual(session.measurements.measure(first, "blue cup")["status"], "UNKNOWN")

    def test_only_2d_without_depth(self):
        session = self.runtime("rgb")
        obs = session.observe()
        item = session.tool("measure", {"obs_id": obs["obs_id"], "target": "blue cup"})[
            "candidates"
        ][0]
        self.assertFalse(item["quality"]["usable_3d"])
        self.assertEqual(set(item["artifacts"]), {"mask"})
        proposal = session.tool("grasp_candidates", {"candidate_id": item["candidate_id"]})
        self.assertEqual(proposal["status"], "UNKNOWN")
        self.assertEqual(proposal["candidates"], [])
        with self.assertRaises(ValueError):
            session.measurements.for_planning(item["candidate_id"])

    def test_optical_coordinates_and_missing_calibration(self):
        camera = Sensor(1, 100)
        points = []
        for view, x in [("front", 16), ("side", 14)]:
            _, depth, calibration, _ = camera.capture_rgbd(view)
            mask = np.zeros_like(depth, dtype=bool)
            mask[16:20, x : x + 4] = True
            quality, cloud = visible_points(mask, depth, calibration)
            self.assertTrue(quality["usable_3d"])
            points.append(cloud)
            self.assertIsNone(visible_points(mask, depth, {})[1])
            depth[16:19] = np.nan
            self.assertIsNone(visible_points(mask, depth, calibration)[1])
        np.testing.assert_allclose(points[0], points[1], atol=1e-12)
        np.testing.assert_allclose(points[0][0], [0.025, 0.025, 1.0])

    def test_candidate_pixels_reach_model_broker_and_stale_candidate_is_refused(self):
        session = self.runtime("rgb")
        server = make_server(session)
        start_thread(server)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        client = Client(session.session_path)
        frame = client.call("capture")
        candidates = client.call("measure", obs_id=frame["obs_id"], target="blue cup")["candidates"]
        broker = session_policy(session.records.root)
        self.assertTrue(broker.handle("robot", {"command": "observe", "payload": {}})[0]["success"])
        image_hashes = []
        for candidate in candidates:
            args = {
                "op": "inspect_candidate",
                "candidate_id": candidate["candidate_id"],
            }
            reply, record = broker.handle("robot", {"command": "tool", "payload": args})
            self.assertTrue(reply["success"])
            result = record
            self.assertEqual(result["status"], "PASS")
            self.assertEqual(result["obs_id"], frame["obs_id"])
            self.assertEqual(result["bbox_xyxy"], candidate["bbox_xyxy"])
            self.assertEqual(set(result["artifacts"]), {"rgb"})
            left, top, right, bottom = result["crop_xyxy"]
            data = base64.b64decode(reply["contentItems"][1]["imageUrl"].split(",", 1)[1])
            source = session.records.root / frame["artifacts"]["rgb"]
            with Image.open(source) as original, Image.open(io.BytesIO(data)) as crop:
                np.testing.assert_array_equal(
                    np.asarray(crop), np.asarray(original)[top:bottom, left:right]
                )
            digest = hashlib.sha256(data).hexdigest()
            self.assertEqual(
                (session.records.root / "policy-frames" / (digest + ".png")).read_bytes(), data
            )
            image_hashes.append(digest)
        self.assertEqual(len(set(image_hashes)), 2)
        self.assertEqual(session.actions, 0)

        client.call("step", action=[0, 0, 0, -1])
        reply, record = broker.handle("robot", {"command": "tool", "payload": args})
        self.assertEqual(record["status"], "UNKNOWN")
        self.assertEqual(len(reply["contentItems"]), 1)
        self.assertNotIn("inline_image", record)


class PreparationTests(unittest.TestCase):
    def test_target_disambiguation(self):
        from roz.tools.planning.single.prepare import choose

        first = dict(candidate_id="a", quality={"usable_3d": True}, bbox_xyxy=[2, 2, 10, 10])
        second = {**first, "candidate_id": "b", "bbox_xyxy": [8, 2, 15, 10]}
        self.assertIsNone(choose([first, second], None))
        self.assertIsNone(choose([first, second], [9, 5]))
        self.assertEqual(choose([first, second], [10, 5]), "b")
        self.assertIsNone(choose([first], [11, 5]))
        with self.assertRaises(ValueError):
            choose([first], [True, 7])

    def test_preparation_scope(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        from roz.tools.planning.single.prepare import take_prepared

        prepared = {"plan": {"plan_id": "sample"}}
        measurements = SimpleNamespace(
            prepared_grasp=("main", 2, "candidate", prepared), for_planning=Mock()
        )
        session = SimpleNamespace(branch="fork", scene_revision=2, measurements=measurements)
        self.assertIsNone(take_prepared(session, "candidate"))
        session.branch = "main"
        session.scene_revision = 3
        self.assertIsNone(take_prepared(session, "candidate"))
        session.scene_revision = 2
        self.assertIsNone(take_prepared(session, "other"))
        self.assertEqual(take_prepared(session, "candidate"), prepared)
        self.assertIsNone(take_prepared(session, "candidate"))
        measurements.for_planning.assert_called_once_with("candidate")
