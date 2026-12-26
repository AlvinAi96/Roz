"""水平支撑面必须有充分的可见证据。使用碰撞探针模型内的同一组几何编号。"""

import importlib.util
import unittest

import numpy as np

from roz.functions.geometry.support import support_height


class SupportTests(unittest.TestCase):
    def test_horizontal_support_requires_area(self):
        x, y = np.meshgrid(np.linspace(-0.4, 0.4, 40), np.linspace(-0.4, 0.4, 40))
        table = np.column_stack((x.ravel(), y.ravel(), np.full(x.size, 0.2)))
        level = support_height(np.vstack((table, table[:160] + [0, 0, 0.03])))
        self.assertAlmostEqual(level["height_m"], 0.2)
        self.assertIsNone(support_height(table * 0.01))
        self.assertIsNone(support_height(table[:30]))

    @unittest.skipUnless(importlib.util.find_spec("mujoco"), "需要 MuJoCo")
    def test_geometry_indices_match_probe_model(self):
        from types import SimpleNamespace

        from roz.envs.robot_kinematics import RobotKinematics
        from roz.tools.planning.common.scene import SensorJointModel

        xml = """<mujoco><compiler angle="radian"/><worldbody><body name="robot_test">
        <body name="arm" pos="0 0 .30"><joint name="j" type="hinge" axis="0 1 0" range="-1 1"/>
        <geom name="bar" type="box" pos=".3 0 0" size=".25 .03 .03" group="0"/>
        <site name="eef" pos=".55 0 0" size=".005"/></body></body></worldbody></mujoco>"""
        h = RobotKinematics(
            dict(xml=xml, arm_joints=["j"], eef_site="eef", joint_positions={"j": 0.0})
        )
        # 水平面在远端可见，近端台面遮挡。延伸平面仍应挡住穿过桌面的动作。
        x, y = np.meshgrid(np.linspace(-0.8, -0.1, 40), np.linspace(-0.4, 0.4, 40))
        points = np.column_stack((x.ravel(), y.ravel(), np.zeros(x.size)))
        model = SensorJointModel(
            h, SimpleNamespace(points=points, uncertainty=np.zeros(x.size)), use_support=True
        )
        self.assertEqual(model.collisions([0]), [])
        contact = model.collisions([0.8])[0]
        self.assertEqual(contact["robot_geom"], "bar")
        self.assertEqual(contact["source"], "观测支撑面")
