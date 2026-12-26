"""轨迹执行、逐步预算检查、闭环跟踪与到位复核。"""

import time

from roz.contracts import finite_vector
from roz.tools.action.single.gripper import width


class CollisionChecks:
    """每个障碍图拥有自己的采样回执。所有编码器姿态完全相同时才能复用。"""

    def __init__(self):
        self.results = {}
        self.stats = dict(
            samples_checked=0,
            samples_reused=0,
            scene_refreshes=0,
            on_demand_refreshes=0,
            encoder_updates=0,
        )

    def refreshed(self):
        self.results.clear()
        self.stats["scene_refreshes"] += 1

    def sample(self, model, waypoint):
        import numpy as np

        hardware = model.hardware
        qpos = hardware.data.qpos
        q_indices = getattr(hardware, "q_indices", ())
        non_arm = np.ones(len(qpos), dtype=bool)
        non_arm[list(q_indices)] = False
        context = qpos[non_arm].tobytes()
        start = model.current_q
        delta = np.asarray(waypoint) - start
        results = []
        for weight in np.linspace(0, 1, 5):
            joint = start + delta * weight
            key = context, joint.tobytes()
            if key not in self.results:
                self.results[key] = model.collisions(joint)
                self.stats["samples_checked"] += 1
            else:
                self.stats["samples_reused"] += 1
            results.append(self.results[key])
        return results


def update_robot(runtime, model):
    encoders = getattr(runtime.backend, "robot_joint_positions", None)
    update = getattr(model.hardware, "read_encoders", None)
    if callable(encoders) and callable(update):
        update(encoders())
        model.current_q = model.hardware.current_q
        return True
    current = runtime.motion._model()
    model.current_q = current.current_q
    model.hardware.data.qpos[:] = current.data.qpos
    return False


def view_interval(runtime, plan, pose_tracking, grip):
    """普通关节轨迹只在夹爪全开、无已登记持物或接触时短暂复用障碍图。"""
    if pose_tracking:
        return 25
    if (
        grip != -1
        or plan.get("held_profile")
        or plan.get("contact_region")
        or runtime.access.privileged
        or runtime.access.sensors != "rgbd"
    ):
        return 1
    observation = runtime.access.observation(runtime.backend.observe(), runtime.meta["instruction"])
    opening = width(observation)
    return 5 if opening is not None and opening >= 0.075 else 1


def track(motion, plan_id, gripper, max_steps, *, home, pace_check=False):
    """提交前核对分支、场景版本和实际关节起点，异常退出保留已扣动作。"""
    import numpy as np

    r = motion.runtime
    plan = r.motion.plans.get(plan_id)
    if plan is None or plan["scene_revision"] != r.scene_revision or plan["branch"] != r.branch:
        return {"status": "UNKNOWN", "reason": "轨迹不存在或已因运动或恢复失效"}
    if getattr(r.backend, "controller_name", None) != "JOINT_POSITION":
        return {
            "status": "UNKNOWN",
            "reason": "关节跟踪需要 JOINT_POSITION 控制器",
        }
    if type(max_steps) is not int or not 1 <= max_steps <= 1000:
        raise ValueError("max_steps must be 1..1000")
    grip = finite_vector([gripper], 1)[0]
    if abs(grip) > 1:
        raise ValueError("gripper must be in [-1,1]")
    if "grip_patch_local" in (plan.get("contact_region") or {}) and grip <= 0:
        return dict(status="UNKNOWN", reason="接触平移需要持续闭夹爪指令", actual_steps=0)
    # 同分支同版本也要复读编码器，避免在起点漂移后沿旧路径启动。
    observation = r.access.observation(r.backend.observe(), r.meta["instruction"])
    deviation = np.asarray(observation["joints"]) - plan["waypoints"][0]
    if not np.isfinite(deviation).all() or np.max(np.abs(deviation)) > 0.012:
        return dict(
            status="UNKNOWN",
            reason="起始关节位置已变化，请重新规划",
            actual_steps=0,
            start_difference_rad=deviation.tolist() if np.isfinite(deviation).all() else None,
        )
    r.guard(max_steps, reserve=not home)
    started = time.monotonic()
    before = r.actions
    try:
        check_approach_pace = pace_check and "preview_grasp" in plan and grip == -1
        state = follow(
            motion,
            plan,
            grip,
            max_steps,
            home,
            pace_check=check_approach_pace,
            step_bounds=free_pose_step_bounds(plan, grip, observation),
        )
        return summarize(r, plan, state, before, started)
    except Exception:
        r.motion.last_execution = {
            "status": "UNKNOWN",
            "reason": "轨迹跟踪中断",
            "scene_revision": r.scene_revision,
            "branch": r.branch,
        }
        r.event(
            "trajectory_aborted",
            plan_id=plan_id,
            error="轨迹跟踪中断",
            actual_steps=r.actions - before,
        )
        raise


