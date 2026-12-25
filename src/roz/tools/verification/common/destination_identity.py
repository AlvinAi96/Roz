"""用当前和历史公开深度对照同一静止目的地的可见表面。"""

import hashlib
import io


def saved_depth(runtime, metadata):
    """读取缓存帧或用摘要复核本次会话已淘汰的原始深度。"""
    import numpy as np

    frame = runtime.sensing.captures.get(metadata["capture_id"])
    if frame is not None:
        return frame["depth"]
    data = (runtime.records.root / metadata["artifacts"]["depth"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != metadata["sha256"]["depth_m.npy"]:
        raise ValueError("原目的地深度摘要发生变化")
    return np.load(io.BytesIO(data), allow_pickle=False)


def projection_agreement(points, depth, metadata, *, missing_contradiction=1.0):
    """只把完整像素邻域确实为空的观测视为静止假设的反证。"""
    import numpy as np

    calibration = metadata["calibration"]
    transform = np.asarray(calibration["T_base_from_camera"])
    optical = (points - transform[:3, 3]) @ transform[:3, :3]
    axial = optical[:, 2]
    uv = optical @ np.asarray(calibration["intrinsics"]).T
    columns, rows = np.floor(uv[:, :2] / np.maximum(axial[:, None], 1e-6)).astype(int).T
    height, width = depth.shape
    ids = np.flatnonzero(
        (axial > 0) & (columns > 0) & (columns < width - 1) & (rows > 0) & (rows < height - 1)
    )
    blocks = depth[
        rows[ids, None, None] + np.arange(-1, 2)[:, None],
        columns[ids, None, None] + np.arange(-1, 2),
    ]
    valid = np.isfinite(blocks) & (blocks > 0) & (blocks < 10)
    delta = blocks - axial[ids, None, None]
    noise = metadata.get("depth_noise", {})
    error = 3 * noise.get("sigma_m", 0) + noise.get("quantization_m", 0) / 2
    explains = np.zeros(len(points), dtype=bool)
    explains[ids] = (valid & (np.abs(delta) <= 0.004 + error)).sum(axis=(1, 2)) >= 6
    free = (valid & (delta > 0.009 + error)).all(axis=(1, 2))
    return explains, float(free.mean()) if len(ids) else missing_contradiction


def compare_stationary_views(runtime, anchor, candidate, first, second):
    """核对实体两侧的共同表面，允许遮挡和截断，保留与明显净空矛盾的反证。"""
    import numpy as np
    from scipy.spatial import cKDTree

    observations = runtime.measurements.observations
    left, right = observations[anchor["obs_id"]], observations[candidate["obs_id"]]
    old_calibration = left.get("calibration_sha256")
    new_calibration = right.get("calibration_sha256")
    if (
        not old_calibration
        or not new_calibration
        or old_calibration == new_calibration
        or left["branch"] != runtime.branch
        or right["branch"] != runtime.branch
        or right["scene_revision"] != runtime.scene_revision
        or right["scene_revision"] < left["scene_revision"]
        or min(len(first), len(second)) < 64
    ):
        return None
    try:
        previous_depth, current_depth = (saved_depth(runtime, view) for view in (left, right))
    except (KeyError, OSError, ValueError):
        return None
    if previous_depth is None or current_depth is None:
        return None
    shared_counts = []
    free_fractions = []
    for source, target, other_depth, other in (
        (first, second, current_depth, right),
        (second, first, previous_depth, left),
    ):
        aligned_rays, contradicted = projection_agreement(source, other_depth, other)
        if contradicted > 0.01:
            return None
        nearest = cKDTree(target).query(source, k=3)[0][:, -1] <= 0.004
        shared = source[nearest & aligned_rays]
        if len(shared) < 0.10 * len(source):
            return None
        # 证据须横跨物体表面，不能只靠挨在一起的一小段边框。
        if np.sort(np.ptp(shared, axis=0))[-2] < 0.025:
            return None
        cells = len(np.unique(np.floor(shared / 0.005), axis=0))
        if cells < 40:
            return None
        shared_counts.append(cells)
        free_fractions.append(contradicted)
    return {"shared_cells": shared_counts, "contradicted_fractions": free_fractions}
