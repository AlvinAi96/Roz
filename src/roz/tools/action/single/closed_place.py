"""按可见支撑面或容器开口放置，复核持物身份和松爪后的稳定关系。"""

from roz.functions.evidence.evidence import sample
from roz.functions.evidence.manipulation_evidence import (
    Manipulation,
    pose_from_sample,
    static_destination,
)
from roz.tools.perception.common.measurement import read_points
from roz.tools.planning.common.relative_placement import RELATIONS, carry_relative, tangent_pose
from roz.tools.perception.common.target_identity import verified_samples


def place_visible(
    runtime,
    target_id,
    held_candidate_id,
    destination_id,
    relation,
    *,
    max_steps=500,
    withdraw_after_release=True,
    second_reference_id=None,
):
    from roz.functions.geometry.destination_preparation import DestinationPreparation

    if relation in RELATIONS:
        return place(
            runtime,
            target_id,
            held_candidate_id,
            destination_id,
            relation,
            max_steps,
            withdraw_after_release=withdraw_after_release,
            second_reference_id=second_reference_id,
        )
    if second_reference_id is not None:
        raise ValueError("只有 between 需要第二参照")
    preparation = None
    try:
        preparation = DestinationPreparation(runtime, destination_id, relation)
    except (OSError, ValueError, KeyError):
        # 归档缺失时保留现有的重新取证路径。
        pass
    try:
        return place(
            runtime,
            target_id,
            held_candidate_id,
            destination_id,
            relation,
            max_steps,
            preparation,
            withdraw_after_release=withdraw_after_release,
        )
    finally:
        if preparation is not None:
            preparation.close()


