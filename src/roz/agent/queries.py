"""把参数已确定的查询合为一次模型往返，逐项保留宿主证据。"""

import json


# 这些工具可以登记新的观测或候选，但不会执行动作、切换分支或登记任务结论。
QUERIES = frozenset(
    {
        "capture",
        "measure",
        "measure_region",
        "measure_color",
        "inspect_candidate",
        "triangulate",
        "solve_ik",
        "grasp_candidates",
        "placement_candidates",
        "basket_opening",
        "propose_grasps",
        "check_collision",
        "plan_motion",
        "plan_joint_path",
    }
)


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
    results, images, image_records = [], [], {}
    for call in calls:
        reply, record = handle("robot", {"command": "tool", "payload": call})
        result = dict(name=call["name"], ok=reply["success"], result=record.get("result", record))
        if "inline_image" in record:
            result["inline_image_index"] = len(images) + 1
            image_records[str(result["inline_image_index"])] = record["inline_image"]
            images.extend(item for item in reply["contentItems"] if item["type"] == "inputImage")
        results.append(result)
    summary = {"results": results}
    return {
        "success": True,
        "contentItems": [
            {"type": "inputText", "text": json.dumps(summary, ensure_ascii=False)},
            *images,
        ],
    }, {**summary, "inline_images": image_records}
