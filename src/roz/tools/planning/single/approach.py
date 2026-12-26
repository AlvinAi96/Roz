"""只对本次测得并选定的竖直抓取生成直线下探路径。"""

import math


def contact_region(runtime, hardware, target, *, approach=None):
    """重新核对候选和位姿。调用者不能自行指定接触区域或扩大豁免范围。"""
    from roz.tools.planning.single.cylinder import grasp_candidates
    from roz.functions.kinematics.pose_ik import world_target

    cid = target["candidate_id"]
    result = grasp_candidates(runtime, cid, geometry=target.get("geometry", "auto"), expanded=True)
    if result["status"] != "PASS":
        raise ValueError("抓取位姿已失效或被修改")
    choice = next(
        (
            p
            for p in result["candidates"]
            if p["grasp_pose"] == target and (approach is None or p["approach_pose"] == approach)
        ),
        None,
    )
    if choice is None:
        raise ValueError("抓取位姿已失效或被修改")
    fit = result["fit"]
    if fit["geometry"] == "surface":
        top, _, _ = world_target(
            hardware, {**target, "position": [*target["position"][:2], fit["top_base_m"]]}
        )
        height = max(fit["visible_height_m"], fit.get("support_clearance_m") or 0)
        return dict(
            candidate_id=cid,
            top_world=top.tolist(),
            height=height,
            contact_evidence=choice.get("contact_evidence"),
            required_opening_m=choice["required_opening_m"],
        )
    top, _, _ = world_target(hardware, {**target, "position": fit["center_base_m"]})
    return dict(
        candidate_id=cid,
        top_world=top.tolist(),
        radius=fit["diameter_m"] / 2,
        height=fit["visible_height_m"],
    )


def bind_contact(world, runtime, region):
    """只为实际落在目标掩码附近的测量点建立接触许可，点云与候选编号一起固定。"""

    import numpy as np
    from scipy.spatial import cKDTree

    world.contact_region = region
    if not region:
        return
    if "grip_patch_local" in region:
        h = world.hardware
        position, rotation, _ = h.evaluate(h.current_q)
        points = np.asarray(region["grip_patch_local"]) @ rotation.T + position
        # 只绑定本次障碍图中与夹指内原选可见局部重合的实测点。
        near = np.flatnonzero(np.max(np.abs(world.points - position), axis=1) <= 0.028)
        world.contact_points = np.zeros(len(world.points), dtype=bool)
        world.contact_points[near] = cKDTree(points).query(world.points[near])[0] <= 0.003
        return
    item = runtime.measurements.candidates[region["candidate_id"]]
    from roz.tools.perception.common.measurement import read_points

    pts = read_points(runtime, item)
    h = world.hardware
    observed = pts @ h.data.xmat[1].reshape(3, 3).T + h.data.xpos[1]
    delta = world.points - region["top_world"]
    near = (delta[:, 2] <= 0.003) & (delta[:, 2] >= -region["height"])
    if "radius" in region:
        near &= np.linalg.norm(delta[:, :2], axis=1) <= region["radius"] + 0.01
    world.contact_points = np.zeros(len(delta), dtype=bool)
    ids = np.flatnonzero(near)
    # 同一表面在不同视角有少量采样差，按已验证的跨视角 3 毫米阈值匹配。
    nearest = cKDTree(observed).query(world.points[ids])[0]
    world.contact_points[ids] = nearest <= 0.003
    if region.get("visual_jaw_margin_probe"):
        # 临边点需要当前目标表面支持，其他实测障碍沿用完整余量。
        world.visual_jaw_points = np.zeros(len(delta), dtype=bool)
        world.visual_jaw_points[ids] = nearest <= 0.008


def read_current_region(runtime, measurement_event):
    """校验本次选区来源、场景版本和原始点云摘要。"""
    import hashlib
    import io

    import numpy as np

    if type(measurement_event) is not int:
        raise ValueError("需提供本轮 RGB-D 选区的证据编号")
    measured = runtime.sensing.measurements.get(measurement_event)
    if (
        not measured
        or measured["status"] != "PASS"
        or measured["scene_revision"] != runtime.scene_revision
        or measured["branch"] != runtime.branch
        or "bbox_xyxy" not in measured.get("quality", {})
    ):
        raise ValueError("需在当前画面标出可见局部")
    file = runtime.records.root / measured["artifacts"]["points_world"]
    data = file.read_bytes()
    if hashlib.sha256(data).hexdigest() != measured["sha256"]["points_world.npy"]:
        raise ValueError("接触点云与当前测量摘要不一致")
    return measured, np.load(io.BytesIO(data), allow_pickle=False)


