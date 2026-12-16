"""从当前视觉目标出发，闭环完成接近、夹取、试抬和身份核对。"""

from roz.tools.evidence import sample
from roz.tools.manipulation_evidence import Manipulation, pose_from_sample


def grasp_visible(runtime, target_id, candidate_id, *, max_steps=600):
    """单个脚本中运行；异常时保留现场、证据和扣费，调用者可据此重新规划。"""
    state = Manipulation(runtime, "grasp_visible", max_steps)
    if not state.enabled:
        return state.result("UNKNOWN", "admission", "需要非特权 RGB-D、关节控制、分割和 IK")
    selected = state.call(
        "before_grasp",
        "verify_target",
        target_id=target_id,
        candidate_id=candidate_id,
        reference_id=candidate_id,
        phase="before_grasp",
    )
    if selected["status"] != "PASS":
        return state.stop("before_grasp", selected)
    observation = sample(runtime, candidate_id, require_unique=False)
    from roz.tools.target_identity import maximum_gripper_opening

    maximum = maximum_gripper_opening(runtime)
    if maximum is None or observation["opening"] < maximum - 0.005:
        return state.result("UNKNOWN", "before_grasp", "接近前需要观察到夹爪全开")
    result = grasp_attempt(state, target_id, observation)
    if result["step"] != "trial_lift_plan" or result["status"] != "FAIL" or not state.remaining():
        return result
    # 此处只处理还没执行任何试抬动作的拒绝。松爪后按新帧复核撤离，再试不同接触位置。
    contact = sample(runtime, result["candidate_id"], require_unique=False)
    cleared = clear_rejected_grasp(state, target_id, contact)
    if cleared["status"] != "PASS":
        return state.stop("retry_clearance", cleared, target_id=target_id)
    ready = sample(runtime, cleared["candidate_id"], require_unique=False)
    return grasp_attempt(
        state, target_id, ready, rejected_pose=pose_from_sample(contact), allow_approach_recovery=False
    )


def grasp_attempt(state, target_id, observation, rejected_pose=None, *, allow_approach_recovery=True):
    from roz.tools import approach_recovery

    runtime = state.runtime
    candidate_id = observation["candidate_id"]
    camera, target = observation["camera"], observation["target"]
    resolutions = getattr(runtime.backend, "capture_resolutions", ())
    finer_used = False
    for approach in range(3):
        proposals = state.call("grasp_geometry", "grasp_candidates", candidate_id=candidate_id)
        calibration = runtime.measurements.observations[observation["obs_id"]]["calibration"]
        current_size = calibration["height"]
        finest = max(resolutions, default=current_size)
        if proposals["status"] == "UNKNOWN" and not finer_used and finest > current_size:
            finer_used = True
            # 原地补采。只有新掩码通过同一目标复核才重算接触几何。
            sharper = state.match(
                target_id, candidate_id, "before_grasp", camera, target, resolution=finest
            )
            state.note("grasp_resolution_retry", sharper)
            if sharper["status"] == "PASS":
                candidate_id = sharper["candidate_id"]
                observation = sample(runtime, candidate_id, require_unique=False)
                proposals = state.call(
                    "grasp_geometry", "grasp_candidates", candidate_id=candidate_id
                )
        if proposals["status"] != "PASS":
            return state.stop("grasp_geometry", proposals, candidate_id=candidate_id)
        aligned, ranked = rank_grasps(proposals["candidates"], observation, rejected_pose)
        if not ranked:
            return state.result("UNKNOWN", "grasp_geometry", "当前观测没有其他接触位置")
        if aligned:
            descent = state.call(
                "descend",
                "plan_candidates",
                candidates=[{"target_pose": choice["grasp_pose"]} for choice in aligned[:6]],
            )
            if descent["status"] == "PASS":
                return close_and_lift(
                    state, target_id, candidate_id, descent["plan"], camera, target
                )
        if approach == 2:
            break
        planned = state.call(
            "approach",
            "plan_candidates",
            candidates=[
                {"target_pose": choice["approach_pose"], "preview_grasp": choice["grasp_pose"]}
                for choice in ranked[:6]
            ],
        )
        if planned["status"] != "PASS":
            return state.stop("approach", planned, candidate_id=candidate_id)
        plan = planned["plan"]
        cap = approach_recovery.initial_cap(state) if allow_approach_recovery else 400
        approached = state.move(
            "approach", plan, -1, cap,
            pace_check=allow_approach_recovery and approach_recovery.can_reserve(state, cap),
        )
        if approached["status"] != "PASS" and allow_approach_recovery and approach_recovery.eligible(
            state, approached
        ):
            allow_approach_recovery = False
            approached, candidate_id, plan = approach_recovery.recover(
                state, target_id, observation, plan, rank_grasps=rank_grasps
            )
            if approached["status"] != "PASS":
                return state.stop("approach_retry", approached, candidate_id=candidate_id)
        if approached["status"] != "PASS":
            return state.stop("approach", approached, candidate_id=candidate_id)
        same = state.match(target_id, candidate_id, "before_grasp", camera, target)
        if same["status"] != "PASS":
            return state.stop("before_grasp", same, candidate_id=candidate_id)
        candidate_id = same["candidate_id"]
        observation = sample(runtime, candidate_id, require_unique=False)
        descent = state.note(
            "rechecked_descent",
            runtime.sensor_motion.plan_confirmed_descent(
                plan["plan_id"], target_id, candidate_id
            ),
        )
        if descent["status"] == "PASS":
            return close_and_lift(state, target_id, candidate_id, descent, camera, target)
    return state.result(
        "UNKNOWN", "descend", "新观测的抓取候选未与夹爪对准", candidate_id=candidate_id
    )


