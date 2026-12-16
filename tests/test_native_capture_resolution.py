"""Native resampling must preserve camera calibration and saved physical state."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from roz.contracts import Limits
from roz.envs import create_backend
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime


class NativeCaptureResolutionTests(unittest.TestCase):
    def verify_backend(self, name):
        import numpy as np
        from PIL import Image

        b = create_backend(name, 4, 120)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                for sensor in ("rgb", "rgbd"):
                    with self.subTest(sensor=sensor):
                        r = Runtime(
                            Path(tmp) / sensor,
                            b,
                            Limits(120, 3, 180, 15),
                            access=AccessPolicy(sensors=sensor),
                        )
                        self.assertEqual(r.context()["capture_resolutions"], [256, 512])
                        checkpoint = r.checkpoint()["checkpoint"]
                        before = b.snapshot()
                        low = r.tool("capture", {"camera": "agentview", "resolution": 256})
                        high = r.tool("capture", {"camera": "agentview", "resolution": 512})
                        after = b.snapshot()
                        self.assertEqual(before["model_sha256"], after["model_sha256"])
                        np.testing.assert_array_equal(before["integration"], after["integration"])
                        self.assertEqual(r.actions, 0)
                        self.assertEqual(high["calibration"]["width"], 512)
                        self.assertEqual(high["calibration"]["height"], 512)
                        self.assertAlmostEqual(
                            high["calibration"]["intrinsics"][0][0],
                            2 * low["calibration"]["intrinsics"][0][0],
                        )
                        self.assertEqual(high["calibration"]["intrinsics"][0][2], 256)
                        with Image.open(r.records.root / high["artifacts"]["rgb"]) as im:
                            self.assertEqual(im.size, (512, 512))
                            high_pixels = np.asarray(im).copy()
                        with Image.open(r.records.root / low["artifacts"]["rgb"]) as im:
                            low_pixels = np.asarray(im).copy()
                        nearest = np.repeat(np.repeat(low_pixels, 2, axis=0), 2, axis=1)
                        self.assertGreater(
                            int(np.count_nonzero(high_pixels != nearest)),
                            100,
                            "high-resolution sensor must not be a resized low-resolution image",
                        )
                        if sensor == "rgb":
                            self.assertNotIn("depth", high["artifacts"])
                            self.assertIsNone(r.sensing.captures[high["capture_id"]]["depth"])
                        else:
                            depth = np.load(
                                r.records.root / high["artifacts"]["depth"], allow_pickle=False
                            )
                            self.assertEqual(depth.shape, (512, 512))
                            self.assertTrue(np.isfinite(depth).all())
                        if name == "robosuite-lift" and sensor == "rgb":
                            from roz.runtime.client import command
                            from roz.runtime.transport import make_server, start_thread

                            initial = r.observe()["observation"]["eef"]
                            r.set_plan(
                                [
                                    {
                                        "id": "inspect",
                                        "goal": "request higher native RGB resolution through a restricted program",
                                    }
                                ]
                            )
                            server = make_server(r)
                            start_thread(server)
                            try:
                                execution = command(
                                    r.records.root,
                                    {
                                        "command": "execute",
                                        "segment": {
                                            "id": "inspect",
                                            "estimated_actions": 0,
                                            "timeout_s": 20,
                                            "preconditions": [],
                                            "postconditions": [
                                                {"kind": "eef_at", "position": initial}
                                            ],
                                            "code": "c=capture('agentview',resolution=512)\nassert_true(c['calibration']['width']==512)\nresult=c['calibration']['width']",
                                        },
                                    },
                                )
                                self.assertEqual(execution["program"]["status"], "PASS", execution)
                                self.assertEqual(execution["subtask"]["status"], "PASS", execution)
                                self.assertIn("512", execution["program_output"]["stdout"])
                            finally:
                                server.shutdown()
                                server.server_close()
                        restored = r.restore(
                            checkpoint,
                            "verify sensor-resolution change preserves checkpoint model hash",
                        )
                        self.assertEqual(restored["consistency"], "PASS", restored)
                with patch.object(b.env.sim, "render", wraps=b.env.sim.render) as render:
                    b.step([0.0] * (len(b.env.action_spec[0]) - 1) + [-1.0])
                    render.assert_not_called()
                    _, _, calibration, captured = b.capture_rgbd("robot0_eye_in_hand")
                    render.assert_called_once()
                    self.assertEqual(render.call_args.kwargs["camera_name"], "robot0_eye_in_hand")
                    self.assertEqual(calibration["height"], 256)
                    self.assertEqual(captured, b.env.sim.data.time)
        finally:
            b.close()

    @unittest.skipUnless(
        os.environ.get("ROZ_TEST_ROBOSUITE") == "1", "opt-in native Robosuite resolution"
    )
    def test_robosuite_native_capture_and_checkpoint(self):
        self.verify_backend("robosuite-lift")

    @unittest.skipUnless(
        os.environ.get("ROZ_TEST_LIBERO") == "1", "opt-in native LIBERO resolution"
    )
    def test_libero_native_capture_and_checkpoint(self):
        self.verify_backend("libero-tomato")

    @unittest.skipUnless(os.environ.get("ROZ_TEST_LIBERO") == "1", "需要原生 LIBERO")
    def test_planner_model_does_not_change_checkpoint_identity(self):
        """在首步前存档，之后新建独立碰撞模型，原环境应仍可恢复。"""
        import mujoco
        import numpy as np

        b = create_backend("libero-swap-can-joint", 0, 100)
        self.addCleanup(b.close)
        before = b.snapshot()
        self.assertEqual(before["model_format"], "mjb")
        b.step([0.0] * 7 + [-1.0])
        mujoco.MjModel.from_xml_string('<mujoco><worldbody><geom size=".02"/></worldbody></mujoco>')
        self.assertEqual(b.snapshot()["model_sha256"], before["model_sha256"])
        with self.assertRaisesRegex(ValueError, "different MuJoCo model"):
            b.restore({**before, "model_sha256": "0" * 64})
        b.restore(before)
        restored = b.snapshot()
        self.assertEqual(restored["timestep"], 0)
        np.testing.assert_allclose(before["integration"], restored["integration"], atol=1e-10)
