import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from roz.envs.tabletop import Tabletop
from roz.runtime.session import Runtime
from roz.tools.perception.common.sensor_profile import DepthNoise, SensorRandomness

NUMERIC = all(importlib.util.find_spec(x) is not None for x in ("numpy", "PIL"))


class SensorProfileValidationTests(unittest.TestCase):
    def test_seed_is_private_and_invalid_profiles_rejected(self):
        self.assertNotIn("seed", DepthNoise(seed=123).public())
        for kwargs in (
            {"sigma_m": True},
            {"sigma_m": float("nan")},
            {"dropout": 1.1},
            {"quantization_m": -0.001},
            {"seed": -1},
        ):
            with self.assertRaises(ValueError):
                DepthNoise(**kwargs)


@unittest.skipUnless(NUMERIC, "requires NumPy/Pillow")
class SensorProfileTests(unittest.TestCase):
    def test_quantization_noise_dropout_preserve_raw_input_and_replay_rng(self):
        import numpy as np

        profile = DepthNoise(sigma_m=0.003, quantization_m=0.001, dropout=0.2, seed=44)
        source = np.ones((64, 64))
        a = SensorRandomness(profile)
        b = SensorRandomness(profile)
        actual = a.apply(source)
        np.testing.assert_equal(actual, b.apply(source))
        self.assertGreater(np.isnan(actual).sum(), 500)
        self.assertGreater(np.std(actual[np.isfinite(actual)]), 0.002)
        np.testing.assert_allclose(
            actual[np.isfinite(actual)] / 0.001,
            np.round(actual[np.isfinite(actual)] / 0.001),
            atol=1e-10,
        )
        np.testing.assert_array_equal(source, np.ones((64, 64)))
        state = a.snapshot()
        next_depth = a.apply(source)
        a.restore(state)
        np.testing.assert_equal(next_depth, a.apply(source))

    def runtime(self, root, profile):
        import numpy as np

        class Camera(Tabletop):
            def capture_rgbd(self, camera):
                k = {
                    "width": 32,
                    "height": 32,
                    "intrinsics": [[20, 0, 16], [0, 20, 16], [0, 0, 1]],
                    "world_position": [0, 0, 1],
                    "world_rotation": np.eye(3).tolist(),
                    "camera_convention": "mujoco_opengl",
                    "image_origin": "top_left",
                }
                return np.zeros((32, 32, 3), dtype=np.uint8), np.ones((32, 32)) * 0.5, k, 0.0

        return Runtime(root, Camera(1, 100), sensor_noise=profile)

    def test_checkpoint_restores_sensor_stream_without_refunding_cost(self):
        import numpy as np

        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run", DepthNoise(sigma_m=0.004, dropout=0.1, seed=96))
            r.tool("capture", {})
            checkpoint = r.checkpoint()["checkpoint"]
            expected = r.tool("capture", {})
            expected_depth = np.load(r.records.root / expected["artifacts"]["depth"])
            r.step([0, 0, 0, -1], repeat=2)
            r.restore(checkpoint, "verify sensory replay stream")
            after = r.tool("capture", {})
            np.testing.assert_equal(
                expected_depth, np.load(r.records.root / after["artifacts"]["depth"])
            )
            self.assertEqual(r.actions, 2)
            self.assertNotIn("seed", json.dumps(after))

    def test_missing_depth_never_falls_back_to_ideal_depth(self):
        import numpy as np

        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run", DepthNoise(dropout=1.0, seed=7))
            c = r.tool("capture", {})
            self.assertTrue(np.isnan(np.load(r.records.root / c["artifacts"]["depth"])).all())
            m = r.tool(
                "measure_region", {"capture_id": c["capture_id"], "bbox_xyxy": [4, 4, 20, 20]}
            )
            self.assertEqual(m["status"], "UNKNOWN")
            self.assertEqual(
                r.check({"kind": "region_valid", "measurement_event": m["evidence_event"]})[
                    "status"
                ],
                "UNKNOWN",
            )