def place(
    runtime,
    target_id,
    held_candidate_id,
    destination_id,
    relation,
    max_steps,
    preparation=None,
    *,
    withdraw_after_release=True,
    second_reference_id=None,
):
    if type(withdraw_after_release) is not bool:
        raise ValueError("withdraw_after_release 须为布尔值")
    state = Manipulation(runtime, "place_visible", max_steps)
    visual = getattr(runtime, "visual_execution", False)
    relative = visual and relation in RELATIONS
    if not state.enabled or (not relative and relation not in ("on", "inside")):
        return state.result("UNKNOWN", "admission", "需要非特权 RGB-D、关节控制和已支持的放置关系")
    try:
        held = runtime.measurements.for_planning(held_candidate_id)
        destination = sample(runtime, destination_id, require_unique=False)
        if held_candidate_id == destination_id or (
            not relative and held["target"] == destination["target"]
        ):
            raise ValueError("目的地与持物须有独立的观测")
        identity = runtime.measurements.identities.get(target_id, {})
        phase = identity.get("samples", {}).get(held_candidate_id)
        if not visual:
            if phase not in ("after_lift", "while_held"):
                raise ValueError("须先通过本轮目标的抬升或持物核对")
            verified_samples(runtime, target_id, {held_candidate_id: phase})
        held_obs = sample(runtime, held_candidate_id, require_unique=False)
    except ValueError as exc:
        return state.result("UNKNOWN", "reference", str(exc))

    tried_clearance = False
    view_retries = 0
    for attempt in range(4):
        if relative:
            step = "relative_placement"
            proposal = state.call(
                step,
                "propose_relative_placement",
                reference_id=destination_id,
                candidate_id=held_candidate_id,
                relation=relation,
                second_reference_id=second_reference_id,
            )
        else:
            destination_now = reacquire_destination(
                state, destination_id, destination, held_obs["obs_id"], preparation
            )
            step, proposal = placement_proposal(state, held_candidate_id, relation, destination_now)
        if proposal["status"] != "PASS":
            if relation == "inside" and view_retries < 2 and attempt < 3:
                from roz.functions.geometry.placement_view import adjust_placement_view

                view_retries += 1
                recovered = adjust_placement_view(
                    state,
                    target_id,
                    held,
                    runtime.measurements.candidates[destination_id],
                    held_obs,
                )
                if recovered is not None:
                    if recovered["status"] != "PASS":
                        return state.stop("while_held", recovered)
                    held_candidate_id = recovered["candidate_id"]
                    held = runtime.measurements.for_planning(held_candidate_id)
                    held_obs = sample(runtime, held_candidate_id, require_unique=False)
                    continue
            return state.stop(step, proposal, held_candidate_id=held_candidate_id)
        if not relative:
            state.supporting_view(held_candidate_id)
        options = release_candidates(runtime, held, held_obs, proposal)
        if relative:
            plan = carry_relative(state, options, held_obs)
        else:
            plan = plan_carry(state, options, held_obs)
        if plan["status"] != "PASS" and plan.get("start_blocked") and not tried_clearance:
            tried_clearance = True
            clearance = state.note(
                "carry_start_clearance",
                runtime.sensor_motion.plan_payload_clearance(held_candidate_id),
            )
            if clearance["status"] == "PASS":
                escape = state.move("carry_start_clearance", clearance, 1, 40)
                if escape["status"] != "PASS":
                    return state.stop(
                        "carry_start_clearance", escape, held_candidate_id=held_candidate_id
                    )
                at_escape = state.match(
                    target_id,
                    held_candidate_id,
                    "while_held",
                    held_obs["camera"],
                    held["target"],
                    alternate_view=True,
                    prompt_fallback=True,
                )
                if at_escape["status"] != "PASS":
                    return state.stop("while_held", at_escape)
                held_candidate_id = at_escape["candidate_id"]
                held = runtime.measurements.for_planning(held_candidate_id)
                held_obs = sample(runtime, held_candidate_id, require_unique=False)
                continue
        if plan["status"] != "PASS":
            return state.stop("carry_plan", plan, held_candidate_id=held_candidate_id)
        target_pose = options[plan["selected_index"]]["target_pose"]
        moved = state.move("carry", plan["plan"], 1, 280)
        if visual:
            if moved["status"] != "PASS":
                return state.stop("carry", moved, held_candidate_id=held_candidate_id)
            return release_and_check(
                state,
                target_id,
                held_candidate_id,
                target_pose,
                destination_id,
                destination,
                held_obs,
                relation,
                preparation,
                withdraw_after_release=withdraw_after_release,
            )
        refresh_payload = payload_obstructed(moved)
        if moved["status"] != "PASS" and not moved.get("actual_steps") and not refresh_payload:
            return state.stop("carry", moved, held_candidate_id=held_candidate_id)
        at_goal = state.match(
            target_id,
            held_candidate_id,
            "while_held",
            held_obs["camera"],
            held["target"],
            alternate_view=True,
            prompt_fallback=True,
        )
        if at_goal["status"] != "PASS":
            return state.stop("while_held", at_goal)
        for _ in range(2):
            if not payload_obstructed(moved) or not state.remaining():
                break
            current_id = at_goal["candidate_id"]
            state.supporting_view(current_id)
            # 从实际停止处换路线。重复同一条路线会在下一次更新障碍图时撞到同一个约束。
            retry = state.note(
                "carry_recheck",
                runtime.sensor_motion.plan_motion(
                    target_pose=target_pose,
                    held_candidate_id=current_id,
                    elevated=True,
                ),
            )
            if retry["status"] != "PASS":
                if (
                    not tried_clearance
                    and attempt < 2
                    and retry.get("collision_endpoint") == "start"
                    and payload_obstructed(retry)
                ):
                    tried_clearance = True
                    clearance = state.note(
                        "carry_clearance", runtime.sensor_motion.plan_payload_clearance(current_id)
                    )
                    if clearance["status"] == "PASS":
                        retreat = state.move("carry_clearance", clearance, 1, 40)
                        if retreat["status"] != "PASS":
                            return state.stop(
                                "carry_clearance", retreat, held_candidate_id=current_id
                            )
                        at_goal = state.match(
                            target_id,
                            current_id,
                            "while_held",
                            held_obs["camera"],
                            held["target"],
                            alternate_view=True,
                            prompt_fallback=True,
                        )
                        if at_goal["status"] != "PASS":
                            return state.stop("while_held", at_goal)
                break
            moved = state.move("carry_recheck", retry, 1, 280)
            if not moved.get("actual_steps"):
                break
            at_goal = state.match(
                target_id,
                current_id,
                "while_held",
                held_obs["camera"],
                held["target"],
                alternate_view=True,
                prompt_fallback=True,
            )
            if at_goal["status"] != "PASS":
                return state.stop("while_held", at_goal)
        if moved["status"] == "PASS":
            return release_and_check(
                state,
                target_id,
                at_goal["candidate_id"],
                target_pose,
                destination_id,
                destination,
                held_obs,
                relation,
                preparation,
                withdraw_after_release=withdraw_after_release,
            )
        # 已移动的旧轨迹随场景版次失效。继续前必须核对持物并用当前图重算路线。
        held_candidate_id = at_goal["candidate_id"]
        if attempt == 3 or not state.remaining():
            return state.stop("carry", moved, held_candidate_id=held_candidate_id)
        held = runtime.measurements.for_planning(held_candidate_id)
        held_obs = sample(runtime, held_candidate_id, require_unique=False)