def approach_over_budget(used, completed, count, limit):
    """去掉起步样本不足和短轨迹，要求预计用量明显超过剩余允许步数。"""
    return (
        used >= limit / 4
        and completed >= 12
        and count - completed >= 12
        and used * count / completed > 1.3 * limit
    )


def tracking_waypoints(plan, grip):
    """自由空间沿同一直线合并相邻航点。转折、临近接触和净空短移保留原航点。"""
    import numpy as np

    path = plan["waypoints"]
    if (
        "target_pose" not in plan
        or plan.get("contact_region")
        or plan.get("payload_clearance")
        or (grip != -1 and plan.get("method") != "checked elevated carry")
        or plan.get("method") in ("PyRoki 竖直试抬", "PyRoki 定向直线平移")
    ):
        return path
    kept = [path[0]]
    i = 1
    while i < len(path):
        if i + 1 < len(path):
            first, middle, last = map(np.asarray, (kept[-1], path[i], path[i + 1]))
            delta = last - first
            norm = delta @ delta
            if 0 < norm and np.max(np.abs(delta)) <= 0.08:
                fraction = (middle - first) @ delta / norm
                if 0 < fraction < 1 and np.max(np.abs(first + fraction * delta - middle)) < 1e-8:
                    i += 1
        kept.append(path[i])
        i += 1
    return kept


def free_pose_step_bounds(plan, grip, observation):
    """仅在普通空爪接近的公开对称关节控制范围内启用连续跟踪。"""
    import numpy as np

    if (
        grip != -1
        or "target_pose" not in plan
        or not plan.get("preview_grasp")
        or plan.get("contact_region")
        or plan.get("payload_clearance")
        or plan.get("held_profile")
    ):
        return None
    spec = observation.get("control_spec") or {}
    try:
        lower = np.asarray(spec["output_min"], dtype=float)
        upper = np.asarray(spec["output_max"], dtype=float)
    except (KeyError, TypeError, ValueError):
        return None
    if (
        lower.shape != upper.shape
        or upper.shape != (len(observation.get("joints", ())),)
        or not np.isfinite(upper).all()
        or (upper <= 0).any()
        or not np.allclose(lower, -upper, atol=1e-10, rtol=0)
    ):
        return None
    # 保持 5 个碰撞样本的间距至多为 12.5 毫弧度。
    return np.minimum(upper, 0.05)


def collinear_sections(waypoints):
    """删除同一直线段内部的分割点，保留起终点、方向变化和折返点。"""
    import numpy as np

    if len(waypoints) < 3:
        return waypoints
    remaining = [waypoints[0]]
    points = np.asarray(waypoints, dtype=float)
    for index in range(1, len(points) - 1):
        first = np.asarray(remaining[-1], dtype=float)
        middle, end = points[index : index + 2]
        length = end - first
        squared = length @ length
        if squared > 0:
            progress = (middle - first) @ length / squared
            if 0 < progress < 1 and np.max(np.abs(middle - first - progress * length)) < 1e-8:
                continue
        remaining.append(waypoints[index])
    return [*remaining, waypoints[-1]]


def bounded_command(current, waypoint, step_bounds):
    """整条关节向量同相缩放，使用本步实际会发出的目标做碰撞采样。"""
    import numpy as np

    displacement = np.asarray(waypoint) - current
    ratio = max(1.0, float(np.max(np.abs(displacement) / step_bounds)))
    return current + displacement / ratio


def pose_errors(hardware, joints, target_pose):
    """跟踪和最终回执以同一独立正解衡量实际末端误差。"""
    import numpy as np

    from roz.functions.kinematics.solver import rotation_error
    from roz.functions.kinematics.pose_ik import world_target

    goal, heading, _ = world_target(hardware, target_pose)
    position, rotation, _ = hardware.evaluate(joints)
    return float(np.linalg.norm(position - goal)), float(
        np.linalg.norm(rotation_error(rotation, heading))
    )


