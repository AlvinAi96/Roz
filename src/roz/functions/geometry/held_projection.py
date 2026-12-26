"""从实际抬升或持物证据，在新图上重新分割同一夹持物体。"""

import uuid

from roz.functions.geometry.destination_reprojection import reproject_mask
from roz.functions.evidence.evidence import end_effector_in_base, sample
from roz.tools.perception.common.measurement import read_points, visible_points
from roz.functions.geometry.view_projection import project_target_box


def measure_held_projection(runtime, reference_id, obs_id):
    """旧点云只提供框，候选必须由当前像素、深度和共享表面支持。"""
    import numpy as np
    from scipy.spatial import cKDTree

    measurements = runtime.measurements
    query = getattr(getattr(measurements, "segmenter", None), "segment_box", None)
    if not callable(query):
        return None
    frame = measurements.current(obs_id)
    if frame is None or frame["depth"] is None:
        return None
    old = sample(runtime, reference_id, require_unique=False)
    position, rotation = end_effector_in_base(frame["metadata"])
    if old.get("rotation") is None or rotation is None:
        return None
    prior = read_points(runtime, measurements.candidates[reference_id])
    local = (prior - old["eef"]) @ np.asarray(old["rotation"])
    current = local @ rotation.T + position
    calib = frame["metadata"]["calibration"]
    box = project_target_box(current, calib)
    if box is None:
        return None
    supported_pixels = reproject_mask(current, frame)
    if supported_pixels.sum() < 48:
        return None
    try:
        masks, source = query(frame["rgb"], old["target"], box)
    except (OSError, RuntimeError, ValueError):
        return None
    expected = cKDTree(current)
    supported = []
    for mask, score in masks:
        if (mask & supported_pixels).sum() < 48:
            continue
        quality, cloud = visible_points(mask, frame["depth"], calib)
        if not quality["usable_3d"]:
            continue
        forward = (expected.query(cloud)[0] <= 0.006).mean()
        reverse = (cKDTree(cloud).query(current)[0] <= 0.006).mean()
        if min(forward, reverse) >= 0.50:
            supported.append((mask, score, float(min(forward, reverse))))
    if len(supported) != 1:
        return None
    mask, score, overlap = supported[0]
    item = measurements.save(frame, mask, score, source, old["target"], 1)
    item["measurement_group"] = uuid.uuid4().hex
    result = dict(status="PASS", candidates=[item], obs_id=obs_id, overlap=overlap)
    event = runtime.event(
        "held_projection",
        reference_id=reference_id,
        observation_id=obs_id,
        candidate_id=item["candidate_id"],
        overlap=overlap,
        box=box,
    )
    result["evidence_event"] = event["id"]
    return result


def reacquire_held_from_view(state, target_id, reference_id, obs_id, camera, target):
    """有刚完成的补拍时先查该图，保留替代机位及语义核对。"""
    projected = measure_held_projection(state.runtime, reference_id, obs_id)
    if projected is not None:
        confirmed = state.match_candidates(target_id, reference_id, "while_held", projected)
        if confirmed["status"] == "PASS":
            return confirmed
    return state.match(
        target_id,
        reference_id,
        "while_held",
        camera,
        target,
        alternate_view=True,
        prompt_fallback=True,
    )
