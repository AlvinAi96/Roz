"""从可见物体截面估计可夹取方向，适用于有足够边界和高度证据的实体。"""

import math

import numpy as np


def _pose(center, top, insertion, angle, opening, gripper, evidence):
    q = [0.0, math.cos(angle / 2), math.sin(angle / 2), 0.0]
    return dict(
        required_opening_m=opening,
        grasp_pose=dict(
            frame="base", position=[*center.tolist(), float(top - insertion)], quaternion_wxyz=q
        ),
        approach_pose=dict(
            frame="base",
            position=[*center.tolist(), float(top + gripper["approach_offset_m"])],
            quaternion_wxyz=q,
        ),
        contact_evidence=evidence,
        grasp_status="NOT_CHECKED",
    )


def _visible_outline(upper, top, insertion, principal, gripper):
    """只提出可见顶面边界支持的角度，接触需独立核对。"""
    candidates = []
    center = np.median(upper, axis=0)
    for angle in (principal, principal + np.pi / 2, principal + np.pi / 4, principal - np.pi / 4):
        axis = np.array([math.cos(angle), math.sin(angle)])
        coordinates = (upper - center) @ axis
        low, high = np.quantile(coordinates, [0.02, 0.98])
        width = float(high - low)
        if width < 0.010 or width + 0.010 > gripper["maximum_opening_m"]:
            continue
        if min((coordinates < low + 0.006).sum(), (coordinates > high - 0.006).sum()) < 6:
            continue
        candidates.append(
            _pose(
                center + axis * (low + high) / 2,
                top,
                insertion,
                angle,
                width + 0.010,
                gripper,
                "visible_top_outline",
            )
        )
    return candidates


def _local_rim(upper, top, gripper):
    """局部凸缘须有内外边界及连续切向支撑。只使用带有可见缺口的横截面。"""
    from scipy.spatial import ConvexHull, QhullError

    center = np.median(upper, axis=0)
    try:
        outline = upper[ConvexHull(upper).vertices]
    except QhullError:
        return []
    candidates = []
    values = np.linspace(0, len(outline) - 1, min(len(outline), 12), dtype=int)
    for edge in outline[values]:
        delta = edge - center
        radius = np.linalg.norm(delta)
        if radius < 0.02:
            continue
        axis = delta / radius
        tangent = np.array([-axis[1], axis[0]])
        local = (upper - edge) @ np.column_stack((axis, tangent))
        band = local[np.abs(local[:, 1]) <= 0.010, 0]
        if len(band) < 24:
            continue
        occupied = np.unique(np.floor(band / 0.002).astype(int))
        strips = np.split(occupied, np.flatnonzero(np.diff(occupied) > 3) + 1)
        strip = strips[-1]
        if len(strips) < 2 or len(strip) < 3:
            continue
        low, high = (strip[0] * 0.002, (strip[-1] + 1) * 0.002)
        width = float(high - low)
        if not 0.006 <= width <= 0.025:
            continue
        edge_band = local[
            (local[:, 0] >= low) & (local[:, 0] <= high) & (np.abs(local[:, 1]) <= 0.01)
        ]
        if len(edge_band) < 12 or np.ptp(edge_band[:, 1]) < 0.012:
            continue
        theta = math.atan2(axis[1], axis[0])
        pose = _pose(
            edge + axis * (low + high) / 2,
            top,
            0.004,
            theta,
            width + 0.008,
            gripper,
            "visible_local_rim",
        )
        pose["bilateral_support_m"] = _rim_bilateral_span(local, low, high)
        candidates.append(pose)
    return candidates


def _rim_bilateral_span(local, low, high):
    """统计内外侧在同一段切向位置连续可见的长度。"""
    radial, tangent = local.T
    window = np.abs(tangent) <= 0.010
    inward = tangent[window & (np.abs(radial - low) <= 0.004)]
    outward = tangent[window & (np.abs(radial - high) <= 0.004)]
    cell = 0.002
    common = np.intersect1d(np.floor((inward + 0.010) / cell), np.floor((outward + 0.010) / cell))
    spans = np.split(common, np.flatnonzero(np.diff(common) > 1) + 1)
    return cell * max(map(len, spans))


