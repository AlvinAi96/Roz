"""从 Aloha URDF 计算平行夹爪的双臂路点，不依赖场景物体。"""

import xml.etree.ElementTree as ET
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation


def vector(element, key):
    return np.fromstring(element.get(key, "0 0 0"), sep=" ")


def jaw_angles(rotation):
    """由末端姿态计算指间轴与水平面的夹角，以及保持两指等高的偏航角。"""
    # 工具 x 轴沿接近方向，y 轴沿两指开合方向。近乎垂直时水平参考不唯一。
    x, y = rotation[:2, 0]
    if np.hypot(x, y) < np.sin(np.deg2rad(1)):
        return None
    level = np.degrees(np.arctan2(-x, y))
    slope = np.degrees(np.arcsin(np.clip(abs(rotation[2, 1]), 0, 1)))
    # 两指对称，交换两指不应改变夹角或建议。
    return {
        "slope_deg": round(float(slope), 1),
        "level_yaw_deg": round(float((level + 90) % 180 - 90), 1),
    }


class AlohaArm:
    """平台专有参数仅放在 Aloha 适配层。"""

    # AgileX 的 link7 相对 TCP 的外包尺寸（米，向外取整）。包含两指全部开合行程。
    fingertip_reach = 0.036
    open_half_span = 0.060
    finger_half_width = 0.019

    # AgileX link6 的壳体在工具轴 16.5–56 mm 处。只检查内缩后的核心，
    # 不把指间抓取区域算进来。起始手部附近的深度可能来自机器人自身。
    wrist_radius = 0.015
    hand_radius = 0.140

    def wrist_center(self, q):
        position, rotation = self.fk(q)
        return position - (self.bias - 0.036) * rotation[:, 0]

    @staticmethod
    def in_workspace(point):
        # 场景高度不参与筛选。可达性由后续 URDF 逆解和关节限位决定。
        return np.shape(point) == (3,) and np.isfinite(point).all()

    def __init__(self, robot, side):
        pose = getattr(robot, side + "_entity_origion_pose")
        self.origin = pose.to_transformation_matrix().astype(float)
        root = ET.parse(getattr(robot, side + "_urdf_path"))
        joints = {j.find("child").get("link"): j for j in root.findall("joint")}
        name = getattr(robot, side + "_move_group")
        self.chain = []
        bounds = []
        while name in joints:
            j = joints[name]
            origin = j.find("origin")
            axis = None if j.get("type") == "fixed" else vector(j.find("axis"), "xyz")
            if axis is not None:
                limit = j.find("limit")
                bounds.insert(0, [float(limit.get(k)) for k in ("lower", "upper")])
            self.chain.insert(
                0,
                (
                    vector(origin, "xyz"),
                    Rotation.from_euler("xyz", vector(origin, "rpy")).as_matrix(),
                    axis,
                ),
            )
            name = j.find("parent").get("link")
        self.lower, self.upper = np.asarray(bounds).T
        self.bias = getattr(robot, side + "_gripper_bias")

    def fk(self, q):
        p, r = self.origin[:3, 3], self.origin[:3, :3]
        angles = iter(q)
        for xyz, rot, axis in self.chain:
            p, r = p + r @ xyz, r @ rot
            if axis is not None:
                r = r @ Rotation.from_rotvec(axis * next(angles)).as_matrix()
        return p + self.bias * r[:, 0], r

    def frame(self, target, tilt):
        """绕基座到目标的水平径向倾斜。夹爪开合轴在水平面上的投影保持指定方位。"""
        x, y, _, yaw = target
        base = self.origin[:3, 3] + self.origin[:3, :3] @ self.chain[0][0]
        radial = np.array([x, y]) - base[:2]
        radial /= max(1e-9, np.linalg.norm(radial))
        a = np.deg2rad(yaw)
        t = np.deg2rad(tilt)
        axis = np.r_[np.tan(t) * radial, -1.0]
        axis /= np.linalg.norm(axis)
        finger = np.array([np.cos(a), np.sin(a), 0.0])
        finger[2] = -np.dot(finger, axis) / axis[2]
        finger /= np.linalg.norm(finger)
        return np.column_stack((axis, finger, np.cross(axis, finger)))

    def inverse(self, xyz, goal, current):
        """解指定姿态。两指对称，允许绕工具轴半转，选关节变化小的解。"""

        def residual(q):
            p, r = self.fk(q)
            return np.r_[p - xyz, self.bias * Rotation.from_matrix(r.T @ goal).as_rotvec()]

        # Aloha 的第五轴折回近半圈时可能产生很大的跟踪偏差。
        # 这是平台运动范围的保守限制，不根据任务或目标物体切换。
        lo, hi = self.lower.copy(), self.upper.copy()
        lo[4], hi[4] = max(lo[4], -np.pi / 2), min(hi[4], np.pi / 2)
        candidates = []
        for seed in (current, np.array([0.0, 1.6, 1.6, -1.0, 0.0, 0.0])):
            sol = least_squares(residual, np.clip(seed, lo, hi), bounds=(lo, hi), max_nfev=40)
            if np.linalg.norm(sol.fun) > 0.001:
                continue
            for flip in (0.0, np.pi):
                q = sol.x.copy()
                q[-1] += flip
                q = current + (q - current + np.pi) % (2 * np.pi) - np.pi
                if np.all((lo <= q) & (q <= hi)):
                    candidates.append(q)
            if candidates:
                return min(candidates, key=lambda q: np.linalg.norm(q - current))
        return None

    def solve(self, target, current, tilt=None):
        """自动模式先试竖直，再逐级放宽倾角。显式指定的角度不自动修改。"""
        for angle in (0, 15, 30, 45, 60) if tilt is None else (tilt,):
            goal = self.frame(target, angle)
            q = self.inverse(np.asarray(target[:3]), goal, current)
            if q is not None:
                return q
        raise ValueError("当前位置和姿态不可达，请调整目标或倾角")
