"""把参数已确定的查询合为一次模型往返，逐项保留宿主证据。"""

import json

PLAN_TOOLS = frozenset({"plan_motion", "plan_joint_path", "plan_candidates"})


def _sensor_packet(packet):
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


def observation_for_model(command, result):
    """只在模型侧引用同帧重复状态。保留程序的不同步状态、诊断、预算和自定义输出。"""
    if not isinstance(result, dict):
        return result
    if command == "observe":
        return _sensor_packet(result)
    packet = result.get("observation")
    if command != "execute" or not isinstance(packet, dict):
        return result
    visible = {**result, "observation": _sensor_packet(packet)}
    output = result.get("program_output")
    state = packet.get("observation")
    if not isinstance(output, dict) or not isinstance(state, dict) or not state:
        return visible
    # 只识别标准 worker 的单个 result 回执。不能把任意 stdout 当作协议。
    text = output.get("stdout")
    try:
        data = json.loads(text)
        if (
            not isinstance(data, dict)
            or set(data) != {"result"}
            or not isinstance(data["result"], dict)
            or json.dumps(data["result"].get("actual")) != json.dumps(state)
            or json.dumps(data, ensure_ascii=False, allow_nan=False) + "\n" != text
        ):
            return visible
        data["result"]["actual"] = {"same_as": "observation.observation"}
        visible["program_output"] = {
            **output,
            "stdout": json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
        }
    except (ValueError, TypeError, RecursionError):
        return visible
    return visible


# 这些工具可以登记新的观测或候选，但不会执行动作、切换分支或登记任务结论。
QUERIES = frozenset(
    {
        "capture",
        "measure",
        "measure_region",
        "propose_contact_alignment",
        "measure_color",
        "inspect_candidate",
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


def query_batch(payload, handle):
    """先校验全部查询，再顺序复用普通工具入口及访问检查。"""
    calls = payload.get("calls")
    if set(payload) != {"calls"} or not isinstance(calls, list) or not 1 <= len(calls) <= 6:
        raise ValueError("batch requires 1..6 queries")
    for call in calls:
        if (
            not isinstance(call, dict)
            or set(call) != {"name", "arguments"}
            or not isinstance(call["name"], str)
            or call["name"] not in QUERIES
            or not isinstance(call["arguments"], dict)
        ):
            raise ValueError("batch accepts only declared queries with an arguments object")
    results, visible_results, images, image_records = [], [], [], {}
    for call in calls:
        reply, record = handle("robot", {"command": "tool", "payload": call})
        result = dict(name=call["name"], ok=reply["success"], result=record.get("result", record))
        if "inline_image" in record:
            result["inline_image_index"] = len(images) + 1
            image_records[str(result["inline_image_index"])] = record["inline_image"]
            images.extend(item for item in reply["contentItems"] if item["type"] == "inputImage")
        results.append(result)
        # 按普通入口的同一回执展示，包括按需返回完整航点的请求。
        visible_results.append({**result, "result": json.loads(reply["contentItems"][0]["text"])})
    return {
        "success": True,
        "contentItems": [
            {
                "type": "inputText",
                "text": json.dumps(
                    {"results": visible_results}, ensure_ascii=False, separators=(",", ":")
                ),
            },
            *images,
        ],
    }, {"results": results, "inline_images": image_records}


def compare_candidates(payload, handle):
    """按候选顺序返回原图局部与证据，身份由模型结合全景判断。"""
    ids = payload.get("candidate_ids")
    if (
        set(payload) != {"candidate_ids"}
        or not isinstance(ids, list)
        or not 2 <= len(ids) <= 6
        or any(not isinstance(i, str) or not i.strip() for i in ids)
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("compare_candidates requires 2..6 distinct candidate IDs")
    calls = [{"name": "inspect_candidate", "arguments": {"candidate_id": i}} for i in ids]
    reply, record = query_batch({"calls": calls}, handle)
    visible = json.loads(reply["contentItems"][0]["text"])
    for i, item, evidence in zip(ids, visible["results"], record["results"], strict=True):
        item["candidate_id"] = evidence["candidate_id"] = i
    reply["contentItems"][0]["text"] = json.dumps(visible, ensure_ascii=False)
    return reply, record
