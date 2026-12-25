"""只从同帧 RGB-D 生成相邻物体的桌面落点，不判定任务成功。"""

from roz.tools.perception.common.measurement import read_points, visible_points

RELATIONS = frozenset({"right_of", "left_of", "in_front_of", "behind", "next_to", "between"})


def horizontal_axes(calibration):
    """将主视图右方投影到桌面，前方指向观察者。"""
    import numpy as np

    transform = np.asarray(calibration["T_base_from_camera"], dtype=float)
    right = transform[:2, 0]
    if not np.isfinite(right).all() or np.linalg.norm(right) < 0.5:
        raise ValueError("相机横轴不明确，请换用正向主视图")
    right = right / np.linalg.norm(right)
    front = np.array([right[1], -right[0]])
    if front @ transform[:2, 1] < 0:
        front = -front
    return np.stack([right, front])


def footprint(points, axes):
    """用截尾范围减轻分割边缘少数背景点的影响。"""
    import numpy as np

    xy = points[:, :2] @ axes.T
    if len(xy) < 16 or not np.isfinite(xy).all():
        raise ValueError("可见足迹不足")
    lo, hi = np.quantile(xy, [0.05, 0.95], axis=0)
    return (hi + lo) / 2, (hi - lo) / 2


def centers(ref, held, relation, second=None):
    """对齐垂直于放置方向的中心，沿放置方向分开两物体的可见边缘。"""
    import numpy as np

    center, radius = ref
    current, size = held
    if relation == "between":
        return [("between", (center + second[0]) / 2)]
    directions = {"right_of": (1, 0), "left_of": (-1, 0), "in_front_of": (0, 1), "behind": (0, -1)}
    choices = []
    for side, vector in directions.items():
        if relation not in (side, "next_to"):
            continue
        unit = np.array(vector)
        span = (size + radius) @ np.abs(unit)
        gap = np.clip(0.10 * span, 0.005, 0.015)
        for extra in (gap, 2 * gap, 3 * gap):
            xy = center + unit * (span + extra)
            choices.append((side, xy))
    if relation == "next_to":
        choices.sort(key=lambda pair: np.linalg.norm(pair[1] - current))
    return choices


def support_height(points, xy, *, ceiling=None):
    """只在拟放置点附近找实测的近水平支撑面。"""
    import numpy as np

    local = points[np.sum((points[:, :2] - xy) ** 2, axis=1) <= 0.025**2]
    # 垂直投影可重叠，排除参照物上方的机械臂和悬空持物。
    if ceiling is not None:
        local = local[local[:, 2] <= ceiling]
    if len(local) < 12:
        return None
    z = np.sort(local[:, 2])
    end = np.searchsorted(z, z + 0.005, side="right")
    start = int(np.argmax(end - np.arange(len(z))))
    band = z[start : end[start]]
    if len(band) < max(12, len(z) * 0.5):
        return None
    return float(np.median(band))


