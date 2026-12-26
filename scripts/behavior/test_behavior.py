"""在独立环境测试，不启动 Isaac 或模型服务。"""

import unittest
from types import SimpleNamespace as Obj
import numpy as np
from bridge import Bridge, pixels, command
from cap_harness.contracts import Pose
from episode import Witness
from single_env import SingleEnv
from protocol import plan, compare, TASKS


class Tests(unittest.TestCase):
    def test_observe_before_action(self):
        bridge = Bridge(None, Obj(error=None), None)
        for op, code in [('{"base":[1,0,0]}', "OBSERVE_FIRST"), ('{"hidden":1}', "ACCESS_DENIED")]:
            reply, data = bridge.handle("robot", dict(program=op, goal="测试"))
            self.assertFalse(reply["success"])
            self.assertEqual(data["code"], code)
            self.assertEqual(bridge.calls, 0)

    def test_gripper_hold_matches_skill(self):
        from cap_harness.behavior.adapter import GRIPPER_STEPS
        from roz.benchmarks.behavior.adapter import PROFILE

        self.assertIn(f"{GRIPPER_STEPS} 个控制步", PROFILE.skill)

    def test_single_env(self):
        task = Obj(object_scopes=[{"x": 1}])
        native = Obj(
            num_envs=1,
            robots=[["robot"]],
            task=task,
            reset=lambda: ([{"rgb": 2}], {}),
            step=lambda x: ([x], [0], [False], [True], [{}]),
        )
        one = SingleEnv(native)
        self.assertEqual(one.task.object_scope, {"x": 1})
        self.assertEqual(one.robots, ["robot"])
        self.assertEqual(one.reset()[0], {"rgb": 2})
        self.assertEqual(one.step(3), (3, 0, False, True, {}))
        native.num_envs = 2
        self.assertRaises(ValueError, SingleEnv, native)

    def test_two_tasks(self):
        cases = plan()["cases"]
        self.assertEqual(len(cases), 50)
        self.assertEqual(
            {(c["task"], c["seed"]) for c in cases}, {(t, s) for t in TASKS for s in range(1, 26)}
        )
        rows = [dict(case=c, success=c["seed"] <= 16, status="completed") for c in cases]
        self.assertEqual(
            compare(rows)["overall"],
            dict(roz_pct=64, cap_agent0_pct=64, aspire_pct=88, delta_cap_pp=0, delta_aspire_pp=-24),
        )
        self.assertNotIn("overall", compare(rows[:-1]))
        self.assertRaises(ValueError, compare, rows + rows[:1])
        rows[0]["case"]["seed"] = 26
        self.assertRaises(ValueError, compare, rows)

    def test_pixels(self):
        pose = Pose(np.array([1.0, 0.0, 0.0]), np.array([1.0, 0.0, 0.0, 0.0]), "odom")
        cam = Obj(depth_m=np.array([[0.0, 2.0]]), intrinsics=np.eye(3), camera_pose=pose)
        result = pixels(cam, np.array([[0, 0], [1, 0]]))
        self.assertTrue(np.isnan(result[0]).all())
        np.testing.assert_allclose(result[1], [3, 0, 2])

    def test_commands(self):
        for key, x in [("left", [0] * 7), ("right", True), ("base", [0, 0, np.nan]), ("reward", 0)]:
            self.assertRaises(ValueError, command, None, key, x)

    def test_latch(self):
        grasp = False
        z = 0.0
        obj = Obj(get_position_orientation=lambda: ([0, 0, z], None))
        robot = Obj(arm_names=["left"], is_grasping=lambda **kw: grasp)
        w = Witness(
            "a", Obj(robots=[robot], task=Obj(object_scope={"target": obj})), target_scope="target"
        )
        for grasp, z, expected in [
            (True, 0.004, False),
            (False, 0.009, False),
            (True, 0.005, True),
            (False, 0, True),
        ]:
            w.after_step(None, Obj(ok=True))
            self.assertIs(w.success, expected)
        self.assertEqual(w.success_step, 3)


if __name__ == "__main__":
    unittest.main()
