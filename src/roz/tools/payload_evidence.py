"""用已确认抬升前后的公开 RGB-D 复核随夹爪移动的罐口边缘。"""

import numpy as np

from roz.tools.perception import unproject


def prior_surface_evidence(points, frame, margin, mask=None):
    """核对投影邻域，全为净空或均与已选目标表面深度一致才通过。"""
    from roz.tools.perception import validate_calibration

    depth = frame["depth"]
    k, axes, camera = validate_calibration(frame["metadata"]["calibration"], depth.shape)
    x, y, minus_z = ((points - camera) @ axes).T
    z = -minus_z
    divisor = np.where(z > 0, z, 1.0)
    u = np.floor(x * k[0, 0] / divisor + k[0, 2]).astype(int)
    v = np.floor(-y * k[1, 1] / divisor + k[1, 2]).astype(int)
    height, width = depth.shape
    ids = np.flatnonzero((z > 0) & (u > 0) & (u < width - 1) & (v > 0) & (v < height - 1))
    free = np.ones(len(ids), dtype=bool)
    selected = np.full(len(ids), mask is not None and mask.shape == depth.shape)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            row, col = v[ids] + dy, u[ids] + dx
            observed = depth[row, col]
            valid = np.isfinite(observed) & (observed > 0) & (observed < 10)
            free &= valid & (observed > z[ids] + margin[ids])
            if selected.any():
                selected &= valid & mask[row, col] & (np.abs(observed - z[ids]) <= margin[ids])
    verified = np.zeros(len(points), dtype=bool)
    verified[ids] = free | selected
    return verified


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


def lift_surface_matches(runtime, lift, world, local, pending, current_support=None):
    """补核抬升前被选中、当前随夹爪出现的局部表面，与已测静态点分开。"""
    from scipy.spatial import cKDTree

    out = np.zeros(len(local), dtype=bool)
    ids = np.flatnonzero(pending)
    if not len(ids):
        return out
    reference = cKDTree(lift["surface_gripper_m"])
    distances = reference.query(local[ids], k=2)[0]
    # 需要两个抬升前的选定表面点共同支持，按两次深度观测的误差合成余量。
    margin = np.minimum(np.hypot(world.uncertainty[ids], 0.006), 0.012)
    supported = (distances[:, 0] <= margin) & (distances[:, 1] <= margin + 0.001)
    if current_support is not None:
        supported |= current_support[ids]
    ids = ids[supported]
    if not len(ids):
        return out
    snapshot = getattr(getattr(runtime, "measurements", None), "lift_static_reference", None)
    if snapshot is not None and snapshot[:2] == (runtime.branch, lift["before_obs_id"]):
        prior = snapshot[2]
    else:
        frame = runtime.sensing.captures.get(lift["before_obs_id"])
        if frame is None or frame["depth"] is None or frame["metadata"]["branch"] != runtime.branch:
            return out
        depth = frame["depth"]
        valid = np.isfinite(depth) & (depth > 0) & (depth < 10)
        points, _ = unproject(depth, valid, frame["metadata"]["calibration"])
        if not len(points):
            return out
        prior = cKDTree(points)
    # 固定障碍继续参与检查。已由编码器和机器人外形确认的历史自身点不作静态证据。
    away = prior.query(world.points[ids])[0]
    out[ids[away > np.maximum(0.012, world.uncertainty[ids])]] = True
    return out
