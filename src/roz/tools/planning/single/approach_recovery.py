"""空爪接近停滞后，用本轮观测为原目标尝试一次不同的接近位姿。"""

GRASP_RESERVE = 100
MIN_RETRY_STEPS = 24
MAX_RETRY_STEPS = 160


def initial_cap(state):
    """预算充足时为一次改路保留余量。常规单条轨迹仍以 400 步封顶。"""
    remaining = state.remaining()
    reserve = GRASP_RESERVE + MIN_RETRY_STEPS
    return min(400, remaining - reserve) if remaining >= 2 * reserve else 400


def eligible(state, execution):
    """只接手执行过的跟踪停滞，给后续抓取保留动作余量。"""
    return (
        execution.get("stop_code") in {"step_limit", "stalled", "pace_limit"}
        and execution.get("actual_steps", 0) > 0
        and state.remaining() >= GRASP_RESERVE + MIN_RETRY_STEPS
    )


def can_reserve(state, primary_cap):
    return state.remaining() - primary_cap >= GRASP_RESERVE + MIN_RETRY_STEPS


def weak_rim(choice):
    """薄边两侧共同可见的接触长度不足时，保留候选但降低优先级。"""
    return (
        choice.get("contact_evidence") == "visible_local_rim"
        and choice.get("bilateral_support_m", 0) < 0.008
    )


def shortest_approaches(runtime, candidates):
    """以候选接近位的最大关节转角排序，再由原有规划和接触预检决定可执行性。"""
    import numpy as np

    from roz.functions.kinematics.pose_ik import inverse_kinematics

    if len(candidates) < 2:
        return candidates
    hardware = runtime.motion._model()
    if hardware is None:
        return candidates
    choices = []
    for choice in candidates:
        runtime.guard()
        result = inverse_kinematics(
            runtime.sensor_motion.pyroki_socket, hardware, choice["approach_pose"]
        )
        travel = float("inf")
        if result["status"] == "PASS":
            travel = float(np.max(np.abs(np.asarray(result["joints"]) - hardware.current_q)))
        choices.append(((weak_rim(choice), travel), choice))
    choices.sort(key=lambda value: value[0])
    return [choice for _, choice in choices]


def planned_joint_travel(plan):
    """累加已检查路径各段最大关节增量，保留绕行产生的代价。"""
    import numpy as np

    waypoints = np.asarray(plan["waypoints"], dtype=float)
    return float(np.max(np.abs(np.diff(waypoints, axis=0)), axis=1).sum())


def recover(state, target_id, observation, plan, *, rank_grasps):
    import math

    from roz.functions.evidence.evidence import sample
    from roz.tools.perception.common.target_identity import maximum_gripper_opening

    candidate_id = observation["candidate_id"]
    same = state.match(
        target_id, candidate_id, "before_grasp", observation["camera"], observation["target"]
    )
    if same["status"] != "PASS":
        return same, candidate_id, None
    candidate_id = same["candidate_id"]
    current = sample(state.runtime, candidate_id, require_unique=False)
    maximum = maximum_gripper_opening(state.runtime)
    if maximum is None or current["opening"] < maximum - 0.005:
        return {"status": "UNKNOWN", "reason": "局部改路前未确认夹爪全开"}, candidate_id, None

    proposals = state.call("approach_retry_geometry", "grasp_candidates", candidate_id=candidate_id)
    if proposals["status"] != "PASS":
        return proposals, candidate_id, None
    _, ranked = rank_grasps(proposals["candidates"], current)
    failed_pose = plan["target_pose"]
    choices = []
    for choice in ranked:
        alternative = choice["approach_pose"]
        same_position = math.dist(failed_pose["position"], alternative["position"]) <= 0.015
        same_rotation = abs(
            sum(
                a * b
                for a, b in zip(failed_pose["quaternion_wxyz"], alternative["quaternion_wxyz"])
            )
        ) >= math.cos(0.125)
        if not (same_position and same_rotation):
            choices.append({"target_pose": alternative, "preview_grasp": choice["grasp_pose"]})
    if not choices:
        return (
            {"status": "UNKNOWN", "reason": "原目标当前没有不同的可见接近位姿"},
            candidate_id,
            None,
        )
    planned = state.call("approach_retry_plan", "plan_candidates", candidates=choices[:3])
    if planned["status"] != "PASS":
        return planned, candidate_id, None
    budget = min(MAX_RETRY_STEPS, state.remaining() - GRASP_RESERVE)
    execution = state.move("approach_retry", planned["plan"], -1, budget)
    return execution, candidate_id, planned["plan"]
