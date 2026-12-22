"""公开头部 RGB-D 的短时像素追踪。失配只返回未知，绝不判定抓持成功。"""

import numpy as np

from .control import measure


def follow(previous, camera, pixels):
    """双向光流筛掉回投误差过大的点，提供前后表面位移供模型复核。"""
    import cv2

    if not pixels:
        return []
    before = measure(previous, pixels)
    a, b = (cv2.cvtColor(c["rgb"], cv2.COLOR_RGB2GRAY) for c in (previous, camera))
    p = np.asarray(pixels, np.float32).reshape(-1, 1, 2)
    q, ok, err = cv2.calcOpticalFlowPyrLK(a, b, p, None)
    back, valid, _ = cv2.calcOpticalFlowPyrLK(b, a, q, None)
    results = []
    for i, point in enumerate(q[:, 0]):
        if (
            not ok[i, 0]
            or not valid[i, 0]
            or not np.isfinite(point).all()
            or not np.linalg.norm(back[i] - p[i]) < 1.5
            or not err[i, 0] < 25
            or before[i] is None
        ):
            results.append(None)
            continue
        uv = np.rint(point).astype(int).tolist()
        try:
            xyz = measure(camera, [uv])[0]
        except ValueError:
            xyz = None
        results.append(
            None
            if xyz is None
            else dict(pixel=uv, delta=(np.asarray(xyz) - before[i]).round(4).tolist())
        )
    return results