def clear_rejected_grasp(state, target_id, contact):
    """在原支撑处松爪，再用当前障碍图验证竖直撤离。"""
    opened = state.hand("open")
    if opened["status"] != "PASS":
        return opened
    pose = pose_from_sample(contact)
    pose["position"][2] += 0.10
    cleared = state.call("retry_retreat", "plan_motion", target_pose=pose)
    if cleared["status"] != "PASS":
        return cleared
    moved = state.move("retry_retreat", cleared, -1, 110)
    if moved["status"] != "PASS":
        return moved
    return state.match(
        target_id, contact["candidate_id"], "before_grasp", contact["camera"], contact["target"]
    )


def rank_grasps(candidates, observation, rejected_pose=None):
    """薄边优先用内外侧共同可见的位置，同等级按腕部转动和接近距离排序。"""
    import numpy as np

    current = pose_from_sample(observation)
    q = np.asarray(current["quaternion_wxyz"])
    xyz = np.asarray(current["position"])
    ranked = []
    for choice in candidates:
        pose = choice["grasp_pose"]
        if (
            rejected_pose is not None
            and np.linalg.norm(np.subtract(rejected_pose["position"][:2], pose["position"][:2]))
            < 0.015
        ):
            continue
        offset = xyz - np.asarray(pose["position"])
        rotation = 2 * np.arccos(np.clip(abs(q @ pose["quaternion_wxyz"]), 0, 1))
        planar = float(np.linalg.norm(offset[:2]))
        aligned = planar <= 0.005 and 0 < offset[2] <= 0.25 and rotation <= 0.05
        # 只有局部薄边候选提供这项证据。低支持的候选仍能参加正常避障规划。
        weak_rim = choice.get("contact_evidence") == "visible_local_rim" and choice.get(
            "bilateral_support_m", 0
        ) < 0.008
        ranked.append((choice, (weak_rim, planar + 0.08 * rotation), aligned))
    ranked.sort(key=lambda row: row[1])
    return [item for item, _, aligned in ranked if aligned], [item for item, _, _ in ranked]


def close_and_lift(state, target_id, candidate_id, plan, camera, target):
    runtime = state.runtime
    pre_contact_id = candidate_id
    down = state.move("descend", plan, -1, 155)
    if down["status"] != "PASS":
        return state.stop("descend", down, candidate_id=candidate_id)
    closed = state.hand("close")
    if closed["status"] != "PASS":
        return state.stop("close", closed)
    contact = state.match(target_id, candidate_id, "before_grasp", camera, target)
    if contact["status"] != "PASS":
        return state.stop("closed_observation", contact)
    candidate_id = contact["candidate_id"]
    state.supporting_view(candidate_id)
    from roz.tools.surface_payload import surface_payload_profile

    try:
        hardware = runtime.motion._model()
        profile = surface_payload_profile(
            runtime,
            hardware,
            candidate_id,
            trial_evidence=contact["evidence_event"],
            pre_contact_id=pre_contact_id,
        )
        target_pose = pose_from_sample(sample(runtime, candidate_id, require_unique=False))
    except ValueError as exc:
        return state.result("UNKNOWN", "trial_envelope", str(exc), candidate_id=candidate_id)
    target_pose["position"][2] += 0.06
    lift = state.note(
        "trial_lift_plan", runtime.sensor_motion.plan_trial_lift(target_pose, profile)
    )
    if lift["status"] != "PASS":
        return state.stop("trial_lift_plan", lift, candidate_id=candidate_id)
    before_obs_id = profile["observed_capture_ids"][0]
    prior_obstacles = runtime.sensor_motion.current_obstacle_points(before_obs_id)
    moved = state.move("trial_lift", lift, 1, 130)
    if moved["status"] != "PASS" and not moved.get("actual_steps"):
        return state.stop("trial_lift", moved, candidate_id=candidate_id)
    # 跟踪可能在物体已抬起后因新视角而停止。此时只取证，仍由随动检查决定阶段结果。
    after = state.match(target_id, candidate_id, "after_lift", camera, target)
    if after["status"] != "PASS":
        return state.stop("after_lift", after, candidate_id=candidate_id)
    held_id = after["candidate_id"]
    check = state.call(
        "check_grasp", "check_grasp", before_id=candidate_id, after_id=held_id, target_id=target_id
    )
    if check["status"] != "PASS":
        return state.stop("check_grasp", check, candidate_id=held_id)
    runtime.measurements.verified_lifts[held_id] = {
        "before_obs_id": check["observations"][0]["obs_id"],
        "grasp_event": check["evidence_event"],
        "surface_gripper_m": profile["points_gripper_m"],
    }
    if (
        prior_obstacles is not None
        and len(prior_obstacles)
        and before_obs_id == check["observations"][0]["obs_id"]
    ):
        from scipy.spatial import cKDTree

        runtime.measurements.lift_static_reference = (
            runtime.branch,
            before_obs_id,
            cKDTree(prior_obstacles),
        )
    return state.result(
        "PASS", "check_grasp", check["reason"], target_id=target_id, held_candidate_id=held_id
    )
