"""从当前视觉目标出发，闭环完成接近、夹取、试抬和身份核对。"""

from roz.tools.planning.single.approach import descent_near_goal, descent_sensor_contact
from roz.functions.evidence.evidence import sample
from roz.functions.evidence.manipulation_evidence import Manipulation, pose_from_sample


def grasp_visible(runtime, target_id, candidate_id, *, max_steps=600):
    """单个脚本中运行；异常时保留现场、证据和扣费，调用者可据此重新规划。"""
    state = Manipulation(runtime, "grasp_visible", max_steps)
    if not state.enabled:
        return state.result("UNKNOWN", "admission", "需要非特权 RGB-D、关节控制、分割和 IK")
    if not getattr(runtime, "visual_execution", False):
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
    try:
        observation = sample(runtime, candidate_id, require_unique=False)
        identity = runtime.measurements.identities[target_id]
    except (KeyError, ValueError):
        return state.result("UNKNOWN", "before_grasp", "需要当前候选和已登记的目标")
    from roz.tools.perception.common.target_identity import maximum_gripper_opening

    maximum = maximum_gripper_opening(runtime)
    if maximum is None or observation["opening"] < maximum - 0.005:
        return state.result("UNKNOWN", "before_grasp", "接近前需要观察到夹爪全开")
    earlier_rejections = identity.get("grasp_rejections", ())
    result = grasp_attempt(state, target_id, observation, earlier_rejected_poses=earlier_rejections)
    if result["step"] == "shallow_close":
        result = retry_deeper(state, target_id, result, observation)
    rejected_pose = result.get("rejected_contact_pose")
    rejected_lift = result["step"] == "trial_lift_plan" and result["status"] == "FAIL"
    if not (rejected_pose or rejected_lift) or not state.remaining():
        if result["status"] == "PASS":
            identity.pop("grasp_rejections", None)
        return result
    descent_id = result.get("contact_descent_plan_id") if rejected_lift else None
    if rejected_lift:
        contact = sample(runtime, result["candidate_id"], require_unique=False)
        opened = state.hand("open")
        if opened["status"] != "PASS":
            return state.stop("retry_open", opened, target_id=target_id)
        rejected_pose = pose_from_sample(contact)
    identity["grasp_rejections"] = (*earlier_rejections[-1:], rejected_pose)
    # 只有尚未闭爪的下降和尚未执行的试抬可以尝试撤回，最多换一个接触位置。
    cleared = clear_rejected_grasp(
        state, target_id, result["candidate_id"], observation, descent_id=descent_id
    )
    if cleared["status"] != "PASS":
        return state.stop("retry_clearance", cleared, target_id=target_id)
    ready = sample(runtime, cleared["candidate_id"], require_unique=False)
    result = grasp_attempt(
        state,
        target_id,
        ready,
        rejected_pose=rejected_pose,
        allow_approach_recovery=False,
        earlier_rejected_poses=earlier_rejections,
    )
    if result["status"] == "PASS":
        identity.pop("grasp_rejections", None)
    elif alternative := result.get("rejected_contact_pose"):
        identity["grasp_rejections"] = (rejected_pose, alternative)
    return result


