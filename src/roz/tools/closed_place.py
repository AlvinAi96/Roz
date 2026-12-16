"""按可见支撑面或容器开口放置，复核持物身份和松爪后的稳定关系。"""

from roz.tools.evidence import sample
from roz.tools.manipulation_evidence import Manipulation, pose_from_sample, static_destination
from roz.tools.measurement import read_points
from roz.tools.target_identity import verified_samples


def place_visible(
    runtime, target_id, held_candidate_id, destination_id, relation, *, max_steps=500
):
    state = Manipulation(runtime, "place_visible", max_steps)
    if not state.enabled or relation not in ("on", "inside"):
        return state.result("UNKNOWN", "admission", "需要非特权 RGB-D、关节控制和已支持的放置关系")
    try:
        held = runtime.measurements.for_planning(held_candidate_id)
        destination = sample(runtime, destination_id, require_unique=False)
        if held_candidate_id == destination_id or held["target"] == destination["target"]:
            raise ValueError("目的地与持物须有独立的观测")
        identity = runtime.measurements.identities.get(target_id, {})
        phase = identity.get("samples", {}).get(held_candidate_id)
        if phase not in ("after_lift", "while_held"):
            raise ValueError("须先通过本轮目标的抬升或持物核对")
        verified_samples(runtime, target_id, {held_candidate_id: phase})
        held_obs = sample(runtime, held_candidate_id, require_unique=False)
    except ValueError as exc:
        return state.result("UNKNOWN", "reference", str(exc))

    for attempt in range(3):
        destination_now = reacquire_destination(state, destination_id, destination)
        if destination_now["status"] != "PASS":
            return state.stop("destination", destination_now, held_candidate_id=held_candidate_id)
        proposal = state.call(
            "placement_region",
            "placement_candidates",
            reference_id=destination_now["candidate_id"],
            candidate_id=held_candidate_id,
            relation=relation,
        )
        if proposal["status"] != "PASS":
            return state.stop("placement_region", proposal, held_candidate_id=held_candidate_id)
        state.supporting_view(held_candidate_id)
        options = release_candidates(runtime, held, held_obs, proposal)
        plan = state.call("carry_plan", "plan_candidates", candidates=options)
        if plan["status"] != "PASS":
            return state.stop("carry_plan", plan, held_candidate_id=held_candidate_id)
        target_pose = options[plan["selected_index"]]["target_pose"]
        moved = state.move("carry", plan["plan"], 1, 280)
        if moved["status"] != "PASS" and not moved.get("actual_steps"):
            return state.stop("carry", moved, held_candidate_id=held_candidate_id)
        at_goal = state.match(
            target_id, held_candidate_id, "while_held", held_obs["camera"], held["target"]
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
            )
        # 已移动的旧轨迹随场景版次失效。继续前必须核对持物并用当前图重算路线。
        held_candidate_id = at_goal["candidate_id"]
        if attempt == 2 or not state.remaining():
            return state.stop("carry", moved, held_candidate_id=held_candidate_id)
        held = runtime.measurements.for_planning(held_candidate_id)
        held_obs = sample(runtime, held_candidate_id, require_unique=False)


def release_candidates(runtime, item, observed, proposal):
    """按实际持物相对夹爪的偏移计算放置位置，保留可见面以上的释放间距。"""
    import numpy as np

    points = read_points(runtime, item)
    pose = pose_from_sample(observed)
    center = np.asarray(proposal["footprint_center_base_m"])
    height = float(np.quantile(points[:, 2], 0.03))
    options = []
    for clearance in (0.018, 0.030):
        for candidate in proposal["candidates"][:3]:
            target = np.array(candidate["point_base_m"])
            offset = np.r_[target[:2] - center, target[2] + clearance - height]
            options.append(
                {
                    "target_pose": {
                        **pose,
                        "position": (np.asarray(pose["position"]) + offset).tolist(),
                    },
                    "held_candidate_id": item["candidate_id"],
                }
            )
    return options


def reacquire_destination(state, reference_id, observation):
    measured = state.measure(
        "destination", observation["camera"], observation["target"], reference_id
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
    state, target_id, held_id, target_pose, anchor_id, destination, held_obs, relation
):
    opened = state.hand("open")
    if opened["status"] != "PASS":
        return state.stop("release", opened)
    up = {
        **target_pose,
        "position": [*target_pose["position"][:2], target_pose["position"][2] + 0.065],
    }
    retreat = state.call("retreat_plan", "plan_motion", target_pose=up)
    if retreat["status"] == "PASS":
        moved = state.move("retreat", retreat, -1, 85)
        if moved["status"] != "PASS":
            return state.stop("retreat", moved)
    camera, target = held_obs["camera"], held_obs["target"]
    first = state.match(target_id, held_id, "after_release", camera, target)
    if first["status"] != "PASS":
        return state.stop("after_release", first)
    if state.remaining() < 6:
        return state.result("UNKNOWN", "settle", "动作预算不足以复核松爪后稳定")
    runtime = state.runtime
    actual = runtime.access.observation(runtime.backend.observe(), runtime.meta["instruction"])
    state.call(
        "settle", "step", action=runtime.backend.joint_action(actual["joints"], -1), repeat=6
    )
    second = state.match(target_id, first["candidate_id"], "after_release", camera, target)
    if second["status"] != "PASS":
        return state.stop("release_stability", second)
    current = reacquire_destination(state, anchor_id, destination)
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
    )
