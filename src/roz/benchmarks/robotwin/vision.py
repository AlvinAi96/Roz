"""用头部 RGB-D 追踪可见特征和估算表面间隙，无法据此判定抓持成功。"""

import numpy as np

from .control import measure
from roz.functions.geometry.visible_instances import unproject


def surface_points(camera, tolerance_mm):
    """只投影四邻域深度连续的内部像素。轮廓、孔洞和缺失标定不提供证据。"""
    try:
        depth = np.asarray(camera["depth"], float).squeeze()
        if depth.ndim != 2 or min(depth.shape) < 3:
            return None
        center = depth[1:-1, 1:-1]
        valid = np.isfinite(center) & (center > 0)
        for neighbor in (depth[2:, 1:-1], depth[:-2, 1:-1], depth[1:-1, 2:], depth[1:-1, :-2]):
            valid &= (neighbor > 0) & (abs(center - neighbor) < tolerance_mm)
        v, u = np.nonzero(valid)
        if v.size:
            return unproject(camera, v + 1, u + 1, center[v, u] * 0.001)
    except (KeyError, ValueError, IndexError, TypeError, np.linalg.LinAlgError):
        return None


def visible_clearance(before, camera, tcp, rotation, arm):
    """从固定相机的两帧测量估算竖直余量。遮挡或证据太少时返回未知。"""
    from scipy.ndimage import binary_erosion, label
    from scipy.spatial import cKDTree

    if before is None or camera is None:
        return None
    try:
        for key in ("intrinsic_cv", "extrinsic_cv"):
            if not np.array_equal(before[key], camera[key]):
                return None
        old, new = (np.asarray(c["depth"], float).squeeze() for c in (before, camera))
        if old.shape != new.shape or old.ndim != 2:
            return None
        valid = np.isfinite(old) & np.isfinite(new) & (old > 0) & (new > 0)
        v, u = np.nonzero(valid)
        delta = old[v, u] - new[v, u]
        # 仅比较足够靠近手部的新前景，以及两帧同一像素上重复可见的表面。
        changed = delta > 10
        # 夹爪移动后，原处可能恰好露出距离相近的另一面。上下左右也要稳定。
        steady = np.zeros_like(valid)
        steady[v, u] = abs(delta) < 5
        stable = binary_erosion(steady)[v, u]
        if min(changed.sum(), stable.sum()) < 20:
            return None
        y, x = v[changed], u[changed]
        moved = unproject(camera, y, x, new[y, x] / 1000)
        sy, sx = v[stable], u[stable]
        fixed = unproject(before, sy, sx, old[sy, sx] / 1000)
    except (KeyError, IndexError, ValueError, TypeError, np.linalg.LinAlgError):
        return None

    distance = np.linalg.norm(moved - tcp, axis=1)
    near = (distance < 0.12) & (moved[:, 2] < tcp[2] + 0.05)
    mask = np.zeros(old.shape, bool)
    mask[y, x] = near
    ids = label(mask)[0][y, x]
    seeds = ids[near & (distance < 0.045)]
    if not seeds.size:
        return None
    load = moved[ids == np.bincount(seeds).argmax()]
    if len(load) < 20:
        return None
    # 物体下沿和张爪区域任一处逼近表面，都需要停下复查。分位数排除孤立噪点。
    extent = max(arm.fingertip_reach, tcp[2] - np.quantile(load[:, 2], 0.025))
    low = load[load[:, 2] < tcp[2] - 0.5 * extent]
    footprint = low if len(low) >= 15 else load
    fixed = fixed[(fixed[:, 2] < tcp[2]) & (np.linalg.norm(fixed[:, :2] - tcp[:2], axis=1) < 0.16)]
    close = cKDTree(footprint[:, :2]).query(fixed[:, :2])[0] < 0.012
    _, across, width = ((fixed - tcp) @ rotation).T
    fingers = (abs(across) < arm.open_half_span) & (abs(width) < arm.finger_half_width)
    return min(
        (
            float(tcp[2] - reach - np.quantile(fixed[area, 2], 0.98))
            for area, reach in ((close, extent), (fingers, arm.fingertip_reach))
            if area.sum() >= 20
        ),
        default=None,
    )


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