def follow(motion, plan, grip, max_steps, home, *, pace_check=False, step_bounds=None):
    """每步根据实际关节读数检查到下一航点的运动，遇到遮挡只原地补测一次。"""
    import numpy as np

    r = motion.runtime
    plan_id = plan["plan_id"]
    before = r.actions
    status = "PASS"
    visual = getattr(r, "visual_execution", False)
    reason = "到达关节目标，碰撞未检查" if visual else "到达关节目标，已复核采样路径"
    stop_code = None
    max_error = 0.0
    # 新鲜的障碍图可以短暂复用，仍按实时编码器逐步检查采样路径。
    # 只允许在原地复核一次。新观测仍不充分或已发现接触时，交还调用方。
    pose_tracking = "target_pose" in plan
    fixed = None
    last_view = -1
    rejected = []
    previous_q = None
    drift = None
    collision = CollisionChecks()
    profile = plan.get("held_profile") or {}
    region = plan.get("contact_region") or {}
    expected_opening = profile.get("opening_m", region.get("grip_opening_m"))
    contact_axis = np.asarray(plan["linear_axis_world"]) if "grip_patch_local" in region else None
    rim_view = profile.get("rim_evidence")
    trial_retreat = (plan.get("payload_clearance") or {}).get("trial_retreat")
    clearance_waypoints = 0 if visual else plan.get("clearance_waypoints", 0)
    history = None
    if not visual and profile.get("lift_evidence"):
        from roz.tools.verification.single.payload_evidence import CarrySurfaceHistory

        history = CarrySurfaceHistory()
    waypoints = tracking_waypoints(plan, grip)
    # 已有航点节奏估算能触发时，保留原进度基准。
    if pace_check and len(waypoints) >= 25:
        step_bounds = None
    if step_bounds is not None:
        combined = collinear_sections(waypoints)
        if len(combined) < len(waypoints):
            waypoints = combined
        else:
            step_bounds = None
    count = len(waypoints) - 1
    collision.stats["tracking_waypoints"] = count
    for index, waypoint in enumerate(waypoints[1:]):
        used = r.actions - before
        if pace_check and approach_over_budget(used, index, count, max_steps):
            status, reason = "UNKNOWN", "按已跟踪航点估算，接近轨迹很可能超出步数上限"
            stop_code = "pace_limit"
            r.event(
                "tracking_pace_limit",
                plan_id=plan_id,
                completed_waypoints=index,
                total_waypoints=count,
                actual_steps=used,
                projected_steps=round(used * count / index),
                limit=max_steps,
            )
            break
        best_error = float("inf")
        last_progress = r.actions
        contact_progress = -float("inf")
        stall_refreshed = False
        while True:
            r.guard(reserve=not home)
            if visual:
                from roz.tools.planning.common.scene import SensorJointModel

                if fixed is None:
                    hardware = r.motion._model()
                    if hardware is not None:
                        fixed = SensorJointModel(hardware, None)
                else:
                    collision.stats["encoder_updates"] += int(update_robot(r, fixed))
                model = fixed
            elif fixed is None or r.actions - last_view >= view_interval(
                r, plan, pose_tracking, grip
            ):
                collision.refreshed()
                if trial_retreat and r.actions > before:
                    motion.capture_current(rim_view, finest=True)
                else:
                    motion.capture_current(rim_view)
                model = motion.model(use_support=pose_tracking)
                if pose_tracking and model is not None:
                    from roz.tools.planning.single.approach import bind_contact

                    bind_contact(model.world, r, region)
                    if plan.get("held_profile"):
                        from roz.functions.geometry.payload import attach_payload

                        try:
                            opening = width(
                                r.access.observation(r.backend.observe(), r.meta["instruction"])
                            )
                            attach_payload(model, profile, opening, r, history=history)
                            if plan.get("payload_clearance") and (
                                not clearance_waypoints or index < clearance_waypoints
                            ):
                                model.world.held.clearance = plan["payload_clearance"]
                        except ValueError as exc:
                            status, reason = "UNKNOWN", str(exc)
                            break
                fixed = model
                last_view = r.actions
            else:
                model = fixed
                collision.stats["encoder_updates"] += int(update_robot(r, model))
            if model is None:
                status = "UNKNOWN"
                reason = "无法获取机械臂模型"
                break
            if expected_opening is not None:
                observed = r.access.observation(r.backend.observe(), r.meta["instruction"])
                opening = width(observed)
                if opening is None or abs(opening - expected_opening) > 0.006:
                    status, reason = "UNKNOWN", "抓持开度已变化，请重新检查"
                    break
            error = float(np.max(np.abs(model.current_q - waypoint)))
            max_error = max(max_error, error)
            final = index == count - 1
            clearance_boundary = (
                clearance_waypoints
                and index + 1 == clearance_waypoints
                and not (plan.get("payload_clearance") or {}).get("visual_trial")
            )
            drift = (
                None if previous_q is None else float(np.max(np.abs(model.current_q - previous_q)))
            )
            if (final and pose_tracking) or clearance_boundary:
                settled = drift is None or drift <= 0.0005
                reached = error <= 0.0025
                if visual and settled and error <= 0.012:
                    distance, angle = pose_errors(
                        model.hardware, model.current_q, plan["target_pose"]
                    )
                    reached = distance <= 0.003 and angle <= 0.02
                if reached and settled:
                    if clearance_boundary:
                        model.world.held.clearance = None
                        rejected = model.collisions(model.current_q)
                        if rejected:
                            status, reason = "FAIL", "短移终点尚未恢复完整净空，停止跟踪"
                        collision.results.clear()
                    break
            elif error <= (0.012 if final else 0.008 if plan.get("contact_region") else 0.025):
                break
            if r.actions - before >= max_steps:
                status = "FAIL"
                reason = "已用完轨迹跟踪步数"
                stop_code = "step_limit"
                break
            if contact_axis is not None:
                progress = float(np.dot(observed["eef"], contact_axis))
                if progress - contact_progress >= 0.001:
                    contact_progress = progress
                    last_progress = r.actions
                elif r.actions - last_progress >= 18:
                    status, reason = "UNKNOWN", "沿选定方向的位移停滞，请取图核对部件实际进度"
                    stop_code = "contact_stalled"
                    r.event(
                        "tracking_stalled",
                        plan_id=plan_id,
                        waypoint=index,
                        error_rad=error,
                        axis_position_m=progress,
                    )
                    break
            # 接近位姿上的停滞只在自由空间控制中处理。接触及持物沿用原检查。
            if (
                pose_tracking
                and grip == -1
                and not plan.get("contact_region")
                and not plan.get("held_profile")
            ):
                if best_error - error >= 0.0003:
                    best_error = error
                    last_progress = r.actions
                elif r.actions - last_progress >= (24 if stall_refreshed else 48):
                    if stall_refreshed:
                        status, reason = "UNKNOWN", "跟踪误差持续未收敛，请调整当前轨迹"
                        stop_code = "stalled"
                        r.event(
                            "tracking_stalled", plan_id=plan_id, waypoint=index, error_rad=error
                        )
                        break
                    stall_refreshed = True
                    last_progress = r.actions
                    fixed = None
                    r.event("tracking_view_refresh", plan_id=plan_id, reason="跟踪停滞，原地复核")
                    continue
            command = (
                waypoint
                if step_bounds is None
                else bounded_command(model.current_q, waypoint, step_bounds)
            )
            checks = [] if visual else collision.sample(model, command)
            if any(checks):
                rejected = [item for check in checks for item in check]
                unknown = all(c.get("status") == "UNKNOWN" for c in rejected)
                if last_view < r.actions:
                    collision.stats["on_demand_refreshes"] += 1
                    r.event(
                        "tracking_view_refresh",
                        plan_id=plan_id,
                        reason="已有障碍图提示接触或遮挡，原地更新传感器证据",
                    )
                    fixed = None
                    rejected = []
                    continue
                status = "UNKNOWN" if unknown else "FAIL"
                reason = "观测不足或存在碰撞，停止跟踪"
                break
            previous_q = model.current_q.copy()
            action = r.backend.joint_action(command, grip)
            r._step(action, use_reserve=home)
        if status != "PASS":
            break
    if not visual and status == "PASS" and plan.get("payload_clearance"):
        fixed.world.held.clearance = None
        rejected = fixed.collisions(fixed.current_q)
        if rejected:
            status, reason = "FAIL", "短移终点尚未恢复完整净空，停止跟踪"
    return status, reason, max_error, rejected, drift, collision.stats, stop_code


