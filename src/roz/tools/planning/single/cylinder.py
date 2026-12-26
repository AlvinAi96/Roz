"""直立圆罐的几何假设。输入仅限当前分支的可见点云和已声明的夹爪参数。"""

import math


def fit_rim(points):
    """取最高一圈的水平截面，拟合圆并检查残差、可见角度及高度。"""
    import numpy as np

    points = np.asarray(points, dtype=float)
    if (
        points.ndim != 2
        or points.shape[1] != 3
        or len(points) < 32
        or not np.isfinite(points).all()
    ):
        raise ValueError("三维点不足或坐标无效")
    low, top = np.quantile(points[:, 2], [0.02, 0.98])
    rim = points[np.abs(points[:, 2] - top) <= 0.003, :2]
    if len(rim) < 16:
        raise ValueError("罐顶边缘可见点不足")
    # 以截面均值为原点，避免圆心坐标远大于半径。去掉偏离圆周的拉环等小区域后再拟合。
    origin = rim.mean(axis=0)
    xy = rim - origin
    keep = np.ones(len(xy), dtype=bool)
    for _ in range(3):
        sample = xy[keep]
        design = np.column_stack((2 * sample, np.ones(len(sample))))
        solution, _, rank, _ = np.linalg.lstsq(design, (sample**2).sum(axis=1), rcond=None)
        if rank < 3:
            raise ValueError("罐顶点接近直线，无法确定圆心")
        center = solution[:2]
        radii = np.linalg.norm(xy - center, axis=1)
        radius = np.median(radii[keep])
        residual = np.abs(radii - radius)
        keep = residual <= 0.003
        if keep.sum() < 16 or keep.mean() < 0.75:
            raise ValueError("圆周支持不足，请换视角确认目标形状")
    dx, dy = (xy[keep] - center).T
    angles = np.mod(np.arctan2(dy, dx), 2 * np.pi)
    sectors = np.count_nonzero(np.histogram(angles, bins=16, range=(0, 2 * np.pi))[0])
    gap = np.diff(np.r_[np.sort(angles), angles.min() + 2 * np.pi]).max()
    if sectors < 10 or gap > np.pi * 0.85:
        raise ValueError("可见圆弧不足，请从另一视角重新测量")
    rms = float(np.sqrt(np.mean(residual[keep] ** 2)))
    if radius < 0.007 or rms > min(0.002, 0.08 * radius):
        raise ValueError("圆周拟合误差过大或半径过小")
    return dict(
        center_base_m=[*(center + origin).tolist(), float(top)],
        diameter_m=float(2 * radius),
        visible_height_m=float(top - low),
        rms_m=rms,
        inliers=int(keep.sum()),
        rim_points=len(rim),
        max_gap_deg=math.degrees(gap),
    )


def top_grasps(fit, gripper):
    """夹爪局部 X 轴为闭合方向，局部 Z 轴朝下。预留两侧各 3 毫米开口。"""
    if not gripper or gripper.get("closing_axis") != "grip site local X":
        raise ValueError("没有兼容的夹爪标定")
    opening = fit["diameter_m"] + 0.006
    if opening > gripper["maximum_opening_m"]:
        raise ValueError("所需开口超过夹爪上限")
    height = fit["visible_height_m"]
    if height < 0.03:
        raise ValueError("可见高度不足，无法确认手指离开支撑面")
    x, y, z = fit["center_base_m"]
    # 按夹爪指垫到掌心的安装尺寸限制插入深度，避免掌心压到罐顶。
    depth = min(height * 0.4, gripper.get("assumed_top_insertion_m", 0.015))
    poses = []
    for degrees in (0, 45, 90, 135):
        half = math.radians(degrees) / 2
        orientation = [0.0, math.cos(half), math.sin(half), 0.0]

        def pose(at):
            return dict(frame="base", position=[x, y, at], quaternion_wxyz=orientation)

        poses.append(
            dict(
                yaw_deg=degrees,
                required_opening_m=opening,
                grasp_pose=pose(z - depth),
                approach_pose=pose(z + gripper["approach_offset_m"]),
                grasp_status="NOT_CHECKED",
            )
        )
    return poses


