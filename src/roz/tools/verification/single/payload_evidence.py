"""用已确认抬升前后的公开 RGB-D 复核随夹爪移动的罐口边缘。"""

import numpy as np

from roz.tools.perception.common.perception import unproject


def prior_surface_evidence(points, frame, margin, mask=None):
    """核对投影邻域，全为净空或均与已选目标表面深度一致才通过。"""
    from roz.tools.perception.common.perception import validate_calibration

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
        encoders = frame["metadata"].get("proprioception", {}).get("robot_encoders")
        if encoders:
            # 以历史帧同步的公开编码器过滤历史自身点。当前机械臂姿态保持独立。
            from roz.tools.planning.common.scene import SensorScene

            hardware = runtime.motion._model()
            if hardware is None:
                return out
            try:
                hardware.read_encoders(encoders)
                points = SensorScene((frame,), hardware=hardware).points
            except ValueError:
                return out
        else:
            depth = frame["depth"]
            valid = np.isfinite(depth) & (depth > 0) & (depth < 10)
            points, _ = unproject(depth, valid, frame["metadata"]["calibration"])
        if not len(points):
            return out
        prior = cKDTree(points)
        runtime.measurements.lift_static_reference = (runtime.branch, lift["before_obs_id"], prior)
    # 固定障碍继续参与检查。已由编码器和机器人外形确认的历史自身点不作静态证据。
    away = prior.query(world.points[ids])[0]
    out[ids[away > np.maximum(0.012, world.uncertainty[ids])]] = True
    return out


class CarrySurfaceHistory:
    """本段移动的两帧局部点云，两次测量须同时支持随动与静态净空。"""

    def __init__(self):
        self.previous = None

    def corroborate(self, lift, world, local, nearby, position):
        from scipy.spatial import cKDTree

        ids = np.flatnonzero(nearby)
        reference = cKDTree(lift["surface_gripper_m"])
        error = world.uncertainty[ids]
        margin = np.minimum(error + 0.003, 0.012)
        distances = reference.query(local[ids], k=2)[0]
        ids = ids[(distances <= margin[:, None]).all(axis=1)]
        confirmed = np.zeros(len(local), dtype=bool)
        previous = self.previous
        if previous is not None and np.linalg.norm(position - previous[0]) >= 0.025:
            _, local_tree, static_tree = previous
            local_gap = local_tree.query(local[ids], k=2)[0]
            static_gap = static_tree.query(world.points[ids])[0]
            found = (local_gap[:, 0] <= 0.005) & (local_gap[:, 1] <= 0.007)
            confirmed[ids[found & (static_gap > np.maximum(0.012, world.uncertainty[ids]))]] = True
        if len(ids) >= 16 and (previous is None or np.linalg.norm(position - previous[0]) >= 0.025):
            self.previous = position.copy(), cKDTree(local[ids]), cKDTree(world.points)
        return confirmed


def trial_mask_matches(runtime, profile, model, points):
    """试抬起点的边缘点须与闭爪后以及下降前两个已匹配视角的掩码共同吻合。"""
    from scipy.spatial import cKDTree

    from roz.tools.perception.common.measurement import read_points

    selected = runtime.measurements.candidates[profile["candidate_id"]]
    if not any(view[4] == selected["obs_id"] for view in model.scene.views):
        return np.zeros(len(points), dtype=bool)
    hardware = model.hardware
    rotation = hardware.data.xmat[1].reshape(3, 3)
    base_points = (points - hardware.data.xpos[1]) @ rotation
    limits = (
        (profile["candidate_id"], 0.002),
        (profile["pre_contact_candidate_id"], 0.003),
        (profile["pre_contact_supporting_id"], 0.003),
    )
    supported = np.ones(len(points), dtype=bool)
    for candidate_id, limit in limits:
        item = runtime.measurements.candidates[candidate_id]
        measured = read_points(runtime, item)
        supported &= cKDTree(measured).query(base_points)[0] <= limit
    return supported