def summarize(r, plan, state, before, started):
    """以实际到达状态复算误差，给后续程序和宿主检查留下可复核的证据。"""
    import numpy as np

    status, reason, max_error, rejected, drift, checks, stop_code = state
    plan_id = plan["plan_id"]
    pose_tracking = "target_pose" in plan
    actual = r.access.observation(r.backend.observe(), r.meta["instruction"])
    error = float(np.max(np.abs(np.array(actual["joints"]) - plan["waypoints"][-1])))
    if status == "PASS" and error > 0.012:
        status = "FAIL"
        reason = "最终关节误差超限"
    position_error = angle_error = None
    if pose_tracking:
        h = r.motion._model()
        position_error, angle_error = pose_errors(h, actual["joints"], plan["target_pose"])
        if status == "PASS" and (position_error > 0.003 or angle_error > 0.02):
            status, reason = "FAIL", "实际末端位姿超出允许误差"
    result = {
        "opening_m": width(actual),
        "position_error_m": position_error,
        "orientation_error_rad": angle_error,
        "last_joint_change_rad": drift,
        "contacts": rejected,
        "status": status,
        "reason": reason,
        **({"stop_code": stop_code} if stop_code else {}),
        "plan_id": plan_id,
        "actual": actual,
        "actual_steps": r.actions - before,
        "max_waypoint_error_rad": max_error,
        "final_joint_error_rad": error,
        "tracking_checks": checks,
        "duration_s": time.monotonic() - started,
        "budget": r.budget(),
        "scene_revision": r.scene_revision,
        "branch": r.branch,
        "scope": plan["scope"],
    }
    if getattr(r, "visual_execution", False):
        result["collision_status"] = "NOT_CHECKED"
    r.motion.last_execution = result
    result["evidence_event"] = r.event("trajectory_execution", result=result)["id"]
    return result
