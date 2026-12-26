"""短距离换视点，复用本轮 RGB-D 障碍模型和常规运动跟踪。"""

from math import radians


def direct_view_path(address, model, pose, guard):
    """一次逆解和稠密的直接关节采样，禁止全局搜索和跨逆解分支。"""
    import numpy as np

    from roz.functions.kinematics.solver import rotation_error
    from roz.tools.planning.common.joint_path import plan_joint_path
    from roz.functions.kinematics.pose_ik import inverse_kinematics, world_target

    position, rotation, _ = model.hardware.evaluate(model.current_q)
    target, heading, _ = world_target(model.hardware, pose)
    offset = float(np.linalg.norm(target - position))
    angle = float(np.linalg.norm(rotation_error(rotation, heading)))
    if offset > 0.060 or angle > radians(12) or (offset < 0.001 and angle < radians(1)):
        return {"status": "UNKNOWN", "reason": "单段微调限 60 毫米和 12 度，且须有实际位移或转动"}
    guard()
    solved = inverse_kinematics(address, model.hardware, pose, start=model.current_q.tolist())
    if solved["status"] != "PASS":
        return solved
    if np.max(np.abs(np.asarray(solved["joints"]) - model.current_q)) > 0.18:
        return {"status": "UNKNOWN", "reason": "微调逆解关节偏移过大"}
    plan = plan_joint_path(model, solved["joints"], guard=guard, iterations=0, resolution=0.008)
    if plan["status"] == "PASS":
        plan.update(method="direct_view_adjustment", view_shift_m=offset, view_turn_rad=angle)
    elif plan.get("reason") == "path search exhausted; no infeasibility proof":
        plan["reason"] = "短距关节插值未获得净空，请换一个局部方向"
    return plan


def adjust_view(runtime, target_pose, camera, held_candidate_id=None, max_steps=70):
    """执行一段仅用于补证的位姿微调。无论到位与否均返回实际新图。"""
    from roz.functions.evidence.manipulation_evidence import Manipulation

    state = Manipulation(runtime, "adjust_view", max_steps, require_segmenter=False)
    if not state.enabled or not isinstance(camera, str):
        return state.result("UNKNOWN", "admission", "需要非特权 RGB-D 关节控制和相机名称")
    cameras = runtime.access.observation(
        runtime.backend.observe(), runtime.meta["instruction"]
    ).get("cameras", [])
    if camera not in cameras:
        return state.result("UNKNOWN", "admission", "相机不在本会话观测列表中")
    try:
        plan = state.note(
            "adjust_plan",
            runtime.sensor_motion.plan_view_adjustment(target_pose, held_candidate_id),
        )
    except (ValueError, TypeError, KeyError):
        return state.result("UNKNOWN", "adjust_plan", "微调需提供基座系或世界系位置和四元数")
    if plan["status"] != "PASS":
        return state.stop("adjust_plan", plan)
    moved = state.move("adjust", plan, 1 if held_candidate_id is not None else -1, 70)
    frame = state.call("adjust_capture", "capture", camera=camera)
    return state.result(
        moved["status"] if frame["status"] == "PASS" else "UNKNOWN",
        "adjust_capture",
        moved.get("reason", "微调已执行"),
        observation_id=frame.get("obs_id"),
        motion_status=moved["status"],
        motion_reason=moved.get("stop_reason"),
    )
