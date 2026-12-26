"""从硬件 URDF 和编码器读数计算链节位姿，不需要场景或仿真器。"""

from functools import lru_cache
import xml.etree.ElementTree as ET

import numpy as np
from scipy.spatial.transform import Rotation


def transform(position, rotation):
    result = np.eye(4)
    result[:3, :3] = rotation.as_matrix()
    result[:3, 3] = position
    if not np.isfinite(result).all():
        raise ValueError("无效的安装标定")
    return result


def from_pose(pose):
    return transform(pose[:3], Rotation.from_quat(np.roll(pose[3:], -1)))


def as_pose(matrix):
    quat = Rotation.from_matrix(matrix[:3, :3]).as_quat()
    return np.r_[matrix[:3, 3], np.roll(quat, 1)].tolist()


@lru_cache(maxsize=16)
def chain(path, base, tip):
    joints = {j.find("child").get("link"): j for j in ET.parse(path).getroot().findall("joint")}
    links = []
    while tip != base:
        if tip not in joints or len(links) >= len(joints):
            raise ValueError("无法从 URDF 连接指定链节")
        joint = joints[tip]
        tip = joint.find("parent").get("link")
        origin = joint.find("origin")
        attr = origin.attrib if origin is not None else {}
        offset = transform(
            np.fromstring(attr.get("xyz", "0 0 0"), sep=" "),
            Rotation.from_euler("xyz", np.fromstring(attr.get("rpy", "0 0 0"), sep=" ")),
        )
        axis = joint.find("axis")
        vector = (
            np.fromstring(axis.get("xyz"), sep=" ")
            if axis is not None
            else np.array([1.0, 0.0, 0.0])
        )
        links.append((joint.get("name"), joint.get("type"), offset, vector))
    return links[::-1]


def fk(path, base, tip, readings):
    matrix = np.eye(4)
    for name, kind, offset, axis in chain(path, base, tip):
        matrix = matrix @ offset
        if kind == "fixed":
            continue
        value = float(readings[name])
        if not np.isfinite(value) or not np.linalg.norm(axis) > 0:
            raise ValueError("无效的编码器或关节轴")
        delta = axis * (value / np.linalg.norm(axis))
        if kind in ("revolute", "continuous"):
            matrix[:3, :3] = matrix[:3, :3] @ Rotation.from_rotvec(delta).as_matrix()
        elif kind == "prismatic":
            matrix[:3, 3] += matrix[:3, :3] @ delta
        else:
            raise ValueError("不支持的关节类型")
    return matrix
