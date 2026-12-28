"""X5 夹爪标定和腕部几何。位置单位为米，四元数按 wxyz 排列。"""

from functools import lru_cache
from pathlib import Path

import numpy as np

TOOL_LENGTH = 0.1501
PAD_DEPTH = 0.015


def jaw_center(matrix):
    """根据法兰坐标变换直接算夹持中心，供关节路径逐点检查。"""
    return matrix[:3, 3] + TOOL_LENGTH * matrix[:3, 0]


def shift(pose, sign=1):
    """X5 link6 to jaw center, +X in the tool frame. sign=-1 inverts."""
    a = np.array(pose, dtype=float)
    w, x, y, z = a[3:] / np.linalg.norm(a[3:])
    a[:3] += (
        sign
        * TOOL_LENGTH
        * np.array([1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)])
    )
    return a.tolist()


def flange(cmd):
    return {k: shift(v, -1) if k in ("left", "right") else v for k, v in cmd.items()}


@lru_cache(maxsize=2)
def _link_mesh(path):
    import trimesh
    from roz.functions.kinematics.link_mesh import LinkMesh

    mesh = trimesh.load_mesh(path)
    if not mesh.is_volume:
        raise ValueError("X5 腕部网格未封闭")
    return LinkMesh(mesh.vertices, mesh.faces)


def wrist_overlap(urdf, joints):
    """腕部向后折时，检查前臂与夹爪外壳是否有顶点进入对方内部。"""
    bend, roll = joints[4:6]
    if np.cos(bend) >= 0:
        return False
    from roz.functions.kinematics.hardware_fk import fk

    # X5A.urdf 的两个碰撞网格与各自连杆同坐标系。
    meshes = Path(urdf).parent / "meshes"
    forearm = _link_mesh(meshes / "link4.STL")
    housing = _link_mesh(meshes / "link6.STL")
    transform = fk(urdf, "link4", "link6", {"joint5": bend, "joint6": roll})
    rotation, offset = transform[:3, :3], transform[:3, 3]
    return forearm.contains_any(housing.vertices @ rotation.T + offset) or housing.contains_any(
        (forearm.vertices - offset) @ rotation
    )
