"""X5 夹爪中心和法兰之间的固定变换。位置单位为米，四元数按 wxyz 排列。"""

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