def placement_proposal(state, candidate_id, relation, destination_now):
    """仅以复核后的当前口沿或支撑面提出释放区。"""
    if destination_now["status"] != "PASS":
        return "destination", destination_now
    args = dict(
        reference_id=destination_now["candidate_id"], candidate_id=candidate_id, relation=relation
    )
    prepared = destination_now.get("prepared_region")
    if prepared is None:
        return "placement_region", state.call("placement_region", "placement_candidates", **args)
    from roz.tools.planning.common.placement_geometry import placement_from_observation

    return "placement_region", state.note(
        "placement_region",
        placement_from_observation(state.runtime, **args, prepared_region=prepared),
    )


def plan_carry(state, options, observed):
    """只对有明显横移的搬运优先抬升，近处放回保持直接规划。"""
    from math import dist

    start = pose_from_sample(observed)["position"]
    first = options[0]["target_pose"]["position"]
    tried_first = dist(start[:2], first[:2]) >= 0.08
    if tried_first:
        elevated = state.note(
            "carry_elevated_plan",
            state.runtime.sensor_motion.plan_motion(**options[0], elevated=True),
        )
        if elevated["status"] == "PASS":
            return {"status": "PASS", "plan": elevated, "selected_index": 0}
    plan = state.call("carry_plan", "plan_candidates", candidates=options)
    if (
        plan["status"] != "PASS"
        and not plan.get("start_blocked")
        and not plan.get("held_geometry_unavailable")
    ):
        offset = int(tried_first)
        for index, option in enumerate(options[offset : offset + 2], start=offset):
            elevated = state.note(
                "carry_elevated_plan",
                state.runtime.sensor_motion.plan_motion(**option, elevated=True),
            )
            if elevated["status"] == "PASS":
                return {"status": "PASS", "plan": elevated, "selected_index": index}
    return plan


def payload_obstructed(result):
    contacts = result.get("contacts", ())
    return bool(contacts) and all(c.get("source") == "随动包络与实测障碍相交" for c in contacts)


def visible_support_rim(runtime, proposal):
    """仅在视觉表面放置时，用本次目的地的实测点找可能挡住手指的圆沿。"""
    if proposal.get("relation") != "on" or proposal.get("clearance_status") != "NOT_CHECKED":
        return None
    import numpy as np

    from roz.tools.planning.single.cylinder import fit_rim

    reference = runtime.measurements.for_planning(proposal["reference_id"])
    points = read_points(runtime, reference)
    try:
        rim = fit_rim(points)
    except ValueError:
        return None
    region = proposal["region"]
    x, y, top = rim["center_base_m"]
    if top <= region["height_m"] + region["margin_m"]:
        return None
    # 遮挡可能使可见平面偏向一侧。只有圆心下方也实测到支撑点，才允许对中。
    distance = np.linalg.norm(points - [x, y, region["height_m"]], axis=1)
    rim["center_supported"] = bool(distance.min() <= region["margin_m"])
    return rim


def release_candidates(runtime, item, observed, proposal):
    """按实际持物相对夹爪的偏移计算放置位置，保留可见面以上的释放间距。"""
    from math import dist

    import numpy as np

    points = read_points(runtime, item)
    pose = pose_from_sample(observed)
    center = np.asarray(proposal["footprint_center_base_m"])
    rim = visible_support_rim(runtime, proposal)
    # 视觉路径对掩码边缘漏入的背景深度使用稳健分位数。
    quantile = 0.10 if proposal.get("clearance_status") == "NOT_CHECKED" else 0.03
    height = float(np.quantile(points[:, 2], quantile))
    options = []
    for clearance in (0.018, 0.030):
        for candidate in proposal["candidates"][:3]:
            if proposal.get("relation") in RELATIONS:
                options.append(
                    dict(
                        target_pose=tangent_pose(pose, points, proposal, candidate, clearance),
                        held_candidate_id=item["candidate_id"],
                    )
                )
                continue
            target = np.array(candidate["point_base_m"])
            offset = np.r_[target[:2] - center, target[2] + clearance - height]
            position = np.asarray(pose["position"]) + offset
            # 凹面最宽的平面可能在底部。落点在圆沿内时，松爪前手指也应留在沿上方。
            if rim:
                xy = rim["center_base_m"][:2]
                top = rim["center_base_m"][2]
                if position[2] < top + clearance and dist(target[:2], xy) < rim["diameter_m"] / 2:
                    position[2] = top + clearance
                    if rim["center_supported"]:
                        position[:2] += xy - target[:2]
            options.append(
                {
                    "target_pose": {
                        **pose,
                        "position": position.tolist(),
                    },
                    "held_candidate_id": item["candidate_id"],
                }
            )
    return options


