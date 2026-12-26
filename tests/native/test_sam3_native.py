"""独立的 MuJoCo 标定场景。实际分割服务只看到渲染图和查询文字。"""

import os
import unittest

import numpy as np

from roz.tools.perception.common.measurement import visible_points
from roz.tools.perception.common.sam3 import Sam3


def cup(x):
    """用一圈薄壁和杯底组成开口杯，避免用掩码或资产名提示模型。"""
    parts = ['<geom type="cylinder" size=".042 .004" pos="0 0 .004"/>']
    for angle in np.linspace(0, 2 * np.pi, 48, endpoint=False):
        a, b = 0.04 * np.cos(angle), 0.04 * np.sin(angle)
        parts.append(
            f'<geom type="box" size=".0025 .003 .058" pos="{a} {b} .058" euler="0 0 {angle}"/>'
        )
    # 杯柄朝外，第二视角也能看到桌面标记。
    for left, right in zip(np.linspace(0, np.pi, 19)[:-1], np.linspace(0, np.pi, 19)[1:]):

        def point(a):
            return f"{np.sign(x) * (0.04 + 0.037 * np.sin(a))} 0 {0.062 + 0.037 * np.cos(a)}"

        parts.append(f'<geom type="capsule" size=".006" fromto="{point(left)} {point(right)}"/>')
    return f'<body pos="{x} 0 0">' + "".join(parts) + "</body>"


def render_cups():
    """两路相机同时观察蓝杯和桌面上的黄色标记。基座系设为标定板坐标系。"""
    import mujoco as mj

    xml = f"""<mujoco>
    <compiler angle="radian"/>
    <default><geom rgba="0.06 0.36 0.96 1"/></default>
    <worldbody>
      <light directional="true" pos="0 -.2 1" dir="0 0 -1" diffuse=".8 .8 .8"/>
      <geom type="plane" size="1 1 .1" rgba=".65 .56 .47 1"/>
      <geom type="cylinder" size=".012 .002" pos="0 -.04 .002" rgba="1 .85 0 1"/>
      {cup(-0.10)}{cup(0.10)}
      <camera name="front" pos="0 -.52 .29" xyaxes="1 0 0 0 .24 .52" fovy="42"/>
      <camera name="side" pos=".25 -.46 .38" xyaxes=".46 .25 0 -.0825 .1518 .2741" fovy="42"/>
    </worldbody></mujoco>"""
    model = mj.MjModel.from_xml_string(xml)
    data = mj.MjData(model)
    mj.mj_forward(model, data)
    result = []
    with mj.Renderer(model, height=384, width=384) as renderer:
        for i in range(2):
            renderer.update_scene(data, camera=i)
            renderer.disable_depth_rendering()
            rgb = renderer.render()
            renderer.enable_depth_rendering()
            depth = renderer.render()
            f = 192 / np.tan(np.deg2rad(model.cam_fovy[i] / 2))
            T = np.eye(4)
            T[:3, :3] = data.cam_xmat[i].reshape(3, 3) @ np.diag([1, -1, -1])
            T[:3, 3] = data.cam_xpos[i]
            result.append(
                (
                    rgb,
                    depth,
                    dict(
                        width=384,
                        height=384,
                        intrinsics=[[f, 0, 192], [0, f, 192], [0, 0, 1]],
                        T_base_from_camera=T,
                    ),
                )
            )
    return result


@unittest.skipUnless(os.getenv("ROZ_SAM3_SOCKET"), "需要独立 SAM 3 服务和 MuJoCo")
class NativeSegmentation(unittest.TestCase):
    def test_two_instances_and_missing_depth(self):
        image, depth, calibration = render_cups()[0]
        masks, source = Sam3(os.environ["ROZ_SAM3_SOCKET"]).segment(image, "blue cup")
        self.assertEqual(source["model"], "SAM 3")
        self.assertEqual(len(masks), 2)
        centers = []
        for mask, score in masks:
            quality, points = visible_points(mask, depth, calibration)
            self.assertTrue(quality["usable_3d"])
            centers.append(np.median(points[:, 0]))
            self.assertIsNone(visible_points(mask, None, calibration)[1])
            print("蓝杯置信度", score, "有效点数", len(points))
        np.testing.assert_allclose(sorted(centers), [-0.1, 0.1], atol=0.01)

    def test_calibration_marker(self):
        centers = []
        for rgb, depth, calibration in render_cups():
            marker = (rgb[:, :, 0] > 150) & (rgb[:, :, 1] > 120) & (rgb[:, :, 2] < 75)
            _, points = visible_points(marker, depth, calibration)
            self.assertIsNotNone(points)
            centers.append(points.mean(axis=0))
        difference = np.linalg.norm(centers[0] - centers[1])
        print("标记中心跨视角距离（米）", difference)
        self.assertLess(difference, 0.003)
        for center in centers:
            self.assertLess(np.linalg.norm(center - [0, -0.04, 0.004]), 0.003)