def grasp_attempt(
    state,
    target_id,
    observation,
    rejected_pose=None,
    *,
    allow_approach_recovery=True,
    deeper_than=None,
    earlier_view_id=None,
    earlier_rejected_poses=(),
):
    from roz.tools.planning.single import approach_recovery
    from roz.tools.planning.single.cylinder import grasp_candidates

    runtime = state.runtime
    allow_approach_recovery = allow_approach_recovery and not getattr(
        runtime, "visual_execution", False
    )
    candidate_id = observation["candidate_id"]
    camera, target = observation["camera"], observation["target"]
    if (
        getattr(runtime, "visual_execution", False)
        and rejected_pose is None
        and deeper_than is None
    ):
        from roz.tools.planning.single.prepare import take_prepared

        prepared = take_prepared(runtime, candidate_id)
        if prepared:
            plan = state.note("prepared_approach", prepared)["plan"]
            approached = state.move("approach", plan, -1, 400)
            if approached["status"] != "PASS":
                return state.stop("approach", approached, candidate_id=candidate_id)
            return descend_visual(state, target_id, candidate_id, plan, camera, target)
    resolutions = getattr(runtime.backend, "capture_resolutions", ())
    finer_used = False
    for approach in range(3):
        proposals = state.note(
            "grasp_geometry", grasp_candidates(runtime, candidate_id, expanded=True)
        )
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
                proposals = state.note(
                    "grasp_geometry", grasp_candidates(runtime, candidate_id, expanded=True)
                )
        if proposals["status"] != "PASS":
            return state.stop("grasp_geometry", proposals, candidate_id=candidate_id)
        aligned, ranked = rank_grasps(
            proposals["candidates"],
            observation,
            rejected_pose,
            earlier_rejected_poses=earlier_rejected_poses,
        )
        if deeper_than is not None:
            aligned = [
                choice
                for choice in aligned
                if choice["grasp_pose"]["position"][2] <= deeper_than - 0.003
            ]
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
                    state,
                    target_id,
                    candidate_id,
                    descent["plan"],
                    camera,
                    target,
                    earlier_view_id=earlier_view_id,
                )
            if deeper_than is not None:
                return state.stop("descend", descent, candidate_id=candidate_id)
        if approach == 2 or deeper_than is not None:
            break
        planned = state.call(
            "approach",
            "plan_candidates",
            candidates=[
                {"target_pose": choice["approach_pose"], "preview_grasp": choice["grasp_pose"]}
                for choice in prefer_untried_approaches(runtime, ranked, earlier_rejected_poses)[:6]
            ],
        )
        if planned["status"] != "PASS":
            return state.stop("approach", planned, candidate_id=candidate_id)
        plan = planned["plan"]
        cap = approach_recovery.initial_cap(state) if allow_approach_recovery else 400
        approached = state.move(
            "approach",
            plan,
            -1,
            cap,
            pace_check=allow_approach_recovery and approach_recovery.can_reserve(state, cap),
        )
        if (
            approached["status"] != "PASS"
            and allow_approach_recovery
            and approach_recovery.eligible(state, approached)
        ):
            allow_approach_recovery = False
            approached, candidate_id, plan = approach_recovery.recover(
                state, target_id, observation, plan, rank_grasps=rank_grasps
            )
            if approached["status"] != "PASS":
                return state.stop("approach_retry", approached, candidate_id=candidate_id)
        if approached["status"] != "PASS":
            return state.stop("approach", approached, candidate_id=candidate_id)
        if getattr(runtime, "visual_execution", False):
            return descend_visual(state, target_id, candidate_id, plan, camera, target)
        same = state.match(
            target_id, candidate_id, "before_grasp", camera, target, alternate_view=True
        )
        if same["status"] != "PASS":
            return state.stop("before_grasp", same, candidate_id=candidate_id)
        candidate_id = same["candidate_id"]
        observation = sample(runtime, candidate_id, require_unique=False)
        camera = observation["camera"]
        descent = state.note(
            "rechecked_descent",
            runtime.sensor_motion.plan_confirmed_descent(plan["plan_id"], target_id, candidate_id),
        )
        if descent["status"] == "PASS":
            return close_and_lift(state, target_id, candidate_id, descent, camera, target)
    return state.result(
        "UNKNOWN", "descend", "新观测的抓取候选未与夹爪对准", candidate_id=candidate_id
    )


def descend_visual(state, target_id, candidate_id, plan, camera, target):
    """接近后从真实末端位置重新规划下探。"""
    descent = state.call("descend", "plan_motion", target_pose=plan["preview_grasp"])
    if descent["status"] != "PASS":
        return state.stop("descend", descent, candidate_id=candidate_id)
    return close_and_lift(state, target_id, candidate_id, descent, camera, target)


def prefer_untried_approaches(runtime, ranked, earlier_rejected_poses):
    """历史拒绝同一轮可作为较后候选，现场改变后仍须重新实测。"""
    from roz.tools.planning.single.approach_recovery import shortest_approaches

    if not earlier_rejected_poses:
        return shortest_approaches(runtime, ranked)
    return ranked