def moved_trial_surface(runtime, motion, world, local, pending, scene=None):
    """移动后新增的点须同时吻合原持物表面并落在旧相机看过的净空。"""
    from scipy.spatial import cKDTree

    from roz.tools.perception.common.perception import validate_calibration

    result = np.zeros(len(local), dtype=bool)
    ids = np.flatnonzero(pending)
    frame = runtime.sensing.captures.get(motion["before_obs_id"])
    if not len(ids) or frame is None or frame["depth"] is None:
        return result
    if frame["metadata"]["branch"] != runtime.branch:
        return result
    distance = cKDTree(motion["surface_gripper_m"]).query(local[ids], k=2)[0]
    ids = ids[(distance[:, 0] <= 0.003) & (distance[:, 1] <= 0.004)]
    depth = frame["depth"]
    intrinsics, rotation, camera = validate_calibration(
        frame["metadata"]["calibration"], depth.shape
    )
    x, y, neg_z = ((world.points[ids] - camera) @ rotation).T
    front = neg_z < -1e-6
    z = -neg_z[front]
    ids = ids[front]
    cols = np.floor(x[front] * intrinsics[0, 0] / z + intrinsics[0, 2]).astype(int)
    rows = np.floor(-y[front] * intrinsics[1, 1] / z + intrinsics[1, 2]).astype(int)
    inside = (rows > 0) & (rows < depth.shape[0] - 1) & (cols > 0) & (cols < depth.shape[1] - 1)
    ids, rows, cols, z = ids[inside], rows[inside], cols[inside], z[inside]
    margin = np.maximum(0.015, 2 * world.uncertainty[ids])
    if scene is not None:
        noise = frame["metadata"].get("depth_noise", {})
        old_noise = 3 * float(noise.get("sigma_m", 0)) + float(noise.get("quantization_m", 0)) / 2
        for (name, rows_in_world), view in zip(scene.camera_slices, scene.views, strict=True):
            new_depth, new_intrinsics, new_rotation, new_camera, _, new_error = view
            if (
                name == frame["metadata"]["camera"]
                and new_depth.shape == depth.shape
                and np.allclose(new_intrinsics, intrinsics, atol=1e-8, rtol=0)
                and np.allclose(new_rotation, rotation, atol=1e-7, rtol=0)
                and np.allclose(new_camera, camera, atol=1e-6, rtol=0)
            ):
                # 同一标定和像素的轴向深度可直接比较，不重复叠加空间投影误差。
                same_ray = (ids >= rows_in_world.start) & (ids < rows_in_world.stop)
                margin[same_ray] = max(0.009, old_noise + float(new_error))
    patches = depth[
        rows[:, None, None] + np.arange(-1, 2)[:, None], cols[:, None, None] + np.arange(-1, 2)
    ]
    free = np.isfinite(patches) & (patches < 10) & (patches > (z + margin)[:, None, None])
    result[ids[free[:, 1, 1] & (free.sum(axis=(1, 2)) >= 6)]] = True
    return result


def original_mask_matches(runtime, profile, model, world_points):
    """仅归属本次测量中与选定掩码实测点精确重合的占用点。"""
    from scipy.spatial import cKDTree

    from roz.tools.perception.common.measurement import read_points

    item = runtime.measurements.candidates[profile["candidate_id"]]
    result = np.zeros(len(world_points), dtype=bool)
    if not any(view[4] == item["obs_id"] for view in model.scene.views):
        return result
    hardware = model.hardware
    measured = read_points(runtime, item)
    points = measured @ hardware.data.xmat[1].reshape(3, 3).T + hardware.data.xpos[1]
    if len(points):
        result = cKDTree(points).query(world_points)[0] <= 0.000001
    return result


def trial_closing_surface(runtime, profile, model, points, position):
    """用闭爪前后同一目标的实测面和当前副机位确认采样边缘。"""
    from scipy.spatial import cKDTree

    from roz.tools.verification.common.destination_identity import projection_agreement
    from roz.tools.perception.common.measurement import read_points

    ids = profile.get("pre_contact_candidate_id"), profile.get("candidate_id")
    origin = profile.get("trial_origin")
    if not all(ids) or not origin or np.linalg.norm(position - origin["position"]) > 0.003:
        return np.zeros(len(points), dtype=bool)
    measures = runtime.measurements
    old, closed = (measures.candidates.get(item) for item in ids)
    if old is None or closed is None:
        return np.zeros(len(points), dtype=bool)
    frames = runtime.sensing.captures
    latest = frames.get(closed["obs_id"])
    scene_ids = {view[4] for view in model.scene.views}
    if latest is None or closed["obs_id"] not in scene_ids:
        return np.zeros(len(points), dtype=bool)
    camera = latest["metadata"]["camera"]
    hardware = model.hardware
    axes = hardware.data.xmat[1].reshape(3, 3)
    base_points = (points - hardware.data.xpos[1]) @ axes
    supported = np.ones(len(points), dtype=bool)
    for item in (old, closed):
        cloud = read_points(runtime, item)
        if len(cloud) < 32:
            return np.zeros(len(points), dtype=bool)
        supported &= (cKDTree(cloud).query(base_points, k=2)[0] <= 0.0035).all(axis=1)
    proven = np.zeros(len(points), dtype=bool)
    for other_id in scene_ids:
        other = frames.get(other_id)
        if other is None or other["depth"] is None or other["metadata"]["camera"] == camera:
            continue
        agrees, _ = projection_agreement(base_points, other["depth"], other["metadata"])
        proven |= agrees
    return supported & proven
