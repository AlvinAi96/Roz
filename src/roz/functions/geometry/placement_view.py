"""当容器边缘被持物遮挡时，短移到能区分两个投影的位置。"""

from roz.functions.evidence.manipulation_evidence import pose_from_sample
from roz.tools.perception.common.measurement import read_points


def camera_offsets(runtime, held, destination, observed, frame_id):
    """由当前相机标定及可见点决定补拍方向，远移交给常规规划。"""
    import numpy as np

    frame = runtime.measurements.current(frame_id)
    if frame is None:
        return []
    calibration = frame["metadata"]["calibration"]
    transform = np.asarray(calibration["T_base_from_camera"])
    projected = []
    for item in (held, destination):
        center = np.median(read_points(runtime, item), axis=0)
        optical = (center - transform[:3, 3]) @ transform[:3, :3]
        if optical[2] <= 0.025:
            return []
        projected.append(optical[:2] / optical[2])
    direction = transform[:2, :2] @ (projected[0] - projected[1])
    length = np.linalg.norm(direction)
    if length <= 0.001:
        # 两个投影重合时，沿画面横向选择两个相反的候选。
        direction = transform[:2, 0]
        length = np.linalg.norm(direction)
        if length <= 0.001:
            return []
        magnitudes = (0.035, -0.035)
    else:
        magnitudes = (0.035, 0.050)
    pose = pose_from_sample(observed)
    return [
        {
            **pose,
            "position": (
                np.asarray(pose["position"]) + np.r_[direction / length * size, 0.0]
            ).tolist(),
        }
        for size in magnitudes
    ]


def adjust_placement_view(state, target_id, held, destination, observed):
    """只补一个实际视点。持物和目标区域均从新图继续核对。"""
    from roz.functions.geometry.held_projection import reacquire_held_from_view

    runtime = state.runtime
    obs_id = held["obs_id"]
    camera = observed["camera"]
    for pose in camera_offsets(runtime, held, destination, observed, obs_id):
        remaining = state.remaining()
        if remaining < 10:
            break
        adjusted = state.call(
            "placement_view_adjustment",
            "adjust_view",
            target_pose=pose,
            camera=camera,
            held_candidate_id=held["candidate_id"],
            max_steps=min(70, remaining),
        )
        if adjusted["actual_steps"]:
            return reacquire_held_from_view(
                state,
                target_id,
                held["candidate_id"],
                adjusted.get("observation_id"),
                camera,
                held["target"],
            )
    return None
