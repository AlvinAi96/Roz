"""从可见物体截面估计可夹取方向，适用于有足够边界和高度证据的实体。"""

import math

import numpy as np


def surface_grasps(points, gripper):
    """按局部截面的主轴生成候选，要求两侧有可见的支撑点。"""
    if not gripper or gripper.get("closing_axis") != "grip site local X":
        raise ValueError("缺少兼容平行夹爪的标定")
    if len(points) < 48 or not np.isfinite(points).all():
        raise ValueError("目标三维表面不足")
    low, top = np.quantile(points[:, 2], [0.02, 0.97])
    height = float(top - low)
    if height < 0.018:
        raise ValueError("可见高度不足以给指腹留出支撑面间距")
    insertion = min(height * 0.35, gripper["assumed_top_insertion_m"])
    band = points[np.abs(points[:, 2] - (top - insertion)) < 0.007, :2]
    if len(band) < 24:
        raise ValueError("缺少接触高度附近的可见截面")
    _, axes = np.linalg.eigh(np.cov(band.T))
    origin = np.median(band, axis=0)
    major = axes[:, 1]
    principal = math.atan2(major[1], major[0])
    poses = []
    for angle in (principal, principal + np.pi / 2, principal + np.pi / 4, principal - np.pi / 4):
        closing = np.array([math.cos(angle), math.sin(angle)])
        transverse = np.array([-closing[1], closing[0]])
        local = (band - origin) @ np.column_stack((closing, transverse))
        left, right = np.quantile(local[:, 0], [0.02, 0.98])
        width = float(right - left)
        slab = np.abs(local[:, 1] - np.median(local[:, 1])) < 0.012
        if width < 0.010 or width + 0.008 > gripper["maximum_opening_m"]:
            continue
        if min((slab & (local[:, 0] < left + 0.004)).sum(),
               (slab & (local[:, 0] > right - 0.004)).sum()) < 3:
            continue
        center = origin + closing * (left + right) / 2 + transverse * np.median(local[:, 1])
        q = [0.0, math.cos(angle / 2), math.sin(angle / 2), 0.0]
        poses.append(dict(
            required_opening_m=width + 0.008,
            grasp_pose=dict(frame="base", position=[*center.tolist(), float(top - insertion)], quaternion_wxyz=q),
            approach_pose=dict(frame="base", position=[*center.tolist(), float(top + gripper["approach_offset_m"])], quaternion_wxyz=q),
            grasp_status="NOT_CHECKED",
        ))
    if not poses:
        raise ValueError("没有同时满足指间宽度和两侧可见性的夹取截面")
    return {"geometry": "surface", "visible_height_m": height, "top_base_m": float(top),
            "band_points": len(band)}, poses
