"""比较闭爪后、抬升后和可选的第三次观测。只根据可见表面与夹爪运动估计结果。"""

from functools import partial

from roz.functions.evidence.evidence import record, sample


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
            classify(
                before, lifted, tracked_opening=tracked_opening, contact_points=contact_points
            )["status"]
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
        (
            all(0.012 < x["opening"] < 0.075 for x in (before, after))
            and abs(before["opening"] - after["opening"]) <= 0.006
        )
        if tracked_opening is None
        else after["opening"] < tracked_opening - 0.005
    )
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

    from roz.tools.perception.common.measurement import read_points
    from roz.functions.geometry.surface_payload import near_fingers

    if "rotation" not in observation:
        return 0
    candidate = runtime.measurements.candidates[observation["candidate_id"]]
    points = read_points(runtime, candidate)
    local = (points - observation["eef"]) @ np.asarray(observation["rotation"])
    return int(near_fingers(local, observation["opening"]).sum())


def short_lift_surface(runtime, before, after, result, *, visual_probe=False):
    """短试抬用两帧实测表面证明随动，并核对低处表面确实抬高。"""
    import numpy as np
    from scipy.spatial import cKDTree

    from roz.tools.perception.common.measurement import read_points
    from roz.functions.geometry.surface_payload import near_fingers

    min_arm, min_object, min_lower, min_overlap = (
        (0.015, 0.012, 0.012, 0.90) if visual_probe else (0.024, 0.020, 0.018, 0.80)
    )
    if (
        not min_arm <= result["eef_rise_m"] < 0.04
        or result["object_rise_m"] < min_object
        or result["relative_error_m"] > 0.008
        or min(before["opening"], after["opening"]) < 0.008
        or abs(before["opening"] - after["opening"]) > 0.003
        or "rotation" not in before
        or "rotation" not in after
    ):
        return None
    old_item, new_item = (
        runtime.measurements.candidates[s["candidate_id"]] for s in (before, after)
    )
    old, new = (read_points(runtime, item) for item in (old_item, new_item))
    if min(len(old), len(new)) < 64:
        return None
    height = float(np.quantile(new[:, 2], 0.10) - np.quantile(old[:, 2], 0.10))
    a = (old - before["eef"]) @ np.asarray(before["rotation"])
    b = (new - after["eef"]) @ np.asarray(after["rotation"])
    if min(near_fingers(a, before["opening"]).sum(), near_fingers(b, after["opening"]).sum()) < 18:
        return None
    overlap = float(
        min((cKDTree(a).query(b)[0] <= 0.004).mean(), (cKDTree(b).query(a)[0] <= 0.004).mean())
    )
    if height < min_lower or overlap < min_overlap:
        return None
    return {"surface_overlap": overlap, "lower_surface_rise_m": height}


def visual_probe_present(runtime, before_id, after_id):
    """只查询宿主在受限短试抬后留存的同版次复核。"""
    records = getattr(runtime.measurements, "visual_probe_pairs", {})
    return records.get((before_id, after_id)) == (runtime.branch, runtime.scene_revision)


def record_visual_probe(runtime, before_id, after_id):
    """更短的试抬必须见到绝大部分物面同步移动和物体低部抬高。"""
    try:
        before, after = (
            sample(runtime, item, require_unique=False) for item in (before_id, after_id)
        )
        result = classify(before, after)
        proof = short_lift_surface(runtime, before, after, result, visual_probe=True)
    except (KeyError, OSError, ValueError):
        return None
    if proof is None:
        return None
    event = runtime.event(
        "visual_short_lift",
        target_before=before_id,
        target_after=after_id,
        eef_rise_m=result["eef_rise_m"],
        object_rise_m=result["object_rise_m"],
        **proof,
    )
    runtime.measurements.visual_probe_pairs[before_id, after_id] = (
        runtime.branch,
        runtime.scene_revision,
    )
    return event["id"]


def check_grasp(runtime, before_id, after_id, lifted_id=None, target_id=None):
    """可选 lifted_id 指向已抬起的中间帧。遮挡、过期和证据不全一律不能通过。"""
    samples = []
    maximum = None
    try:
        if target_id is not None:
            from roz.tools.perception.common.target_identity import (
                maximum_gripper_opening,
                verified_samples,
            )

            verified_samples(
                runtime,
                target_id,
                {before_id: "before_grasp", (lifted_id or after_id): "after_lift"},
            )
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
            if result["status"] == "UNKNOWN" and samples[1]["opening"] < maximum - 0.005:
                probe = visual_probe_present(runtime, before_id, after_id)
                evidence = short_lift_surface(runtime, *samples, result, visual_probe=probe)
                if evidence is not None:
                    result.update(
                        status="PASS",
                        outcome="lifted",
                        short_lift_evidence=evidence,
                        reason="短试抬前后实测表面一致并随夹爪抬高",
                    )
    except (ValueError, TypeError, KeyError, IndexError, OSError):
        result = dict(
            status="UNKNOWN", outcome="uncertain", reason="目标不可见、观测过期或证据不完整"
        )
    result["observations"] = samples
    result["requested"] = dict(
        before_id=before_id, after_id=after_id, lifted_id=lifted_id, target_id=target_id
    )
    settled = record(runtime, "grasp_check", result)
    if (
        target_id is not None
        and lifted_id is None
        and settled["status"] == "PASS"
        and settled["outcome"] == "lifted"
    ):
        remember_observed_lift(runtime, samples[0], after_id, settled["evidence_event"])
    return settled


def remember_observed_lift(runtime, before, after_id, event_id):
    """单独调用抓取检查时也保留已核对的抬升表面。"""
    import numpy as np

    from roz.tools.perception.common.measurement import read_points
    from roz.functions.geometry.surface_payload import connected_surface, near_fingers

    if "rotation" not in before:
        return
    item = runtime.measurements.candidates[before["candidate_id"]]
    try:
        points = read_points(runtime, item)
        local = (points - before["eef"]) @ np.asarray(before["rotation"])
        near = near_fingers(local, before["opening"])
        if near.sum() < 18 or len(points) < 64 or np.ptp(local, axis=0).max() > 0.35:
            return
        local = connected_surface(local, near)
    except (ValueError, OSError):
        return
    runtime.measurements.verified_lifts[after_id] = {
        "before_obs_id": before["obs_id"],
        "grasp_event": event_id,
        "surface_gripper_m": local.tolist(),
    }
