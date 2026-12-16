"""比较闭爪后、抬升后和可选的第三次观测。只根据可见表面与夹爪运动估计结果。"""

from functools import partial

from roz.tools.evidence import record, sample


def classify(before, after, lifted=None, *, tracked_opening=None, contact_points=None):
    """要求明显抬升和目标随动。仅当已验证过抬升时，才允许报告掉落。"""
    import numpy as np

    if (
        before["revision"] >= after["revision"]
        or before["step"] >= after["step"]
        or (tracked_opening is None and any(before[k] != after[k] for k in ("camera", "target")))
    ):
        raise ValueError("需要同相机、同目标且按时间先后排列的测量")
    if lifted is not None:
        if (
            classify(before, lifted, tracked_opening=tracked_opening, contact_points=contact_points)["status"]
            != "PASS"
            or lifted["step"] >= after["step"]
        ):
            raise ValueError("缺少先前抓取成功的观测证据")
    movement = np.subtract(after["point"], before["point"])
    arm = np.subtract(after["eef"], before["eef"])
    error = float(np.linalg.norm(movement - arm))
    result = dict(
        status="UNKNOWN",
        outcome="uncertain",
        reason="未能确认抬升和持续夹持",
        object_rise_m=float(movement[2]),
        eef_rise_m=float(arm[2]),
        relative_error_m=error,
    )
    if lifted is not None:
        separation = np.subtract(after["point"], after["eef"]) - np.subtract(
            lifted["point"], lifted["eef"]
        )
        if (
            separation[2] < -0.04
            and after["point"][2] < lifted["point"][2] - 0.03
            and after["opening"] < 0.012
        ):
            result.update(
                status="FAIL",
                outcome="dropped",
                reason="已验证抬升，随后目标相对夹爪下落且指间闭空",
            )
            return result
    held = (
        all(0.012 < x["opening"] < 0.075 for x in (before, after))
        and abs(before["opening"] - after["opening"]) <= 0.006
    ) if tracked_opening is None else after["opening"] < tracked_opening - 0.005
    following = arm[2] >= 0.04 and movement[2] >= 0.03 and error <= 0.025 and held
    nearby = all(np.linalg.norm(np.subtract(x["point"], x["eef"])) <= 0.07 for x in (before, after))
    if (
        following
        and not nearby
        and contact_points is not None
        and abs(before["opening"] - after["opening"]) <= 0.006
    ):
        # 抓宽物体边缘时，物体中位点可离夹爪较远。直接核对两帧指间的同一候选表面。
        counts = [contact_points(observation) for observation in (before, after)]
        nearby = min(counts) >= 18
        result["near_finger_points"] = counts
    if following and nearby:
        result.update(status="PASS", outcome="lifted", reason="目标可见表面随夹爪抬升且开度稳定")
    elif (
        lifted is None
        and arm[2] >= 0.04
        and np.linalg.norm(movement) <= 0.012
        and after["opening"] < 0.012
    ):
        result.update(status="FAIL", outcome="empty", reason="夹爪闭空且已抬升，目标留在原处")
    return result


def contact_samples(runtime, observation):
    """从已验证身份的原始测量计算夹爪局部坐标中的近指实测点。"""
    import numpy as np

    from roz.tools.measurement import read_points
    from roz.tools.surface_payload import near_fingers

    if "rotation" not in observation:
        return 0
    candidate = runtime.measurements.candidates[observation["candidate_id"]]
    points = read_points(runtime, candidate)
    local = (points - observation["eef"]) @ np.asarray(observation["rotation"])
    return int(near_fingers(local, observation["opening"]).sum())


def check_grasp(runtime, before_id, after_id, lifted_id=None, target_id=None):
    """可选 lifted_id 指向已抬起的中间帧。遮挡、过期和证据不全一律不能通过。"""
    samples = []
    maximum = None
    try:
        if target_id is not None:
            from roz.tools.target_identity import maximum_gripper_opening, verified_samples

            verified_samples(runtime, target_id, {before_id: "before_grasp", (lifted_id or after_id): "after_lift"})
            maximum = maximum_gripper_opening(runtime)
            if maximum is None:
                raise ValueError("没有声明足够的夹爪开度标定")
        for cid in (before_id, after_id) if lifted_id is None else (before_id, after_id, lifted_id):
            samples.append(sample(runtime, cid, require_unique=target_id is None))
        if samples[1]["revision"] != runtime.scene_revision:
            raise ValueError("末次观测已过期")
        measure_contact = None if target_id is None else partial(contact_samples, runtime)
        result = classify(*samples, tracked_opening=maximum, contact_points=measure_contact)
        if target_id is not None and lifted_id is None:
            result.update(task_target_identity="PASS", target_id=target_id)
    except (ValueError, TypeError, KeyError, IndexError, OSError):
        result = dict(
            status="UNKNOWN", outcome="uncertain", reason="目标不可见、观测过期或证据不完整"
        )
    result["observations"] = samples
    result["requested"] = dict(before_id=before_id, after_id=after_id, lifted_id=lifted_id, target_id=target_id)
    return record(runtime, "grasp_check", result)
