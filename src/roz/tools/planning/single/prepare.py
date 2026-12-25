"""单帧公开视觉候选与接近规划，暂存于本轮测量对象。"""

from roz.tools.action.single.closed_grasp import rank_grasps
from roz.tools.planning.single.cylinder import grasp_candidates
from roz.functions.evidence.evidence import sample


def choose(items, pixel):
    """同类物体重叠时返回歧义，交由观察者决定。"""
    if pixel is not None and (
        not isinstance(pixel, list)
        or len(pixel) != 2
        or any(type(x) is not int or x < 0 for x in pixel)
    ):
        raise ValueError("pixel_xy 须为原图非负整数像素坐标")
    options = []
    for item in items:
        x, y, right, bottom = item["bbox_xyxy"]
        if pixel is None or (x <= pixel[0] < right and y <= pixel[1] < bottom):
            options.append(item)
    if len(options) == 1 and options[0]["quality"]["usable_3d"]:
        return options[0]["candidate_id"]
    return None


def prepare_grasp(runtime, obs_id, target, pixel_xy=None):
    """只准备接近轨迹，不登记目标、不发动作、不判定抓取。"""
    if runtime.access.privileged or runtime.access.sensors != "rgbd":
        raise ValueError("需要非特权 RGB-D")
    measurements = runtime.measurements
    found = measurements.measure(obs_id, target)
    options = found["candidates"]
    cid = choose(options, pixel_xy)
    result = dict(
        status="UNKNOWN",
        obs_id=obs_id,
        candidates=[
            {k: item[k] for k in ("candidate_id", "bbox_xyxy", "quality")} for item in options
        ],
    )
    if cid is None:
        return dict(result, reason=found.get("reason", "请根据画面消歧或补充深度"))
    result["candidate_id"] = cid
    geometry = grasp_candidates(runtime, cid, expanded=True)
    if geometry["status"] != "PASS":
        return dict(result, reason=geometry.get("reason", "可见抓取几何不足"))
    _, ranked = rank_grasps(geometry["candidates"], sample(runtime, cid, require_unique=False))
    if not ranked:
        return dict(result, reason="没有可用接近位姿")
    planned = runtime.sensor_motion.plan_candidates(
        [dict(target_pose=c["approach_pose"], preview_grasp=c["grasp_pose"]) for c in ranked[:6]],
        check_collisions=False,
    )
    if planned["status"] == "PASS":
        measurements.prepared_grasp = (runtime.branch, runtime.scene_revision, cid, planned)
    return {**result, **planned}


def take_prepared(runtime, cid):
    """跨动作、跨分支和过期观测均不允许复用。"""
    stored = runtime.measurements.prepared_grasp
    if stored is None or stored[:3] != (runtime.branch, runtime.scene_revision, cid):
        return None
    runtime.measurements.prepared_grasp = None
    runtime.measurements.for_planning(cid)
    return stored[3]