def grip_patch(runtime, hardware, measurement_event):
    """从当前 ROI 提取指间实测局部，姿态与开度由机械臂编码器确认。"""
    import numpy as np

    from roz.tools.action.single.gripper import width
    from roz.tools.perception.common.target_identity import maximum_gripper_opening

    _, points = read_current_region(runtime, measurement_event)
    observation = runtime.access.observation(runtime.backend.observe(), runtime.meta["instruction"])
    opening, maximum = width(observation), maximum_gripper_opening(runtime)
    if opening is None or maximum is None or not 0.004 <= opening < maximum - 0.005:
        raise ValueError("缺少当前双指非闭空夹持的开度证据")
    position, rotation, _ = hardware.evaluate(hardware.current_q)
    local = (points - position) @ rotation
    contact = local[
        (np.abs(local[:, 0]) <= opening / 2 + 0.002) & (np.linalg.norm(local, axis=1) <= 0.025)
    ]
    if len(contact) < 16:
        raise ValueError("当前选区没有足够的可见指间表面")
    return dict(
        grip_patch_local=contact.tolist(),
        grip_opening_m=opening,
        contact_measurement_event=measurement_event,
    )


def descent_near_goal(plan, execution):
    """只承接无接触报警且已进入终点容差邻域的真实下降。"""
    region = plan.get("contact_region") or {}
    return (
        bool(plan.get("target_pose") and region.get("candidate_id") and plan.get("waypoints"))
        and not region.get("grip_patch_local")
        and plan.get("held_profile") is None
        and plan.get("status") == "PASS"
        and plan.get("plan_id") == execution.get("plan_id")
        and execution.get("status") == "FAIL"
        and execution.get("stop_code") == "step_limit"
        and execution.get("actual_steps", 0) > 0
        and not execution.get("contacts")
        and 0 <= execution.get("final_joint_error_rad", float("inf")) <= 0.012
        and 0 <= execution.get("position_error_m", float("inf")) <= 0.003
        and 0 <= execution.get("orientation_error_rad", float("inf")) <= 0.02
    )


def descent_sensor_contact(plan, execution):
    """只从空爪下降的指部实测报警复核原路径，保留所有碰撞门槛。"""
    region = plan.get("contact_region") or {}
    contacts = execution.get("contacts") or ()
    return bool(
        plan.get("status") == "PASS"
        and plan.get("target_pose")
        and plan.get("waypoints")
        and region.get("candidate_id")
        and not region.get("grip_patch_local")
        and not plan.get("held_profile")
        and plan.get("plan_id") == execution.get("plan_id")
        and execution.get("status") == "FAIL"
        and execution.get("actual_steps", 0) > 0
        and contacts
        and all(
            contact.get("source") == "RGB-D 占用体素内实测点"
            and (contact.get("robot_geom") or "").startswith("gripper0_finger")
            for contact in contacts
        )
    )


def recheck_contact(runtime, original, current_id, target_pose):
    """保留预检过的夹取位置，新帧须重新测到同一局部接触面。"""
    import numpy as np
    from scipy.spatial import cKDTree

    from roz.tools.perception.common.measurement import read_points

    stored = runtime.measurements.candidates[original["candidate_id"]]
    current = runtime.measurements.for_planning(current_id)
    before, after = (read_points(runtime, item) for item in (stored, current))
    point = np.asarray(target_pose["position"])
    # 只在原抓点的 25 毫米邻域比较表面，远处相似物体的点不能充作接触证据。
    prior_patch = before[np.linalg.norm(before - point, axis=1) <= 0.025]
    now_patch = after[np.linalg.norm(after - point, axis=1) <= 0.025]
    if min(len(prior_patch), len(now_patch)) < 20:
        raise ValueError("新观测的原夹取位置有遮挡或局部表面不足")
    distances = cKDTree(prior_patch).query(now_patch)[0]
    common = now_patch[distances <= 0.003]
    if (
        len(common) < 20
        or len(common) < 0.5 * len(now_patch)
        or np.ptp(common, axis=0).max() < 0.009
    ):
        raise ValueError("预检夹取位置的新旧表面不一致")
    return {**original, "candidate_id": current_id, "verified_contact_points": int(len(common))}


def finger_contact(world, gid, index, distance):
    """只允许指腹内侧接近本段选定的罐身，掌心和其他连杆始终按完整余量检查。"""
    region = world.contact_region
    if not region or distance < -0.001:
        return False
    name = world.model.geom(gid).name
    if not name.startswith("gripper0_finger") or not name.endswith("_collision"):
        return False
    if region.get("visual_jaw_margin_probe") and distance >= 0 and world.visual_jaw_points[index]:
        return True
    if not world.contact_points[index]:
        return False
    point = world.points[index]
    h = world.hardware
    origin = h.data.site_xpos[h.site]
    axis = h.data.site_xmat[h.site].reshape(3, 3)[:, 0]
    side = (world.data.geom_xpos[gid] - origin) @ axis
    local = (point - origin) @ axis
    if abs(side) <= 1e-6:
        return False
    if 0 < local / side < 1:
        return True
    # 夹稳后的实测局部可在采样预测时掠过双指中面，仅处理指腹的余量冲突。
    return bool(
        "grip_patch_local" in region
        and name.endswith("_pad_collision")
        and distance >= 0
        and abs(local) < min(0.001, abs(side))
    )


