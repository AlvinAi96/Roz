"""用受控观测检验判据，实际抓起与否另用场景数据核对。"""

import unittest
from types import SimpleNamespace

import numpy as np

from roz.tools.grasp_check import check_grasp


class GraspChecks(unittest.TestCase):
    def setUp(self):
        self.data = SimpleNamespace(candidates={}, observations={}, outcomes={})
        self.runtime = SimpleNamespace(
            measurements=self.data,
            branch="main",
            scene_revision=0,
            event=lambda *a, **kw: {"id": 22},
        )
        self.add("start", 0, 0, 0.06)

    def add(self, cid, object_z, hand_z, opening):
        self.runtime.scene_revision += 1
        self.data.candidates[cid] = dict(
            obs_id=cid,
            target="圆柱",
            matches=1,
            visible_reference=[0, 0, object_z],
            quality={"usable_3d": True},
        )
        self.data.observations[cid] = dict(
            env_step=self.runtime.scene_revision * 5,
            scene_revision=self.runtime.scene_revision,
            branch="main",
            camera="front",
            calibration=dict(
                world_rotation=np.diag([1, -1, -1]).tolist(),
                world_position=[1, 0, 0],
                T_base_from_camera=np.eye(4).tolist(),
            ),
            proprioception=dict(
                eef=[1, 0, hand_z + 0.02], gripper_qpos=[opening / 2, -opening / 2]
            ),
        )

    def test_follow_and_separate(self):
        self.add("lift", 0.09, 0.10, 0.061)
        result = check_grasp(self.runtime, "start", "lift")
        self.assertEqual((result["status"], result["outcome"]), ("PASS", "lifted"))
        self.assertEqual(result["task_target_identity"], "NOT_CHECKED")
        self.assertAlmostEqual(result["relative_error_m"], 0.01)
        self.add("end", 0, 0.1, 0.001)
        result = check_grasp(self.runtime, "start", "end", "lift")
        self.assertEqual((result["status"], result["outcome"]), ("FAIL", "dropped"))
        self.assertEqual(len(result["observations"]), 3)

    def test_empty_and_ambiguous(self):
        self.add("empty", 0, 0.08, 0.001)
        result = check_grasp(self.runtime, "start", "empty")
        self.assertEqual((result["status"], result["outcome"]), ("FAIL", "empty"))
        self.add("still", 0, 0.08, 0.06)
        self.assertEqual(check_grasp(self.runtime, "start", "still")["status"], "UNKNOWN")

    def test_hidden_stale_branch_or_duplicate(self):
        self.add("first", 0.06, 0.06, 0.06)
        self.add("new", 0.09, 0.09, 0.06)
        for cid in ("hidden", "first"):
            self.assertEqual(check_grasp(self.runtime, "start", cid)["status"], "UNKNOWN")
        self.data.candidates["new"]["matches"] = 2
        self.assertEqual(check_grasp(self.runtime, "start", "new")["status"], "UNKNOWN")
        self.data.candidates["new"]["matches"] = 1
        self.data.observations["start"]["branch"] = "old"
        self.assertEqual(check_grasp(self.runtime, "start", "new")["status"], "UNKNOWN")