def local_support_height(frame, item, points):
    """从掩码框外的邻域找水平支撑证据，仅用于为薄物体提议夹取高度。"""
    from roz.tools.perception.common.measurement import visible_points

    depth = frame["depth"]
    if depth is None:
        return None
    y_size, x_size = depth.shape
    x0, y0, x1, y1 = item["bbox_xyxy"]
    margin = min(36, max(10, max(x1 - x0, y1 - y0) // 2))
    mask = np.zeros(depth.shape, dtype=bool)
    mask[
        max(0, y0 - margin) : min(y_size, y1 + margin),
        max(0, x0 - margin) : min(x_size, x1 + margin),
    ] = True
    mask[max(0, y0 - 2) : y1 + 2, max(0, x0 - 2) : x1 + 2] = False
    if not mask.any():
        return None
    _, visible = visible_points(mask, depth, frame["metadata"]["calibration"], min_fraction=0.2)
    if visible is None:
        return None
    return fit_local_support(visible, points)


def fit_local_support(visible, target):
    """在目标周围从多个方向获得同一高度的实测邻域，才补足可见高度。"""
    edges = np.quantile(target[:, :2], [0.02, 0.98], axis=0)
    center = edges.mean(axis=0)
    top = np.quantile(target[:, 2], 0.97)
    distance = np.maximum(edges[0] - visible[:, :2], visible[:, :2] - edges[1])
    nearby = (
        (distance.max(axis=1) <= 0.05)
        & (visible[:, 2] <= top - 0.008)
        & (visible[:, 2] >= top - 0.07)
    )
    points = visible[nearby]
    if len(points) < 48:
        return None
    levels, counts = np.unique(np.round(points[:, 2] / 0.004), return_counts=True)
    height = levels[counts.argmax()] * 0.004
    surface = points[np.abs(points[:, 2] - height) <= 0.005]
    quadrants = (surface[:, 0] > center[0]) * 2 + (surface[:, 1] > center[1])
    if len(surface) < 48 or (np.bincount(quadrants, minlength=4) >= 6).sum() < 3:
        return None
    return float(np.median(surface[:, 2]))


def surface_grasps(points, gripper, support_height=None):
    """按局部截面的主轴生成候选，要求两侧有可见的支撑点。"""
    if not gripper or gripper.get("closing_axis") != "grip site local X":
        raise ValueError("缺少兼容平行夹爪的标定")
    if len(points) < 48 or not np.isfinite(points).all():
        raise ValueError("目标三维表面不足")
    low, top = np.quantile(points[:, 2], [0.02, 0.97])
    visible_height = float(top - low)
    support_clearance = None if support_height is None else float(top - support_height)
    height = max(visible_height, support_clearance or 0)
    if visible_height < 0.018 and (support_clearance is None or support_clearance < 0.011):
        raise ValueError("可见高度不足以给指腹留出支撑面间距")
    insertion = min(height * 0.35, gripper["assumed_top_insertion_m"])
    band = points[np.abs(points[:, 2] - (top - insertion)) < 0.007, :2]
    upper = points[np.abs(points[:, 2] - top) < 0.006, :2]
    if len(band) < 24 and len(upper) < 32:
        raise ValueError("缺少接触高度和顶面附近的可见截面")
    observed_section = len(band) >= 24 and visible_height >= 0.018
    extent = band if observed_section or len(upper) < 32 else upper
    _, axes = np.linalg.eigh(np.cov(extent.T))
    origin = np.median(extent, axis=0)
    major = axes[:, 1]
    principal = math.atan2(major[1], major[0])
    poses = []
    for angle in (principal, principal + np.pi / 2, principal + np.pi / 4, principal - np.pi / 4):
        if not observed_section:
            break
        closing = np.array([math.cos(angle), math.sin(angle)])
        transverse = np.array([-closing[1], closing[0]])
        local = (band - origin) @ np.column_stack((closing, transverse))
        left, right = np.quantile(local[:, 0], [0.02, 0.98])
        width = float(right - left)
        slab = np.abs(local[:, 1] - np.median(local[:, 1])) < 0.012
        if width < 0.010 or width + 0.008 > gripper["maximum_opening_m"]:
            continue
        if (
            min(
                (slab & (local[:, 0] < left + 0.004)).sum(),
                (slab & (local[:, 0] > right - 0.004)).sum(),
            )
            < 3
        ):
            continue
        center = origin + closing * (left + right) / 2 + transverse * np.median(local[:, 1])
        poses.append(
            _pose(
                center, top, insertion, angle, width + 0.008, gripper, "visible_bilateral_section"
            )
        )
    if not poses and len(upper) >= 32:
        poses = _visible_outline(upper, top, insertion, principal, gripper)
        if not poses:
            poses = _local_rim(upper, top, gripper)
    if not poses:
        raise ValueError("没有同时满足指间宽度和两侧可见性的夹取截面")
    if support_clearance is not None and support_clearance < 0.035:
        # 薄物体接近承托面时，另给更浅的接触高度，保留独立的碰撞预检。
        # 指腹有长度，夹爪参考点位于物体顶面附近仍可能形成有效夹持。
        shallow = []
        for candidate in poses:
            if candidate["contact_evidence"] != "visible_top_outline":
                continue
            grasp = candidate["grasp_pose"]
            position = grasp["position"]
            rise = min(0.005, support_clearance * 0.25)
            shallow.append(
                {
                    **candidate,
                    "contact_evidence": "supported_edge_clearance",
                    "grasp_pose": {**grasp, "position": [*position[:2], float(top + rise)]},
                }
            )
        poses = shallow + poses
    return {
        "geometry": "surface",
        "visible_height_m": visible_height,
        "top_base_m": float(top),
        "band_points": len(band),
        "support_clearance_m": support_clearance,
    }, poses
