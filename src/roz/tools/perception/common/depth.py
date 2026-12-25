"""毫米深度图与 CV 相机标定。"""

import numpy as np


def measure(camera, points):
    """按相机内外参把可见表面深度还原到世界坐标。"""
    depth = camera["depth"].squeeze()
    ext = camera["extrinsic_cv"]
    result = []
    for u, v in points:
        if not (0 <= v < depth.shape[0] and 0 <= u < depth.shape[1]):
            raise ValueError("像素超出画面")
        z = float(depth[v, u]) / 1000
        if not np.isfinite(z) or z <= 0:
            result.append(None)
            continue
        xyz = np.linalg.solve(camera["intrinsic_cv"], [u, v, 1]) * z
        result.append((ext[:3, :3].T @ (xyz - ext[:3, 3])).round(4).tolist())
    return result
