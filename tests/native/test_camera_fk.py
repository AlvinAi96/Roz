"""离线对照只在测试内读取参考位姿，不把它们交给在线控制器。"""

import os
import unittest


@unittest.skipUnless(os.environ.get("ROZ_TEST_LIBERO") == "1", "opt-in native LIBERO")
class EncoderObservationTests(unittest.TestCase):
    def test_world_and_wrist_across_motion(self):
        import numpy as np
        from roz.benchmarks.libero.backend import LiberoManipulation

        backend = LiberoManipulation(0, 120, name="libero-swap-can-joint")
        try:
            data = backend.env.sim.data
            model = backend.env.sim.model
            previous = None
            for _ in range(2):
                obs = backend.observe()
                self.assertFalse(
                    set(obs) & {"objects", "regions", "benchmark", "reward", "terminated"}
                )
                # 同步参考场景，仅在离线测试中用于比较。
                backend.env.sim.forward()
                site = backend.env.robots[0].eef_site_id
                np.testing.assert_allclose(obs["eef"], data.site_xpos[site], atol=1e-6)
                for camera in ("agentview", "robot0_eye_in_hand"):
                    cid = model.camera_name2id(camera)
                    cal = backend._calibration(camera)
                    np.testing.assert_allclose(cal["world_position"], data.cam_xpos[cid], atol=1e-6)
                    np.testing.assert_allclose(
                        cal["world_rotation"], data.cam_xmat[cid].reshape(3, 3), atol=1e-6
                    )
                if previous is not None:
                    self.assertGreater(np.linalg.norm(previous - cal["world_position"]), 1e-5)
                previous = np.asarray(cal["world_position"])
                for _ in range(4):
                    result = backend.step([0.1, 0, 0, 0, 0, 0, 0, -1])
                    self.assertFalse({"reward", "terminated"} & result.keys())
        finally:
            backend.close()