def propose_relative_placement(
    runtime, reference_id, candidate_id, relation, second_reference_id=None
):
    """按主视图语义给出当前可见的参考点，供 Agent 或视觉放置程序选用。"""
    import numpy as np

    if relation not in RELATIONS or (relation == "between") != (second_reference_id is not None):
        raise ValueError("仅 between 需要且必须提供第二参照")
    if runtime.access.privileged or runtime.access.sensors != "rgbd":
        raise ValueError("相对放置需要非特权 RGB-D")
    ids = [reference_id, candidate_id]
    if second_reference_id is not None:
        ids.append(second_reference_id)
    result = dict(
        status="UNKNOWN",
        relation=relation,
        reference_id=reference_id,
        candidate_id=candidate_id,
        second_reference_id=second_reference_id,
        clearance_status="NOT_CHECKED",
        candidates=[],
    )
    try:
        items = [runtime.measurements.for_planning(cid) for cid in ids]
        if len(set(ids)) != len(ids) or len({i["obs_id"] for i in items}) != 1:
            raise ValueError("请用同一当前画面中的不同候选")
        frame = runtime.measurements.current(items[0]["obs_id"])
        meta = frame["metadata"]
        if meta["camera"] != "agentview":
            raise ValueError("请在主视图 agentview 中确定方向")
        axes = horizontal_axes(meta["calibration"])
        clouds = [read_points(runtime, item) for item in items]
        boxes = [footprint(points, axes) for points in clouds]
        ceiling = float(np.quantile(clouds[0][:, 2], 0.95)) + 0.005
        ref, held = boxes[:2]
        options = centers(ref, held, relation, boxes[2] if len(boxes) == 3 else None)
        depth = frame["depth"]
        if depth is None:
            raise ValueError("请补拍桌面深度")
        _, cloud = visible_points(
            np.ones_like(depth, dtype=bool), depth, meta["calibration"], min_fraction=0
        )
        if cloud is None:
            raise ValueError("当前帧没有有效深度")
        result.update(
            obs_id=meta["obs_id"],
            footprint_center_base_m=(held[0] @ axes).tolist(),
            reference_center_base_m=(ref[0] @ axes).tolist(),
        )
        for side, center in options:
            xy = center @ axes
            z = support_height(cloud, xy, ceiling=ceiling)
            if z is not None:
                result["candidates"].append(dict(point_base_m=[*xy.tolist(), z], direction=side))
            if len(result["candidates"]) == 3:
                break
        if result["candidates"]:
            result.update(status="PASS", reason="已按当前可见足迹生成落点，未判定放置结果")
        else:
            result["reason"] = "候选附近缺少可见支撑面，请换视角或另选落点"
    except (KeyError, ValueError, OSError) as exc:
        result["reason"] = str(exc) if isinstance(exc, ValueError) else "缺少可复核的观测"
    event = runtime.event("relative_placement", result=result)
    return {**result, "evidence_event": event["id"]}


def tangent_pose(pose, points, proposal, candidate, clearance):
    """使开合轴沿相邻边切向，按转动后的足迹和夹持偏移修正末端位置。"""
    import numpy as np
    from scipy.spatial.transform import Rotation

    center = np.asarray(proposal["footprint_center_base_m"])
    target = np.array(candidate["point_base_m"])
    delta = target[:2] - proposal["reference_center_base_m"]
    if proposal["relation"] == "between":
        delta = delta[::-1] * [1, -1]
    rotation = Rotation.from_quat(pose["quaternion_wxyz"], scalar_first=True)
    jaw = rotation.as_matrix()[:2, 0]
    angle = 0.0
    if np.linalg.norm(jaw) > 0.9 and np.linalg.norm(delta) > 1e-6:
        normal = delta / np.linalg.norm(delta)
        tangent = normal[::-1] * [1, -1]
        angle = (
            np.arctan2(tangent[1], tangent[0]) - np.arctan2(jaw[1], jaw[0]) + np.pi / 2
        ) % np.pi - np.pi / 2
    turn = Rotation.from_rotvec([0, 0, angle])
    planar = turn.as_matrix()[:2, :2]
    if angle and proposal["relation"] != "between":
        xy = points[:, :2] - center
        old = np.quantile(xy @ normal, 0.05)
        new = np.quantile(xy @ planar.T @ normal, 0.05)
        target[:2] += normal * max(0.0, old - new)
    hand = np.array(pose["position"])
    target[:2] += planar @ (hand[:2] - center)
    target[2] += clearance + hand[2] - np.quantile(points[:, 2], 0.10)
    return dict(
        frame="base",
        position=target.tolist(),
        quaternion_wxyz=(turn * rotation).as_quat(scalar_first=True).tolist(),
    )


def carry_relative(state, options, observed):
    """先在高处完成转向和横移，再从实际停点下探，避免边下降边扫过参照物。"""
    approach = []
    for option in options:
        pose = option["target_pose"]
        x, y, z = pose["position"]
        height = max(observed["eef"][2], z + 0.10)
        approach.append({**option, "target_pose": {**pose, "position": [x, y, height]}})
    plan = state.call("relative_approach", "plan_candidates", candidates=approach)
    if plan["status"] != "PASS":
        return plan
    moved = state.move("relative_approach", plan["plan"], 1, 280)
    if moved["status"] != "PASS":
        return moved
    index = plan["selected_index"]
    descent = state.call(
        "relative_descent", "plan_motion", target_pose=options[index]["target_pose"]
    )
    return dict(
        status=descent["status"], plan=descent, selected_index=index, reason=descent.get("reason")
    )
