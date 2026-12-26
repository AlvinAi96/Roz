"""用任务内选取和观测连续性核对实体身份。只使用公开 RGB-D 与夹爪反馈。"""

from roz.functions.evidence.evidence import record, sample


def appearance(pixels):
    """用软分箱颜色直方图减少少量亮度变化和直方图边界的影响。"""
    import numpy as np

    if len(pixels) < 16:
        return None
    bands = np.asarray(pixels, dtype=float)[:, :3] / 255 * 7
    low = bands.astype(int)
    fraction = bands - low
    channels = []
    for i in range(3):
        lo = np.bincount(low[:, i], weights=1 - fraction[:, i], minlength=8)
        hi = np.bincount(np.minimum(low[:, i] + 1, 7), weights=fraction[:, i], minlength=8)
        channels.append((lo + hi) / len(pixels))
    return np.asarray(channels)


def select_target(runtime, candidate_id, instruction_fragment, basis, reference_ids=None):
    """记录 Agent 对任务语义的选择，以及来自同一原图的可见依据。"""
    measurements = runtime.measurements
    instruction = runtime.meta["instruction"]
    if (
        not isinstance(instruction_fragment, str)
        or not instruction_fragment.strip()
        or instruction_fragment.strip().casefold() not in instruction.casefold()
        or not isinstance(basis, str)
        or not 1 <= len(basis.strip()) <= 500
        or (
            reference_ids is not None
            and (
                not isinstance(reference_ids, list)
                or len(reference_ids) > 12
                or not all(isinstance(ref, str) for ref in reference_ids)
            )
        )
    ):
        raise ValueError("需要任务原句中的片段、选择理由及可选的同帧参照候选")
    result = {"status": "UNKNOWN", "reason": "目标缺失或没有当前可用的三维观测"}
    try:
        item = measurements.for_planning(candidate_id)
    except ValueError:
        return result
    references = [measurements.candidates.get(cid) for cid in (reference_ids or [])]
    if any(ref is None or ref["obs_id"] != item["obs_id"] or ref is item for ref in references):
        return {"status": "UNKNOWN", "reason": "参照物必须来自同张原图且是独立候选"}
    target = sample(runtime, candidate_id, require_unique=False)
    selection = runtime.event(
        "target_selected",
        status="PASS",
        target=target,
        capture_evidence_event=item["capture_evidence_event"],
        instruction_fragment=instruction_fragment.strip(),
        basis=basis.strip(),
        references=[ref["candidate_id"] for ref in references],
        semantic_source="agent_visual_assessment",
    )
    target_id = selection["id"]
    measurements.identities[target_id] = {
        "branch": runtime.branch,
        "samples": {candidate_id: "selected"},
        "events": {},
    }
    return {
        "status": "PASS",
        "reason": "已记录本轮任务的视觉选取依据",
        "target_id": target_id,
        "evidence_event": target_id,
        "semantic_source": selection["semantic_source"],
    }


def _prediction(phase, before, current, maximum_opening, *, short_probe=False):
    """比较静止、随夹爪运动、松开后的三种假设。"""
    import numpy as np

    arm = np.subtract(current["eef"], before["eef"])
    position = np.asarray(before["point"])
    if phase in {"after_lift", "while_held"}:
        if maximum_opening is None or current["opening"] >= maximum_opening - 0.005:
            raise ValueError("没有观察到夹爪闭合")
        if phase == "after_lift":
            rise = current["point"][2] - before["point"][2]
            required_arm, required_object = (0.015, 0.012) if short_probe else (0.025, 0.020)
            if arm[2] < required_arm or rise < required_object:
                raise ValueError("夹爪和物体均需有明显抬升，才能与留在原处的物体区分")
        if "rotation" in before and "rotation" in current:
            local = np.subtract(position, before["eef"]) @ np.asarray(before["rotation"])
            return np.asarray(current["eef"]) + np.asarray(current["rotation"]) @ local, 0.032
        return position + arm, 0.032
    if phase == "after_release":
        if maximum_opening is None or current["opening"] < maximum_opening - 0.005:
            raise ValueError("尚未观察到松爪")
        if current["point"][2] - position[2] > 0.025:
            raise ValueError("松爪后候选显著升高，需复核目标或当前观测")
        # 自由落下时，垂直位移由释放高度和容器底面决定。用平面轨迹和外观核对身份。
        return position, 0.04
    return position, 0.022


def maximum_gripper_opening(runtime):
    """从会话声明的夹爪硬件参数读取最大开度，避免用目标尺寸决定阈值。"""
    import math

    hardware = getattr(runtime.backend, "grasp_prior", None) or {}
    value = hardware.get("maximum_opening_m")
    if type(value) in (int, float) and math.isfinite(value) and value > 0.005:
        return float(value)
    return None


def verified_samples(runtime, target_id, phases):
    """仅使用本分支中达到指定核对阶段的候选。"""
    record = runtime.measurements.identities.get(target_id)
    if (
        record is None
        or record["branch"] != runtime.branch
        or any(
            record["samples"].get(candidate_id) != phase for candidate_id, phase in phases.items()
        )
    ):
        raise ValueError("缺少与该物体和阶段对应的目标核对证据")


