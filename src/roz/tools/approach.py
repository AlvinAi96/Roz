"""只对本次测得并选定的竖直抓取生成直线下探路径。"""

import math


def contact_region(runtime, hardware, target, *, approach=None):
    """重新核对候选和位姿。调用者不能自行指定接触区域或扩大豁免范围。"""
    from roz.tools.cylinder import grasp_candidates
    from roz.tools.pose_ik import world_target

    cid = target["candidate_id"]
    result = grasp_candidates(runtime, cid, geometry=target.get("geometry", "auto"), expanded=True)
    if result["status"] != "PASS":
        raise ValueError("抓取位姿已失效或被修改")
    choice = next((
        p for p in result["candidates"]
        if p["grasp_pose"] == target and (approach is None or p["approach_pose"] == approach)
    ), None)
    if choice is None:
        raise ValueError("抓取位姿已失效或被修改")
    fit = result["fit"]
    if fit["geometry"] == "surface":
        top, _, _ = world_target(
            hardware, {**target, "position": [*target["position"][:2], fit["top_base_m"]]}
        )
        height = max(fit["visible_height_m"], fit.get("support_clearance_m") or 0)
        return dict(
            candidate_id=cid, top_world=top.tolist(), height=height,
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
    item = runtime.measurements.candidates[region["candidate_id"]]
    from roz.tools.measurement import read_points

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
    world.contact_points[ids] = cKDTree(observed).query(world.points[ids])[0] <= 0.003


def recheck_contact(runtime, original, current_id, target_pose):
    """保留预检过的夹取位置，新帧须重新测到同一局部接触面。"""
    import numpy as np
    from scipy.spatial import cKDTree

    from roz.tools.measurement import read_points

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
    if not world.contact_points[index]:
        return False
    point = world.points[index]
    h = world.hardware
    origin = h.data.site_xpos[h.site]
    axis = h.data.site_xmat[h.site].reshape(3, 3)[:, 0]
    side = (world.data.geom_xpos[gid] - origin) @ axis
    local = (point - origin) @ axis
    return bool(0 < local / side < 1) if abs(side) > 1e-6 else False


def descend(address, model, target, guard, *, start_joints=None):
    """在当前姿态与目标间每隔不超过 10 毫米求一次逆解，不接受绕行。"""
    return vertical_path(address, model, target, guard, start_joints=start_joints)


def vertical_path(address, model, target, guard, *, start_joints=None, lift=False):
    """保留原下降限制；试抬仅允许短距离直线上升。"""
    import numpy as np

    from roz.tools.planning import rotation_error
    from roz.tools.pose_ik import inverse_kinematics, world_target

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
        for q in np.linspace(a, b, 5):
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
