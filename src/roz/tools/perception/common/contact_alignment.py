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
    if np.linalg.norm(long_axis) < 0.85:
        raise ValueError("细长部件方向与相邻平面不一致")
    long_axis /= np.linalg.norm(long_axis)
    return tip, normal, long_axis


def propose_contact_alignment(runtime, part_event, support_event, phase="approach"):
    """两块同帧可见选区生成世界系接近候选与测得的面法向。"""
    import numpy as np
    from scipy.spatial.transform import Rotation

    from roz.tools.planning.single.approach import read_current_region
    from roz.tools.perception.common.target_identity import maximum_gripper_opening

    if phase not in ("approach", "engage"):
        raise ValueError("接触朝向阶段需要 approach 或 engage")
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

    def orientation_pair(degrees):
        angle = np.deg2rad(degrees)
        forward = -normal * np.cos(angle) - cross_axis * np.sin(angle)
        for sign in (1, -1):
            closing = sign * np.cross(long_axis, forward)
            tangent = np.cross(forward, closing)
            quat = Rotation.from_matrix(np.column_stack((closing, tangent, forward))).as_quat()
            orientation = dict(frame="world", quaternion_wxyz=quat[[3, 0, 1, 2]].tolist())
            width = float(np.ptp(np.quantile(part_points @ closing, [0.05, 0.95])))
            yield dict(
                approach_pose=dict(**orientation, position=(center - 0.075 * forward).tolist()),
                contact_pose=dict(**orientation, position=center.tolist()),
                tilt_degrees=degrees,
                visible_jaw_span_m=width,
            )

    candidates = [pose for degrees in (0, 25, -25) for pose in orientation_pair(degrees)]
    aperture = None
    if phase == "engage":
        quaternion = part.get("proprioception", {}).get("eef_quaternion_wxyz")
        maximum = maximum_gripper_opening(runtime)
        if not quaternion or maximum is None:
            return dict(status="UNKNOWN", reason="夹持入位需要当前末端朝向和夹爪开度标定")
        candidates, aperture = select_engagement(
            candidates,
            orientation_pair,
            center,
            normal,
            long_axis,
            cross_axis,
            part_points,
            quaternion,
            maximum,
        )
        if not candidates:
            return dict(status="UNKNOWN", reason="夹爪开度不足，未得到有余量的夹持入位候选")
    result = dict(
        status="PASS",
        candidates=candidates,
        outward_normal_world=normal.tolist(),
        long_axis_world=long_axis.tolist(),
        visible_contact_center_world_m=center.tolist(),
        source_events=[part_event, support_event],
        reason="可见几何支持接近朝向；可达性、接触与后续位移仍需核对",
    )
    if phase == "engage":
        result.update(phase=phase, suggested_opening_m=aperture)
    result["evidence_event"] = runtime.event("contact_alignment", result=result)["id"]
    return result


def select_engagement(
    candidates, orientation_pair, center, normal, long_axis, cross_axis, points, quaternion, maximum
):
    """围绕实际腕部朝向，比较中间倾角及可见长轴上的不同入位点。"""
    import numpy as np

    def closeness(candidate):
        return abs(np.dot(candidate["contact_pose"]["quaternion_wxyz"], quaternion))

    nominal = max(candidates, key=closeness)["tilt_degrees"]
    tilts = (nominal * 0.7, nominal) if nominal else (0, 7.5, -7.5)
    directions = [max(orientation_pair(tilt), key=closeness) for tilt in tilts]
    opening = max(option["visible_jaw_span_m"] for option in directions) + 0.032
    if opening >= maximum - 0.006:
        return [], None
    spacing = 0.15 * np.ptp(np.quantile(points @ long_axis, [0.05, 0.95]))
    cross_offset = 0.25 * np.ptp(np.quantile(points @ cross_axis, [0.05, 0.95]))
    front = center + 0.006 * normal - cross_offset * cross_axis
    choices = []
    for offset in (0, -spacing, spacing):
        for orientation in directions:
            # 沿实测长轴轻微换抓点，外侧净空与可行性由正常运动规划决定。
            pose = {
                **orientation["contact_pose"],
                "position": (front + offset * long_axis).tolist(),
            }
            choices.append({**orientation, "contact_pose": pose})
    return choices[:6], float(opening)