def current_held_evidence(runtime, candidate_id):
    """证据可在同一版次跨程序复用。真正运动后必须重新测量并核对。"""
    runtime.measurements.for_planning(candidate_id)
    for identity in runtime.measurements.identities.values():
        if identity["branch"] == runtime.branch and identity["samples"].get(candidate_id) in {
            "after_lift",
            "while_held",
        }:
            return identity["events"][candidate_id]
    raise ValueError("通用持物包络需要当前分支的同一实体随动证据")


def cross_view_overlap(runtime, before, candidate):
    """对不同机位的阴影差异，要求同一静止表面在两个方向均密集重合。"""
    from scipy.spatial import cKDTree

    from roz.tools.perception.common.measurement import read_points

    original = runtime.measurements.candidates[before["candidate_id"]]
    first, second = (read_points(runtime, item) for item in (original, candidate))
    if min(len(first), len(second)) < 64:
        return 0.0
    forward = (cKDTree(first).query(second)[0] <= 0.006).mean()
    reverse = (cKDTree(second).query(first)[0] <= 0.006).mean()
    return float(min(forward, reverse))


def shared_stationary_surface(runtime, reference, candidate):
    """比较绝对坐标下分布足够广的共同表面，容许两视角可见部分不同。"""
    import numpy as np
    from scipy.spatial import cKDTree

    from roz.tools.perception.common.measurement import read_points

    try:
        first, second = read_points(runtime, reference), read_points(runtime, candidate)
    except (KeyError, OSError, ValueError):
        return 0.0
    if min(len(first), len(second)) < 64:
        return 0.0
    first_overlap = cKDTree(second).query(first)[0] <= 0.004
    second_overlap = cKDTree(first).query(second)[0] <= 0.004
    support = float(min(first_overlap.mean(), second_overlap.mean()))
    if support < 0.40:
        return 0.0
    for cloud, overlap in ((first, first_overlap), (second, second_overlap)):
        common = cloud[overlap]
        if len(common) < 32 or np.count_nonzero(np.ptp(common, axis=0) >= 0.015) < 2:
            return 0.0
    return support


def shared_held_surface(runtime, before, after):
    """在夹爪坐标系核对双向可见面，遮挡改变中位点时仍可确认同一实体。"""
    import numpy as np
    from scipy.spatial import cKDTree

    from roz.tools.perception.common.measurement import read_points

    if before["target"] != after["target"] or any(
        "rotation" not in item for item in (before, after)
    ):
        return 0.0
    clouds = [
        (read_points(runtime, runtime.measurements.candidates[item["candidate_id"]]) - item["eef"])
        @ np.asarray(item["rotation"])
        for item in (before, after)
    ]
    if min(map(len, clouds)) < 64:
        return 0.0
    fractions = []
    for cloud, other in (clouds, clouds[::-1]):
        overlaps = cKDTree(other).query(cloud)[0] <= 0.006
        matched = cloud[overlaps]
        if len(matched) < 64 or np.count_nonzero(np.ptp(matched, axis=0) >= 0.02) < 2:
            return 0.0
        fractions.append(float(overlaps.mean()))
    return min(fractions)


