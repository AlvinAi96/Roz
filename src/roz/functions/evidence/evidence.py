"""抓取和放置共用的同分支观测与判定记录。"""


def record(session, kind, result):
    """后置条件只复用宿主刚计算的结果，拒绝旧阶段或后续动作前的结论。"""
    result = {
        "scope": "根据传入候选的可见表面进行检查",
        "task_target_identity": "NOT_CHECKED",
        **result,
    }
    event = session.event(kind, result=result)
    saved = {
        **result,
        "evidence_event": event["id"],
        "revision": session.scene_revision,
        "branch": session.branch,
    }
    session.measurements.outcomes[kind] = saved
    return saved


def sample(runtime, candidate_id, *, require_unique=True):
    """历史候选只用于比较，不进入规划。末端和可见点统一到基座坐标系。"""
    import numpy as np

    item = runtime.measurements.candidates.get(candidate_id)
    if not item or not item["quality"]["usable_3d"] or (require_unique and item["matches"] != 1):
        raise ValueError("目标缺失、深度不足或同类目标不唯一")
    meta = runtime.measurements.observations.get(item["obs_id"])
    if meta is None or meta["branch"] != runtime.branch:
        raise ValueError("无法核对同一分支的原始观测")
    robot = meta["proprioception"]
    position, rotation = end_effector_in_base(meta)
    left, right = robot["gripper_qpos"]
    if (
        position.shape != (3,)
        or not np.isfinite([*position, left, right, *item["visible_reference"]]).all()
    ):
        raise ValueError("传感器数据无效")
    result = dict(
        obs_id=item["obs_id"],
        candidate_id=candidate_id,
        step=meta["env_step"],
        revision=meta["scene_revision"],
        camera=meta["camera"],
        target=item["target"],
        eef=position.tolist(),
        opening=abs(left - right),
        point=item["visible_reference"],
    )
    if rotation is not None:
        result["rotation"] = rotation.tolist()
    return result


def end_effector_in_base(meta):
    """将同一取图时刻的公开末端位姿转换到基座坐标系。"""
    import numpy as np
    from scipy.spatial.transform import Rotation

    calibration, robot = meta["calibration"], meta["proprioception"]
    optical = np.asarray(calibration["world_rotation"]) @ np.diag([1, -1, -1])
    transform = np.asarray(calibration["T_base_from_camera"])
    base_from_world = transform[:3, :3] @ optical.T
    position = (
        base_from_world @ (np.asarray(robot["eef"]) - calibration["world_position"])
        + transform[:3, 3]
    )
    q = np.asarray(robot.get("eef_quaternion_wxyz", []), dtype=float)
    rotation = None
    if q.shape == (4,) and np.isfinite(q).all() and abs(np.linalg.norm(q) - 1) < 0.001:
        rotation = base_from_world @ Rotation.from_quat(q[[1, 2, 3, 0]]).as_matrix()
    return position, rotation
