"""从 Aloha URDF 计算竖直抓取的双臂路点，不依赖场景物体。"""

import xml.etree.ElementTree as ET
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation


def vector(element, key):
    return np.fromstring(element.get(key, "0 0 0"), sep=" ")


class Arm:
    def __init__(self, robot, side):
        pose = getattr(robot, side + "_entity_origion_pose")
        self.origin = pose.to_transformation_matrix().astype(float)
        root = ET.parse(getattr(robot, side + "_urdf_path"))
        joints = {j.find("child").get("link"): j for j in root.findall("joint")}
        name = getattr(robot, side + "_move_group")
        self.chain = []
        while name in joints:
            j = joints[name]
            origin = j.find("origin")
            axis = None if j.get("type") == "fixed" else vector(j.find("axis"), "xyz")
            self.chain.insert(
                0,
                (
                    vector(origin, "xyz"),
                    Rotation.from_euler("xyz", vector(origin, "rpy")).as_matrix(),
                    axis,
                ),
            )
            name = j.find("parent").get("link")
        self.bias = getattr(robot, side + "_gripper_bias")

    def fk(self, q):
        p, r = self.origin[:3, 3], self.origin[:3, :3]
        angles = iter(q)
        for xyz, rot, axis in self.chain:
            p, r = p + r @ xyz, r @ rot
            if axis is not None:
                r = r @ Rotation.from_rotvec(axis * next(angles)).as_matrix()
        return p + self.bias * r[:, 0], r

    def solve(self, target, current):
        x, y, z, yaw = target
        a = np.deg2rad(yaw)
        down = np.array([0.0, 0.0, -1.0])
        pinch = np.array([np.cos(a), np.sin(a), 0.0])
        goal = np.column_stack((down, pinch, np.cross(down, pinch)))

        def residual(q):
            p, r = self.fk(q)
            return np.r_[p - [x, y, z], 0.12 * Rotation.from_matrix(r.T @ goal).as_rotvec()]

        # 使用上一命令作初值，折叠初态附近另试肘上构型。
        for seed in (current, [0.0, 1.6, 1.6, 1.57, 0.0, 0.0], [0.0, 1.0, 2.0, 2.57, 0.0, 0.0]):
            sol = least_squares(residual, seed, max_nfev=65)
            if np.linalg.norm(sol.fun) < 0.002:
                delta = (sol.x - current + np.pi) % (2 * np.pi) - np.pi
                return current + delta
        raise ValueError("路点不可达，请缩短距离或改变开合角")
