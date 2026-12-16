"""由当前可见突出部和相邻平面估计夹取朝向，不使用场景资产。"""


def contact_geometry(part, support):
    """从细长部件和平面取正交坐标轴，法向指向实测突出部。"""
    import numpy as np

    if min(len(part), len(support)) < 32:
        raise ValueError("部件及相邻表面都需有足够的可见深度")
    tip, face = np.median(part, axis=0), np.median(support, axis=0)
    _, part_singular, part_axes = np.linalg.svd(part - tip, full_matrices=False)
    _, face_singular, face_axes = np.linalg.svd(support - face, full_matrices=False)
    if (
        part_singular[0] < 1.6 * part_singular[1]
        or face_singular[1] <= 0.004
        or face_singular[2] > 0.2 * face_singular[1]
    ):
        raise ValueError("选区未呈现清晰的细长部件和相邻平面")
    normal = face_axes[-1]
    projection = float((tip - face) @ normal)
    if not 0.005 <= abs(projection) <= 0.10:
        raise ValueError("部件未与相邻平面形成足够的可见突出")
    normal = normal if projection > 0 else -normal
    long_axis = part_axes[0] - (part_axes[0] @ normal) * normal
    if np.linalg.norm(long_axis) < .85:
        raise ValueError("细长部件方向与相邻平面不一致")
    long_axis /= np.linalg.norm(long_axis)
    return tip, normal, long_axis


def propose_contact_alignment(runtime, part_event, support_event):
    """两块同帧可见选区生成世界系接近候选与测得的面法向。"""
    import numpy as np
    from scipy.spatial.transform import Rotation

    from roz.tools.approach import read_current_region

    if runtime.access.privileged or runtime.access.sensors != "rgbd":
        return dict(status="UNKNOWN", reason="接触朝向估计需要非特权 RGB-D 模式")
    try:
        part, part_points = read_current_region(runtime, part_event)
        support, support_points = read_current_region(runtime, support_event)
        if part["capture_id"] != support["capture_id"] or part_event == support_event:
            raise ValueError("独立的部件与平面选区须来自同一画面")
        tip, normal, long_axis = contact_geometry(part_points, support_points)
    except (ValueError, OSError) as exc:
        return dict(status="UNKNOWN", reason=str(exc))
    cross_axis = np.cross(long_axis, normal)
    if cross_axis[2] < 0:
        cross_axis = -cross_axis
    depth_extent = np.ptp(part_points @ normal)
    center = tip - np.clip(depth_extent / 2, 0.002, 0.010) * normal
    candidates = []
    for degrees in (0, 25, -25):
        angle = np.deg2rad(degrees)
        forward = -normal * np.cos(angle) - cross_axis * np.sin(angle)
        for sign in (1, -1):
            closing = sign * np.cross(long_axis, forward)
            tangent = np.cross(forward, closing)
            quat = Rotation.from_matrix(np.column_stack((closing, tangent, forward))).as_quat()
            orientation = dict(frame="world", quaternion_wxyz=quat[[3, 0, 1, 2]].tolist())
            width = float(np.ptp(np.quantile(part_points @ closing, [0.05, 0.95])))
            candidates.append(dict(
                approach_pose=dict(**orientation, position=(center - 0.075 * forward).tolist()),
                contact_pose=dict(**orientation, position=center.tolist()),
                tilt_degrees=degrees,
                visible_jaw_span_m=width,
            ))
    result = dict(
        status="PASS", candidates=candidates, outward_normal_world=normal.tolist(),
        long_axis_world=long_axis.tolist(), visible_contact_center_world_m=center.tolist(),
        source_events=[part_event, support_event],
        reason="可见几何支持接近朝向；可达性、接触与后续位移仍需核对",
    )
    result["evidence_event"] = runtime.event("contact_alignment", result=result)["id"]
    return result
