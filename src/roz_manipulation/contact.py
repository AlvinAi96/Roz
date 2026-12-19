"""公开深度的支撑平面、局部夹持截面和空间关系估计。"""

import numpy as np
from .perception import cloud


def table(camera):
    """要求水平主峰覆盖足够像素、多个空间分区，不能只看到一小块。"""
    shape = camera["rgb"].shape[:2]
    points = cloud(camera, np.ones(shape, bool))
    z = points[:, 2]
    peaks, counts = np.unique(np.round(z, 2), return_counts=True)
    flat = points[np.abs(z - peaks[counts.argmax()]) < 0.007]
    if len(flat) < 0.24 * np.prod(shape) or np.any(np.ptp(flat[:, :2], axis=0) < [0.45, 0.25]):
        return None
    if len(np.unique(np.floor(flat[:, :2] / 0.1), axis=0)) < 15:
        return None
    return round(float(np.median(flat[:, 2])), 4)


def sections(points, axis, opening):
    """按局部横截面宽度、可见两侧高度差和截面填充率排序。"""
    if axis is None or len(points) < 50:
        return []
    a = np.deg2rad(axis)
    basis = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    uv = points[:, :2] @ basis
    lo, hi = np.percentile(uv[:, 0], [5, 95])
    out = []
    for u in np.linspace(lo, hi, 7)[1:-1]:
        mask = abs(uv[:, 0] - u) < 0.011
        v = uv[mask, 1]
        if len(v) < 15:
            continue
        l, r = np.percentile(v, [3, 97])
        width = r - l
        if not 0.012 < width < opening - 0.006:
            continue
        z = points[mask, 2]
        ends = [
            np.percentile(side, 85) for side in (z[v <= l + 0.2 * width], z[v >= r - 0.2 * width])
        ]
        height = np.percentile(z, 90)
        filled = np.mean(np.histogram(v, bins=6, range=(l, r))[0] > 0)
        score = (
            filled
            - abs(ends[0] - ends[1]) / 0.05
            - width / opening * 0.3
            - abs(u - (lo + hi) / 2) * 2
        )
        xy = basis @ [u, (l + r) / 2]
        out.append(
            (
                float(score),
                np.r_[xy, height - min(0.035, width * 0.5), (axis + 90) % 180].round(4).tolist(),
                round(float(width), 4),
            )
        )
    return sorted(out, reverse=True)


def alignment(points):
    """两对相对边界点与目标端点，计算开口中心到目标的修正量及投影余量。"""
    p = np.asarray(points, dtype=float)
    if p.shape != (5, 3) or not np.isfinite(p).all():
        raise ValueError("需要五个有效深度点")
    a, b, c, d, t = p
    edges = np.array([b - a, d - c])
    lengths = np.linalg.norm(edges, axis=1)
    if min(lengths) < 0.008 or max(lengths) > 0.3 or np.linalg.norm(a + b - c - d) > 0.04:
        raise ValueError("边界不一致，请换视角")
    axes = edges / lengths[:, None]
    if abs(axes[0] @ axes[1]) > 0.55:
        raise ValueError("请选两组近似正交的对边")
    normal = np.cross(*axes)
    normal /= np.linalg.norm(normal)
    delta = t - p[:4].mean(axis=0)
    margin = lengths / 2 - abs(axes @ delta)
    return dict(
        delta=delta.round(4).tolist(),
        margin=margin.round(4).tolist(),
        normal=normal.round(4).tolist(),
        plane_distance=round(float(delta @ normal), 4),
        aligned=bool(min(margin) > 0.004 and abs(delta @ normal) < 0.035),
    )


def paired_slots(center, span, forward):
    """按成对物体的朝向定义左右，在容器短轴的两半居中。"""
    center = np.asarray(center, float)
    axis = np.asarray(forward, float)
    if axis.shape != (2,) or not np.isfinite(axis).all() or np.linalg.norm(axis) < 1e-5:
        raise ValueError("提供水平朝向向量")
    axis /= np.linalg.norm(axis)
    offset = np.array([-axis[1], axis[0]]) * min(span[:2]) / 4
    return {
        s: (center[:2] + sign * offset).round(4).tolist()
        for s, sign in (("left", 1), ("right", -1))
    }


def rim_bounds(camera, mask, obj):
    """仅在上沿未截断、四边都有深度且中央凹陷时提供矩形口估计。"""
    from .perception import cloud

    if obj["span"][2] < 0.025 or obj["axis"] is None:
        return None
    points = cloud(camera, mask, erode=False)
    z = np.percentile(points[:, 2], 97)
    keep = abs(points[:, 2] - z) < 0.008
    top = points[keep]
    if len(top) < 80:
        return None
    ext = camera["extrinsic_cv"]
    uv = camera["intrinsic_cv"] @ (ext[:3, :3] @ top.T + ext[:3, 3:4])
    uv = uv[:2] / uv[2]
    if np.any(uv < 0.5) or np.any(uv.T >= np.array(mask.shape[::-1]) - 1.5):
        return None
    a = np.deg2rad(obj["axis"])
    axes = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    xy = top[:, :2] @ axes
    lo, hi = np.percentile(xy, [1, 99], axis=0)
    if min(hi - lo) < 0.05 or np.any((hi - lo) < np.array(obj["span"][:2]) * 0.83):
        return None
    bins = np.histogram2d(*xy.T, bins=6, range=np.stack([lo, hi], axis=1))[0]
    if bins[1:-1, 1:-1].sum() > 0.05 * len(top):
        return None
    for side in [bins[0], bins[-1], bins[:, 0], bins[:, -1]]:
        if np.count_nonzero(side[1:-1]) < 2 or min(side[0], side[-1]) < 3:
            return None
    return dict(
        center=np.r_[axes @ ((lo + hi) / 2), z].round(4).tolist(), span=(hi - lo).round(4).tolist()
    )