def retry_deeper(state, target_id, result, observation):
    """浅抓闭空时保持同一抓取轴，开爪后只预检本地稍深的下降候选。"""
    opened = state.hand("open")
    if opened["status"] != "PASS":
        return state.stop("retry_open", opened, target_id=target_id)
    current = state.match(
        target_id,
        result["candidate_id"],
        "before_grasp",
        observation["camera"],
        observation["target"],
    )
    if current["status"] != "PASS":
        return state.stop("retry_observation", current, target_id=target_id)
    ready = sample(state.runtime, current["candidate_id"], require_unique=False)
    return grasp_attempt(
        state,
        target_id,
        ready,
        deeper_than=result["rejected_height_m"],
        earlier_view_id=result["candidate_id"],
    )


def clear_rejected_grasp(state, target_id, reference_id, observation, *, descent_id=None):
    """从停止处读取当前位姿，用新障碍图验证上撤并核对同一目标。"""
    camera, target = observation["camera"], observation["target"]
    current = state.match(
        target_id,
        reference_id,
        "before_grasp",
        camera,
        target,
        alternate_view=True,
        prompt_fallback=True,
    )
    if current["status"] != "PASS":
        return current
    candidate_id = current["candidate_id"]
    cleared = None
    if descent_id is not None:
        cleared = state.note(
            "retry_contact_retreat",
            state.runtime.sensor_motion.plan_contact_retreat(descent_id, target_id, candidate_id),
        )
    if not cleared or cleared["status"] != "PASS":
        cleared = retry_free_retreat(state, candidate_id)
    if cleared["status"] != "PASS":
        return cleared
    moved = state.move("retry_retreat", cleared, -1, 110)
    if moved["status"] != "PASS":
        return moved
    return state.match(target_id, candidate_id, "before_grasp", camera, target)


def retry_free_retreat(state, candidate_id):
    """优先同一局部的定向短撤，最后才交还常规规划。"""
    import numpy as np

    observed = sample(state.runtime, candidate_id, require_unique=False)
    pose = pose_from_sample(observed)
    position = np.asarray(pose["position"])
    up = np.array([0.0, 0.0, 0.045])
    straight_up = {**pose, "position": (position + up).tolist()}
    plan = state.note(
        "retry_linear_retreat",
        state.runtime.sensor_motion.plan_motion(straight_up, straight=True),
    )
    if plan["status"] == "PASS":
        return plan
    rotation = np.asarray(observed["rotation"])
    across = rotation[:2, 0] * 0.022
    for side in (across, -across):
        shifted = {**pose, "position": (position + up + np.r_[side, 0.0]).tolist()}
        plan = state.note(
            "retry_view_adjustment",
            state.runtime.sensor_motion.plan_view_adjustment(shifted, None),
        )
        if plan["status"] == "PASS":
            return plan
    far = {**pose, "position": (position + [0.0, 0.0, 0.10]).tolist()}
    return state.call("retry_retreat", "plan_motion", target_pose=far)


def rank_grasps(candidates, observation, rejected_pose=None, *, earlier_rejected_poses=()):
    """薄边优先用内外侧共同可见的位置，同等级按腕部转动和接近距离排序。"""
    import numpy as np

    from roz.tools.planning.single.approach_recovery import weak_rim

    current = pose_from_sample(observation)
    q = np.asarray(current["quaternion_wxyz"])
    xyz = np.asarray(current["position"])
    ranked = []

    def same_contact(previous, pose):
        return (
            previous is not None
            and np.linalg.norm(np.subtract(previous["position"][:2], pose["position"][:2])) < 0.015
            and abs(np.dot(previous["quaternion_wxyz"], pose["quaternion_wxyz"])) >= np.cos(0.125)
        )

    for choice in candidates:
        pose = choice["grasp_pose"]
        if same_contact(rejected_pose, pose):
            continue
        known_rejection = any(same_contact(previous, pose) for previous in earlier_rejected_poses)
        offset = xyz - np.asarray(pose["position"])
        rotation = 2 * np.arccos(np.clip(abs(q @ pose["quaternion_wxyz"]), 0, 1))
        planar = float(np.linalg.norm(offset[:2]))
        aligned = planar <= 0.005 and 0 < offset[2] <= 0.25 and rotation <= 0.05
        ranked.append(
            (
                choice,
                (known_rejection, weak_rim(choice), planar + 0.08 * rotation),
                aligned and not known_rejection,
            )
        )
    ranked.sort(key=lambda row: row[1])
    return [item for item, _, aligned in ranked if aligned], [item for item, _, _ in ranked]


