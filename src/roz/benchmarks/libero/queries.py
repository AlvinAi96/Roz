"""筛选可合并查询，精简重复标定和路径采样点。"""

import json

PLAN_TOOLS = frozenset({"plan_motion", "plan_joint_path", "plan_candidates"})


def sensor_packet(packet):
    """只合并同一份回执内完全相同的相机标定，原始观测仍供宿主复核。"""
    state = packet.get("observation")
    calibration = packet.get("calibration")
    if (
        isinstance(state, dict)
        and isinstance(calibration, dict)
        and calibration
        and json.dumps(state.get("camera_calibration")) == json.dumps(calibration)
    ):
        state = {**state, "camera_calibration": {"same_as": "calibration"}}
        return {**packet, "observation": state}
    return packet


# 这些工具可以登记新的观测或候选，但不会执行动作、切换分支或登记任务结论。
QUERIES = frozenset(
    {
        "measure",
        "measure_region",
        "propose_contact_alignment",
        "measure_color",
        "triangulate",
        "solve_ik",
        "prepare_grasp",
        "grasp_candidates",
        "propose_relative_placement",
        "placement_candidates",
        "basket_opening",
        "propose_grasps",
        "check_collision",
        "plan_motion",
        "plan_joint_path",
        "plan_candidates",
    }
)


def result_for_model(name, result, *, include_waypoints=False):
    """规划只发送可执行引用、端点和诊断。完整采样轨迹仍留在宿主回执。"""
    if not isinstance(result, dict):
        return result
    if name in ("plan_candidates", "prepare_grasp") and isinstance(result.get("plan"), dict):
        return {
            **result,
            "plan": result_for_model(
                "plan_motion", result["plan"], include_waypoints=include_waypoints
            ),
        }
    if name not in ("plan_motion", "plan_joint_path"):
        return result
    compact = dict(result)
    path = compact.get("waypoints") if include_waypoints else compact.pop("waypoints", None)
    if path:
        compact.update(waypoint_count=len(path), start_joints=path[0], goal_joints=path[-1])
    region = compact.get("contact_region")
    if isinstance(region, dict) and "grip_patch_local" in region:
        compact["contact_region"] = {
            key: value for key, value in region.items() if key != "grip_patch_local"
        }
        compact["contact_region"]["grip_patch_point_count"] = len(region["grip_patch_local"])
    if isinstance(compact.get("held_profile"), dict):
        profile = dict(compact["held_profile"])
        for field in ("points_gripper_m", "convex_hull", "observed_sample_indices"):
            profile.pop(field, None)
        if isinstance(profile.get("lift_evidence"), dict):
            profile["lift_evidence"] = {
                key: value
                for key, value in profile["lift_evidence"].items()
                if key != "surface_gripper_m"
            }
        compact["held_profile"] = profile
    return compact