def verify_target(runtime, target_id, reference_id, candidate_id, phase):
    """比对所选实体的公有证据，比较同次查询中的其他候选。"""
    import numpy as np

    transitions = {
        "before_grasp": {"selected", "before_grasp"},
        "after_lift": {"before_grasp"},
        "while_held": {"after_lift", "while_held"},
        "after_release": {"after_lift", "while_held", "after_release"},
    }
    result = dict(
        status="UNKNOWN",
        reason="尚未核对目标连续性",
        phase=phase,
        task_target_identity="UNKNOWN",
        target_id=target_id,
        semantic_source="agent_visual_assessment",
        observations=[],
    )
    if phase not in transitions:
        raise ValueError("未知的目标核对阶段")
    try:
        measurements = runtime.measurements
        identity = measurements.identities.get(target_id)
        if not identity or identity["branch"] != runtime.branch:
            raise ValueError("缺少当前分支的目标选取记录")
        if identity["samples"].get(reference_id) not in transitions[phase]:
            raise ValueError("缺少上一阶段通过的同一目标观测")
        before = sample(runtime, reference_id, require_unique=False)
        current = sample(runtime, candidate_id, require_unique=False)
        result["observations"] = [before, current]
        item = measurements.for_planning(candidate_id)
        if current["step"] < before["step"] or (
            current["step"] == before["step"]
            and (
                phase in {"after_lift", "after_release"}
                or (phase == "while_held" and current["obs_id"] == before["obs_id"])
            )
        ):
            raise ValueError("需要当前阶段新取的观测")
        if phase == "while_held" and abs(current["opening"] - before["opening"]) > 0.006:
            raise ValueError("两次持物开度不一致")
        maximum = maximum_gripper_opening(runtime) if phase != "before_grasp" else None
        from roz.tools.verification.common.grasp_check import visual_probe_present

        short_probe = phase == "after_lift" and visual_probe_present(
            runtime, reference_id, candidate_id
        )
        predicted, tolerance = _prediction(phase, before, current, maximum, short_probe=short_probe)
        reference = measurements.appearances[reference_id]
        if reference is None:
            raise ValueError("先前观测缺少足够的外观像素")

        def compare(other):
            color = measurements.appearances.get(other["candidate_id"])
            if color is None or other["visible_reference"] is None:
                return None
            displacement = np.subtract(other["visible_reference"], predicted)
            distance = np.linalg.norm(
                displacement[:2] if phase == "after_release" else displacement
            )
            difference = np.abs(reference - color).sum() / 6
            report = {
                "candidate_id": other["candidate_id"],
                "distance_m": float(distance),
                "appearance_distance": float(difference),
                "height_change_m": float(displacement[2]),
            }
            if (
                phase == "before_grasp"
                and before["camera"] != current["camera"]
                and distance <= tolerance
                and 0.38 < difference <= 0.45
            ):
                report["cross_view_overlap"] = cross_view_overlap(runtime, before, other)
            if (
                phase == "before_grasp"
                and before["camera"] == current["camera"]
                and difference <= 0.25
                and np.linalg.norm(displacement[:2]) <= tolerance
                and distance > tolerance
            ):
                report["shared_stationary_surface"] = shared_stationary_surface(
                    runtime, measurements.candidates[reference_id], other
                )
            if phase == "while_held" and difference <= 0.38 and distance > tolerance:
                report["shared_held_surface"] = shared_held_surface(
                    runtime, before, sample(runtime, other["candidate_id"], require_unique=False)
                )
            return report

        observed = compare(item)
        if observed is None:
            raise ValueError("当前候选缺少可比较的外观或深度")
        group = item.get("measurement_group")
        peers = (
            other
            for other in measurements.candidates.values()
            if other is not item and group and other.get("measurement_group") == group
        )
        alternatives = [compare(other) for other in peers]
        preexisting = []
        anchor_group = measurements.candidates[reference_id].get("measurement_group")
        if phase == "after_release" and anchor_group:
            for other in measurements.candidates.values():
                if (
                    other["candidate_id"] == reference_id
                    or other.get("measurement_group") != anchor_group
                    or other["visible_reference"] is None
                    or np.linalg.norm(np.subtract(current["point"], other["visible_reference"]))
                    > 0.025
                ):
                    continue
                old_color = measurements.appearances.get(other["candidate_id"])
                if old_color is None or np.abs(old_color - reference).sum() / 6 <= 0.38:
                    preexisting.append(other["candidate_id"])
        result.update(
            candidate=observed,
            alternatives=alternatives,
            preexisting_at_landing=preexisting,
            distance_mode="horizontal" if phase == "after_release" else "spatial",
            position_tolerance_m=tolerance,
            appearance_tolerance=0.38,
        )
        if (
            phase in {"after_lift", "while_held"}
            and np.linalg.norm(np.subtract(current["point"], current["eef"])) > 0.11
        ):
            result.update(status="FAIL", reason="候选表面远离闭合夹爪")
        elif (
            phase == "before_grasp"
            and observed["appearance_distance"] <= 0.38
            and observed["distance_m"] > tolerance
            and observed.get("shared_stationary_surface", 0) == 0
            and np.linalg.norm(predicted[:2] - np.asarray(current["point"][:2])) <= tolerance
        ):
            result["reason"] = "平面位置相符但可见高度变化，需检查物体是否已停稳或补取共享表面"
        elif (
            observed["distance_m"] > tolerance
            and not observed.get("shared_stationary_surface")
            and observed.get("shared_held_surface", 0) < 0.50
        ) or (
            observed["appearance_distance"] > 0.38 and observed.get("cross_view_overlap", 0) < 0.80
        ):
            result.update(status="FAIL", reason="候选外观或位置与本轮选定实体不符")
        elif preexisting:
            result["reason"] = "释放前的同类候选已在落点附近，无法仅凭当前观测排除混淆"
        elif any(
            other is None
            or (
                (
                    other["distance_m"] <= tolerance
                    or other.get("shared_stationary_surface", 0) >= 0.40
                    or other.get("shared_held_surface", 0) >= 0.50
                )
                and (
                    other["appearance_distance"] <= 0.38
                    or other.get("cross_view_overlap", 0) >= 0.80
                )
                and (phase != "after_release" or other["height_change_m"] <= 0.025)
            )
            for other in alternatives
        ):
            result["reason"] = "同一观测中存在无法排除的其他候选"
        else:
            result.update(status="PASS", reason="当前可见证据与本轮选定实体连续一致")
    except (KeyError, TypeError, ValueError, IndexError, OSError) as exc:
        result["reason"] = str(exc) if isinstance(exc, ValueError) else "缺少完整观测证据"
    result.update(task_target_identity=result["status"], scope="Agent 语义选择与宿主观测连续性复核")
    result = record(runtime, "target_identity", result)
    if result["status"] == "PASS":
        identity["samples"][candidate_id] = phase
        identity["events"][candidate_id] = result["evidence_event"]
    return result