def close_and_lift(state, target_id, candidate_id, plan, camera, target, *, earlier_view_id=None):
    runtime = state.runtime
    pre_contact_id = candidate_id
    if not getattr(runtime, "visual_execution", False):
        state.supporting_view(pre_contact_id)
    down = state.move("descend", plan, -1, 155)
    if descent_near_goal(plan, down) and state.remaining() > 12:
        refreshed = state.match(
            target_id,
            candidate_id,
            "before_grasp",
            camera,
            target,
            alternate_view=True,
            prompt_fallback=True,
        )
        if refreshed["status"] == "PASS":
            settled = state.note(
                "descend_settle",
                runtime.sensor_motion.plan_descent_settle(
                    plan["plan_id"],
                    target_id,
                    refreshed["candidate_id"],
                ),
            )
            if settled["status"] == "PASS":
                down = state.move("descend_settle", settled, -1, 8)
                if down["status"] == "PASS":
                    plan = settled
                    candidate_id = pre_contact_id = refreshed["candidate_id"]
    if descent_sensor_contact(plan, down) and state.remaining() >= 25:
        from roz.tools.action.single.visual_descent import (
            margin_only_warning,
            resume_visual_descent,
        )

        if margin_only_warning(down):
            down, plan, candidate_id = resume_visual_descent(
                state,
                target_id,
                candidate_id,
                plan,
                down,
                camera,
                target,
            )
            if down["status"] == "PASS":
                pre_contact_id = candidate_id
    if descent_sensor_contact(plan, down) and state.remaining() >= 25:
        from roz.tools.planning.common.scene import current_captures

        resolutions = getattr(runtime.backend, "capture_resolutions", ())
        views = current_captures(runtime)
        if resolutions and any(
            frame["metadata"]["calibration"]["height"] < max(resolutions) for frame in views
        ):
            finer = state.match(
                target_id,
                candidate_id,
                "before_grasp",
                camera,
                target,
                resolution=max(resolutions),
                alternate_view=True,
                prompt_fallback=True,
            )
            if finer["status"] == "PASS":
                replanned = state.note(
                    "descend_rescan",
                    runtime.sensor_motion.plan_descent_rescan(
                        plan["plan_id"], target_id, finer["candidate_id"]
                    ),
                )
                if replanned["status"] == "PASS":
                    down = state.move("descend_rescan", replanned, -1, 90)
                    if down["status"] == "PASS":
                        plan = replanned
                        candidate_id = pre_contact_id = finer["candidate_id"]
    if down["status"] != "PASS":
        contact = plan.get("target_pose")
        retry = down["status"] == "FAIL" and down.get("contacts") and contact
        return state.stop(
            "descend",
            down,
            candidate_id=candidate_id,
            **({"rejected_contact_pose": contact} if retry else {}),
        )
    return finish_grasp(
        state,
        target_id,
        candidate_id,
        plan,
        camera,
        target,
        pre_contact_id=pre_contact_id,
        earlier_view_id=earlier_view_id,
    )


def finish_grasp(
    state, target_id, candidate_id, plan, camera, target, *, pre_contact_id, earlier_view_id=None
):
    """夹爪到位后，按当前公开观测闭合、试抬并确认随动。"""
    closed = state.hand("close")
    if closed["status"] != "PASS":
        return state.stop("close", closed)
    if getattr(state.runtime, "visual_execution", False):
        runtime = state.runtime
        observed = runtime.access.observation(
            runtime.backend.observe(), runtime.meta["instruction"]
        )
        position = list(observed["eef"])
        position[2] += 0.06
        pose = dict(
            frame="world", position=position, quaternion_wxyz=observed["eef_quaternion_wxyz"]
        )
        lift = state.note("lift_plan", runtime.sensor_motion.plan_trial_lift(pose, None))
        if lift["status"] != "PASS":
            return state.stop("lift_plan", lift, candidate_id=candidate_id)
        moved = state.move("lift", lift, 1, 130)
        return state.result(
            moved["status"],
            "lift",
            moved["reason"],
            target_id=target_id,
            candidate_id=candidate_id,
            grasp_status="NOT_CHECKED",
        )
    region = plan.get("contact_region") or {}
    if (
        region.get("contact_evidence") in {"supported_edge_clearance", "supported_mid_clearance"}
        and region["required_opening_m"] >= 0.030
        and closed["opening_m"] <= 0.004
    ):
        return state.result(
            "FAIL",
            "shallow_close",
            "浅抓开度接近闭空，只尝试已测得的更深接触位姿",
            candidate_id=candidate_id,
            rejected_height_m=plan["target_pose"]["position"][2],
        )
    return lift_closed_target(
        state,
        target_id,
        candidate_id,
        plan,
        camera,
        target,
        pre_contact_id=pre_contact_id,
        earlier_view_id=earlier_view_id,
    )


