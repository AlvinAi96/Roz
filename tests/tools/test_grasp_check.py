"""用受控观测检验判据，实际抓起与否另用场景数据核对。"""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from roz.tools.verification.common.grasp_check import check_grasp


class GraspChecks(unittest.TestCase):
    def setUp(self):
        self.data = SimpleNamespace(candidates={}, observations={}, outcomes={}, verified_lifts={})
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

    def test_wide_target_uses_measured_finger_surface_only_after_identity_check(self):
        self.add("lift", 0.055, 0.055, 0.06)
        self.data.identities = {
            1: {"branch": "main", "samples": {"start": "before_grasp", "lift": "after_lift"}}
        }
        self.runtime.backend = SimpleNamespace(grasp_prior={"maximum_opening_m": 0.08})
        for cid, z in (("start", 0.0), ("lift", 0.055)):
            self.data.candidates[cid]["visible_reference"] = [0.08, 0, z]
            self.data.observations[cid]["proprioception"]["eef_quaternion_wxyz"] = [1, 0, 0, 0]
        mesh = np.array([[0.001 * i, 0.002 * j, 0.01] for i in range(8) for j in range(8)])
        with patch(
            "roz.tools.perception.common.measurement.read_points",
            side_effect=[mesh, mesh + [0, 0, 0.055], mesh],
        ):
            self.assertEqual(check_grasp(self.runtime, "start", "lift")["status"], "UNKNOWN")
            result = check_grasp(self.runtime, "start", "lift", target_id=1)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["near_finger_points"], [64, 64])
        self.assertEqual(self.data.verified_lifts["lift"]["before_obs_id"], "start")
        with patch(
            "roz.tools.perception.common.measurement.read_points",
            side_effect=[mesh, mesh + [0.15, 0, 0.055]],
        ):
            self.assertEqual(
                check_grasp(self.runtime, "start", "lift", target_id=1)["status"], "UNKNOWN"
            )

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

    def test_short_lift_requires_measured_surface_to_follow(self):
        self.add("lift", 0.027, 0.027, 0.06)
        self.data.identities = {
            1: {"branch": "main", "samples": {"start": "before_grasp", "lift": "after_lift"}}
        }
        self.runtime.backend = SimpleNamespace(grasp_prior={"maximum_opening_m": 0.08})
        for cid in ("start", "lift"):
            self.data.observations[cid]["proprioception"]["eef_quaternion_wxyz"] = [1, 0, 0, 0]
        mesh = np.array([[i * 0.001, j * 0.001, 0.015] for i in range(8) for j in range(8)])
        with patch(
            "roz.tools.perception.common.measurement.read_points",
            side_effect=[mesh, mesh + [0, 0, 0.027], mesh],
        ):
            result = check_grasp(self.runtime, "start", "lift", target_id=1)
        self.assertEqual(result["status"], "PASS")
        self.assertAlmostEqual(result["short_lift_evidence"]["surface_overlap"], 1.0)
        with patch("roz.tools.perception.common.measurement.read_points", side_effect=[mesh, mesh]):
            result = check_grasp(self.runtime, "start", "lift", target_id=1)
        self.assertEqual(result["status"], "UNKNOWN")