def reverse_fingers(pose):
    """以抓取轴法向旋转半圈，交换对称夹指所在的两侧。"""
    reversed_pose = {**pose}
    if "yaw_deg" in pose:
        reversed_pose["yaw_deg"] = (pose["yaw_deg"] + 180) % 360
    for key in ("grasp_pose", "approach_pose"):
        w, x, y, z = pose[key]["quaternion_wxyz"]
        reversed_pose[key] = {**pose[key], "quaternion_wxyz": [-z, y, -x, w]}
    return reversed_pose


def expand_approaches(poses, gripper, fit):
    """同一接触位置可比较较短的接近段及对称夹爪的反向腕姿。"""
    offset = gripper["maximum_opening_m"]
    original = []
    if fit.get("support_clearance_m") is not None:
        raised = {
            tuple(pose["grasp_pose"]["quaternion_wxyz"]): pose["grasp_pose"]["position"][2]
            for pose in poses
            if pose.get("contact_evidence") == "supported_edge_clearance"
        }
        for pose in poses:
            target = pose["grasp_pose"]
            high = raised.get(tuple(target["quaternion_wxyz"]))
            if pose.get("contact_evidence") == "visible_top_outline" and high is not None:
                x, y, low = target["position"]
                original.append(
                    {
                        **pose,
                        "contact_evidence": "supported_mid_clearance",
                        "grasp_pose": {**target, "position": [x, y, (low + high) / 2]},
                    }
                )
    original.extend(poses)
    shorter = []
    if fit.get("support_clearance_m") is not None and offset < gripper["approach_offset_m"]:
        for pose in original:
            approach = pose["approach_pose"]
            position = [*approach["position"][:2], fit["top_base_m"] + offset]
            shorter.append({**pose, "approach_pose": {**approach, "position": position}})
    candidates = shorter + original
    if gripper.get("symmetric_fingers"):
        candidates += [reverse_fingers(pose) for pose in candidates]
    return candidates


def grasp_candidates(session, candidate_id, geometry="auto", *, expanded=False):
    """验证点云来源和时效。生成候选不会检查可达性或推进环境。"""

    if not isinstance(candidate_id, str) or geometry not in {"auto", "cylinder", "surface"}:
        raise ValueError("需要测量返回的候选编号")
    result = dict(status="UNKNOWN", candidate_id=candidate_id, candidates=[])
    try:
        item = session.measurements.for_planning(candidate_id)
        result["obs_id"] = item["obs_id"]
        from roz.tools.perception.common.measurement import read_points

        from roz.tools.planning.single.surface_grasp import local_support_height, surface_grasps

        points = read_points(session, item)
        gripper = getattr(session.backend, "grasp_prior", None)
        fit = None
        if geometry != "surface":
            try:
                fit = {**fit_rim(points), "geometry": "cylinder"}
                poses = top_grasps(fit, gripper)
            except ValueError:
                if geometry == "cylinder":
                    raise
                fit = None
        if fit is None:
            try:
                fit, poses = surface_grasps(points, gripper)
            except ValueError:
                frame = session.measurements.current(item["obs_id"])
                support = local_support_height(frame, item, points)
                if support is None:
                    raise
                fit, poses = surface_grasps(points, gripper, support_height=support)
        result["fit"] = fit
        if expanded:
            poses = expand_approaches(poses, gripper, fit)
        for pose in poses:
            pose["grasp_pose"]["candidate_id"] = candidate_id
            if fit["geometry"] == "surface":
                pose["grasp_pose"]["geometry"] = "surface"
        result.update(
            status="PASS", reason="已生成几何候选，仍需检查可达性和碰撞", candidates=poses
        )
    except ValueError as exc:
        result["reason"] = str(exc)
    except OSError:
        result["reason"] = "无法读取候选点云，请重新观测"
    kind = (
        "surface_grasps"
        if result.get("fit", {}).get("geometry") == "surface"
        else "cylinder_grasps"
    )
    event = session.event(kind, proposal=result)
    return {**result, "evidence_event": event["id"]}
