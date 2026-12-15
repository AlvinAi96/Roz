"""用已确认抬升前后的公开 RGB-D 复核随夹爪移动的罐口边缘。"""

import numpy as np

from roz.tools.perception import unproject


def rim_evidence(runtime, item, profile):
    """仅对本分支、本版次中刚核对过抬升的同一候选保留抬升前局部点。"""
    check = runtime.measurements.outcomes.get("grasp_check", {})
    if (
        check.get("status") != "PASS"
        or check.get("outcome") != "lifted"
        or check.get("branch") != runtime.branch
        or check.get("revision") != runtime.scene_revision
        or check["requested"]["after_id"] != item["candidate_id"]
    ):
        return None
    before, after = check["observations"][:2]
    # 固定障碍没有随末端移动。只有两次观测确有明显位移时才做局部坐标匹配。
    if np.linalg.norm(np.subtract(after["eef"], before["eef"])) < 0.04:
        return None
    old = runtime.measurements.candidates.get(before["candidate_id"])
    frame = runtime.sensing.captures.get(before["obs_id"])
    if old is None or frame is None or frame["depth"] is None:
        return None
    meta = frame["metadata"]
    pose = meta["proprioception"]
    if meta["branch"] != runtime.branch or "eef_quaternion_wxyz" not in pose:
        return None

    from scipy.spatial.transform import Rotation

    q = np.asarray(pose["eef_quaternion_wxyz"], dtype=float)
    if q.shape != (4,) or not np.isfinite(q).all() or abs(np.linalg.norm(q) - 1) > 0.001:
        return None
    rotation = Rotation.from_quat(q[[1, 2, 3, 0]]).as_matrix()
    depth = frame["depth"]
    height, width = depth.shape
    x0, y0, x1, y1 = old["bbox_xyxy"]
    region = np.zeros(depth.shape, dtype=bool)
    region[max(0, y0 - 3) : min(height, y1 + 3), max(0, x0 - 3) : min(width, x1 + 3)] = True
    region &= np.isfinite(depth) & (depth > 0) & (depth < 10)
    points, _ = unproject(depth, region, meta["calibration"])
    local = (points - pose["eef"]) @ rotation
    radial = np.linalg.norm(local[:, :2], axis=1)
    half_opening = profile["opening_m"] / 2
    rim = local[
        (np.abs(local[:, 2] - profile["top_m"]) <= 0.004)
        & (radial >= half_opening + 0.001)
        & (radial <= half_opening + 0.0075)
    ]
    if len(rim) < 2:
        return None
    return {
        "grasp_event": check["evidence_event"],
        "before_obs_id": before["obs_id"],
        "after_obs_id": after["obs_id"],
        "camera": meta["camera"],
        "resolution": height if height == width else None,
        "points_gripper_m": rim.tolist(),
    }
