"""X5 夹爪中心和法兰之间的固定变换。位置单位为米，四元数按 wxyz 排列。"""

import numpy as np


def shift(pose, sign=1):
    """X5 link6 to jaw center, +X in the tool frame. sign=-1 inverts."""
    a = np.array(pose, dtype=float)
    w, x, y, z = a[3:] / np.linalg.norm(a[3:])
    a[:3] += (
        sign
        * 0.1501
        * np.array([1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)])
    )
    return a.tolist()


def flange(cmd):
    return {k: shift(v, -1) if k in ("left", "right") else v for k, v in cmd.items()}