def lift_closed_target(
    state, target_id, candidate_id, plan, camera, target, *, pre_contact_id, earlier_view_id=None
):
    """重新取证当前闭爪状态，只在短抬实际观察到随动后提交抓持通过。"""
    runtime = state.runtime
    contact = state.match(target_id, candidate_id, "before_grasp", camera, target)
    if contact["status"] != "PASS":
        return state.stop("closed_observation", contact)
    candidate_id = contact["candidate_id"]
    state.supporting_view(candidate_id, try_projection=True)
    from roz.functions.geometry.surface_payload import surface_payload_profile

    try:
        hardware = runtime.motion._model()
        profile = surface_payload_profile(
            runtime,
            hardware,
            candidate_id,
            trial_evidence=contact["evidence_event"],
            pre_contact_id=pre_contact_id,
            earlier_view_id=earlier_view_id,
        )
        target_pose = pose_from_sample(sample(runtime, candidate_id, require_unique=False))
    except ValueError as exc:
        return state.result("UNKNOWN", "trial_envelope", str(exc), candidate_id=candidate_id)
    target_pose["position"][2] += 0.06
    lift = state.note(
        "trial_lift_plan", runtime.sensor_motion.plan_trial_lift(target_pose, profile)
    )
    if (
        lift["status"] != "PASS"
        and lift.get("contacts")
        and all(contact.get("source") == "随动包络与实测障碍相交" for contact in lift["contacts"])
    ):
        shorter = {
            **target_pose,
            "position": [*target_pose["position"][:2], target_pose["position"][2] - 0.017],
        }
        short_lift = state.note(
            "short_trial_lift_plan", runtime.sensor_motion.plan_trial_lift(shorter, profile)
        )
        if short_lift["status"] == "PASS":
            lift = short_lift
    before_obs_id = profile["observed_capture_ids"][0]
    prior_obstacles = runtime.sensor_motion.current_obstacle_points(before_obs_id)
    if lift["status"] == "PASS":
        moved = state.move("trial_lift", lift, 1, 130)
    elif lift.get("contacts") and all(
        item.get("source") == "随动包络与实测障碍相交" for item in lift["contacts"]
    ):
        from roz.tools.action.single.trial_lift import visual_trial_lift

        lift, moved = visual_trial_lift(
            state, target_id, candidate_id, camera, target, target_pose, profile
        )
    else:
        moved = lift
    if moved["status"] != "PASS" and not moved.get("actual_steps"):
        return state.stop("trial_lift", moved, candidate_id=candidate_id)
    if moved["status"] != "PASS":
        from roz.tools.action.single.trial_lift import resume_trial

        moved = resume_trial(state, target_id, candidate_id, camera, target, lift, moved)
    # 跟踪可能在物体已抬起后因新视角而停止。此时只取证，仍由随动检查决定阶段结果。
    held_id = moved.get("visual_probe_candidate_id")
    if held_id is None:
        after = state.match(target_id, candidate_id, "after_lift", camera, target)
        if after["status"] != "PASS":
            return state.stop("after_lift", after, candidate_id=candidate_id)
        held_id = after["candidate_id"]
    else:
        after = state.call(
            "after_visual_lift",
            "verify_target",
            target_id=target_id,
            reference_id=candidate_id,
            candidate_id=held_id,
            phase="after_lift",
        )
        if after["status"] != "PASS":
            return state.stop("after_visual_lift", after, candidate_id=candidate_id)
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