def reacquire_destination(state, reference_id, observation, current_obs_id, preparation=None):
    measurements = state.runtime.measurements
    current = measurements.current(current_obs_id)
    if current is None or current["metadata"]["camera"] != observation["camera"]:
        frame = state.capture("destination", observation["camera"], reference_id)
        if frame["status"] != "PASS":
            return frame
        current_obs_id = frame["obs_id"]
    if preparation is not None:
        verified = state.note("verify_prepared_destination", preparation.confirm(current_obs_id))
        if verified["status"] == "PASS":
            return verified
    measured = state.call(
        "destination", "measure", obs_id=current_obs_id, target=observation["target"]
    )
    if measured["status"] != "PASS":
        return measured
    try:
        candidate_id = static_destination(
            state.runtime,
            reference_id,
            [
                item["candidate_id"]
                for item in measured["candidates"]
                if item["quality"]["usable_3d"]
            ],
        )
    except ValueError as exc:
        return {
            "status": "UNKNOWN",
            "reason": str(exc),
            "evidence_event": measured["evidence_event"],
        }
    return {
        "status": "PASS",
        "candidate_id": candidate_id,
        "evidence_event": measured["evidence_event"],
    }


def release_and_check(
    state,
    target_id,
    held_id,
    target_pose,
    anchor_id,
    destination,
    held_obs,
    relation,
    preparation=None,
    *,
    withdraw_after_release=True,
):
    opened = state.hand("open")
    if opened["status"] != "PASS":
        return state.stop("release", opened)
    retreat_status = "NOT_CHECKED"
    if withdraw_after_release:
        up = {
            **target_pose,
            "position": [*target_pose["position"][:2], target_pose["position"][2] + 0.065],
        }
        retreat = state.call("retreat_plan", "plan_motion", target_pose=up)
        if retreat["status"] == "PASS":
            moved = state.move("retreat", retreat, -1, 85)
            retreat = moved
            if moved["status"] != "PASS" and moved.get("actual_steps"):
                return state.stop("retreat", moved)
        # 零动作停止后的夹爪保持原位。驻停判定与放置证据分别保存。
        retreat_status = retreat["status"]
    if getattr(state.runtime, "visual_execution", False):
        return state.result(
            "PASS",
            "release",
            "松爪动作已完成，由 Agent 根据当前画面判断放置",
            target_id=target_id,
            retreat_status=retreat_status,
            placement_status="NOT_CHECKED",
        )
    camera, target = held_obs["camera"], held_obs["target"]
    first = state.match(
        target_id,
        held_id,
        "after_release",
        camera,
        target,
        alternate_view=True,
        prompt_fallback=True,
    )
    if first["status"] != "PASS":
        return state.stop("after_release", first)
    runtime = state.runtime
    camera = sample(runtime, first["candidate_id"], require_unique=False)["camera"]
    if state.remaining() < 6:
        return state.result("UNKNOWN", "settle", "动作预算不足以复核松爪后稳定")
    actual = runtime.access.observation(runtime.backend.observe(), runtime.meta["instruction"])
    state.call(
        "settle", "step", action=runtime.backend.joint_action(actual["joints"], -1), repeat=6
    )
    second = state.match(
        target_id, first["candidate_id"], "after_release", camera, target, prompt_fallback=True
    )
    if second["status"] != "PASS":
        return state.stop("release_stability", second)
    release_observation = sample(runtime, second["candidate_id"], require_unique=False)
    current = reacquire_destination(
        state, anchor_id, destination, release_observation["obs_id"], preparation
    )
    if current["status"] != "PASS" and preparation is not None and relation == "inside":
        continued = preparation.confirm_after_release(release_observation["obs_id"])
        if continued is not None:
            current = state.note("verify_released_destination", continued)
    if current["status"] != "PASS":
        return state.stop("destination", current)
    check = state.call(
        "check_place",
        "check_place",
        first_id=first["candidate_id"],
        after_id=second["candidate_id"],
        reference_id=current["candidate_id"],
        relation_kind=relation,
        target_id=target_id,
        destination_anchor_id=anchor_id,
    )
    return state.result(
        check["status"],
        "check_place",
        check["reason"],
        target_id=target_id,
        candidate_id=second["candidate_id"],
        destination_id=current["candidate_id"],
        retreat_status=retreat_status,
    )