def descend(address, model, target, guard, *, start_joints=None):
    """在当前姿态与目标间每隔不超过 10 毫米求一次逆解，不接受绕行。"""
    return vertical_path(address, model, target, guard, start_joints=start_joints)


def linear_path(address, model, target, guard, *, contact=None):
    """保持当前朝向，在实测障碍图上直线平移并逐段复核逆解与碰撞。"""
    import numpy as np

    from roz.functions.kinematics.solver import rotation_error
    from roz.functions.kinematics.pose_ik import inverse_kinematics, world_target

    hardware = model.hardware
    start, orientation, _ = hardware.evaluate(model.current_q)
    goal, requested, pose = world_target(hardware, target)
    length = float(np.linalg.norm(goal - start))
    if contact is None:
        contact = (model.world.contact_region or {}) if model.world is not None else {}
    limit = 0.06 if "grip_patch_local" in contact else 0.25
    if not 0 < length <= limit or np.linalg.norm(rotation_error(orientation, requested)) > 0.03:
        return dict(status="UNKNOWN", reason=f"直线位移须保持朝向，长度在 0 至 {limit} 米内")
    contacts = model.collisions(model.current_q)
    if contacts:
        return dict(
            status="FAIL",
            reason="直线位移起点存在实测碰撞或证据不足",
            collision_endpoint="start",
            contacts=contacts,
        )
    path = [model.current_q.tolist()]
    checked = getattr(model, "check_collisions", True)
    checks = int(checked)
    count = math.ceil(length / 0.01)
    for i in range(1, count + 1):
        guard()
        waypoint = dict(
            frame="world",
            position=(start + (goal - start) * (i / count)).tolist(),
            quaternion_wxyz=pose[:4],
        )
        solved = inverse_kinematics(address, hardware, waypoint, start=path[-1])
        if solved["status"] != "PASS":
            return solved
        a, b = np.array(path[-1]), np.asarray(solved["joints"])
        if np.max(np.abs(b - a)) > 0.12:
            return dict(status="UNKNOWN", reason="直线位移相邻逆解跳变")
        for q in np.linspace(a, b, 5)[1:] if checked else ():
            checks += 1
            contacts = model.collisions(q)
            if contacts:
                return dict(status="FAIL", reason="直线位移触发实测碰撞检查", contacts=contacts)
        path.append(b.tolist())
    return dict(
        status="PASS",
        method="PyRoki 定向直线平移",
        waypoints=path,
        collision_checks=checks,
        linear_distance_m=length,
        linear_axis_world=((goal - start) / length).tolist(),
    )


def vertical_path(address, model, target, guard, *, start_joints=None, lift=False):
    """保留原下降限制；试抬仅允许短距离直线上升。"""
    import numpy as np

    from roz.functions.kinematics.solver import rotation_error
    from roz.functions.kinematics.pose_ik import inverse_kinematics, world_target

    hardware = model.hardware
    initial = hardware.current_q.copy() if start_joints is None else np.asarray(start_joints)
    start, R, _ = hardware.evaluate(initial)
    goal, orientation, _ = world_target(hardware, target)
    dz = goal[2] - start[2]
    if (
        np.linalg.norm(start[:2] - goal[:2]) > 0.005
        or np.linalg.norm(rotation_error(R, orientation)) > 0.05
        or not (0 < dz <= 0.08 if lift else -0.25 <= dz < 0)
    ):
        return dict(
            status="UNKNOWN",
            reason="试抬须从当前夹爪姿态竖直上升"
            if lift
            else "请先对准同一朝向的接近位姿，再重新测量",
        )
    count = math.ceil(abs(dz) / 0.01)
    path = [initial.tolist()]
    checks = 0
    for i in range(1, count + 1):
        guard()
        xyz = target["position"].copy()
        xyz[2] -= dz * (1 - i / count)
        ik = inverse_kinematics(address, hardware, {**target, "position": xyz}, start=path[-1])
        if ik["status"] != "PASS":
            return ik
        a, b = np.array(path[-1]), np.asarray(ik["joints"])
        if np.max(np.abs(b - a)) > 0.12:
            return dict(status="UNKNOWN", reason="相邻逆解跳变，不能沿直线下降")
        for q in np.linspace(a, b, 5) if getattr(model, "check_collisions", True) else ():
            checks += 1
            contacts = model.collisions(q)
            if contacts:
                return dict(status="FAIL", reason="竖直路径与实测障碍或自身碰撞", contacts=contacts)
        path.append(b.tolist())
    return dict(
        status="PASS",
        method="PyRoki 竖直试抬" if lift else "PyRoki 竖直分段下降",
        waypoints=path,
        collision_checks=checks,
    )
