"""用当前可见的夹持面串起短直线位移，逐段核对是否随动。"""

import math

from roz.contracts import finite_vector
from roz.tools.planning.single.approach import grip_patch, read_current_region
from roz.functions.evidence.manipulation_evidence import Manipulation


def translate_visible(runtime, contact_measurement_event, displacement_world, max_steps=300):
    """位移以世界系米为单位，保持朝向及夹持，任何一步异常均停止。"""
    import numpy as np

    state = Manipulation(runtime, "translate_visible", max_steps, require_segmenter=False)
    displacement = np.asarray(finite_vector(displacement_world, 3))
    distance = float(np.linalg.norm(displacement))
    if not 0.01 <= distance <= 0.25:
        raise ValueError("定向位移长度须在 0.01 至 0.25 米内")
    if not state.enabled:
        return state.result("UNKNOWN", "admission", "需要非特权 RGB-D、关节控制和逆解")
    hardware = runtime.motion._model()
    if hardware is None:
        return state.result("UNKNOWN", "admission", "缺少机械臂运动学模型")
    visual = getattr(runtime, "visual_execution", False)
    try:
        metadata, points = read_current_region(runtime, contact_measurement_event)
        initial_contact = (
            None if visual else grip_patch(runtime, hardware, contact_measurement_event)
        )
        frame = runtime.sensing.captures.get(metadata["capture_id"])
        if frame is None:
            raise ValueError("需要本次夹持面的原始 RGB-D 观察")
        camera = frame["metadata"]["camera"]
        resolution = frame["metadata"]["calibration"]["height"]
    except (OSError, ValueError) as exc:
        return state.result("UNKNOWN", "initial_contact", str(exc))

    start, rotation, _ = hardware.evaluate(hardware.current_q)
    origin = start.copy()
    quaternion = np.empty(4)
    hardware.mj.mju_mat2Quat(quaternion, rotation.ravel())
    direction = displacement / distance
    measured = contact_measurement_event
    matched = 0.0
    count = math.ceil(distance / 0.05)
    for index in range(1, count + 1):
        target = origin + displacement * (index / count)
        if not state.remaining():
            return state.result("UNKNOWN", "translate", "动作预算不足", verified_motion_m=matched)
        planned = state.call(
            "plan",
            "plan_motion",
            straight=True,
            contact_measurement_event=None if visual else measured,
            target_pose=dict(
                frame="world", position=target.tolist(), quaternion_wxyz=quaternion.tolist()
            ),
        )
        if planned["status"] != "PASS":
            return state.stop("plan", planned, verified_motion_m=matched)
        moved = state.move("translate", planned, 1, state.remaining())
        if visual:
            if moved["status"] != "PASS":
                return state.stop("translate", moved, requested_motion_m=distance)
            continue
        stalled = (
            moved["status"] == "UNKNOWN"
            and moved.get("stop_code") == "contact_stalled"
            and moved.get("actual_steps", 0) > 0
            and not moved.get("contacts")
        )
        if moved["status"] != "PASS" and not stalled:
            return state.stop("translate", moved, verified_motion_m=matched)
        # 发生过实际位移的接触停滞可以取证，停止状态仍由跟踪回执决定。
        current = runtime.tool("capture", {"camera": camera, "resolution": resolution})
        captured = runtime.sensing.captures.get(current.get("capture_id"))
        if not captured or captured["depth"] is None:
            return state.result(
                "UNKNOWN", "observe", "缺少移动后的标定深度", verified_motion_m=matched
            )
        hardware = runtime.motion._model()
        if hardware is None:
            return state.result(
                "UNKNOWN", "observe", "无法读取当前夹爪位姿", verified_motion_m=matched
            )
        actual, _, _ = hardware.evaluate(hardware.current_q)
        expected = float((actual - origin) @ direction)
        accepted = track_patch(points, direction, matched, expected, actual, captured)
        if accepted is None:
            return state.result(
                "UNKNOWN", "confirm", "新画面不足以确认接触面随动", verified_motion_m=matched
            )
        position, box, seed, count_matches, static_matches = accepted
        new = state.call(
            "contact_surface",
            "measure_region",
            capture_id=current["capture_id"],
            bbox_xyxy=box,
            seed_xy=seed,
        )
        if new["status"] != "PASS":
            return state.stop("contact_surface", new, verified_motion_m=matched)
        measured = new["evidence_event"]
        try:
            grip = grip_patch(runtime, hardware, measured)
        except (OSError, ValueError) as exc:
            return state.result("UNKNOWN", "confirm", str(exc), verified_motion_m=matched)
        if abs(grip["grip_opening_m"] - initial_contact["grip_opening_m"]) > 0.004:
            return state.result(
                "UNKNOWN", "confirm", "开度变化，须重新核对夹持", verified_motion_m=matched
            )
        matched = position
        state.note(
            "confirmed_motion",
            {
                "status": "PASS",
                "evidence_event": runtime.event(
                    "contact_motion_verified",
                    capture_id=current["capture_id"],
                    measurement_event=measured,
                    translation_m=matched,
                    matched_pixels=count_matches,
                    static_pixels=static_matches,
                )["id"],
            },
        )
        if stalled:
            return state.stop(
                "translate",
                moved,
                verified_motion_m=matched,
                requested_motion_m=distance,
                measurement_event=measured,
            )
    if visual:
        return state.result(
            "PASS",
            "translate",
            "定向动作已完成，部件位移由 Agent 看图判断",
            requested_motion_m=distance,
            contact_motion_status="NOT_CHECKED",
        )
    status = "PASS" if matched >= distance - 0.010 else "UNKNOWN"
    return state.result(
        status,
        "confirm",
        "已核对可见接触面位移",
        verified_motion_m=matched,
        requested_motion_m=distance,
        measurement_event=measured,
    )


def track_patch(points, direction, previous, expected, eef, frame):
    """同一组可见点比较随动与静止，投影结果只作为下一次实际深度测量的种子。"""
    import numpy as np

    from roz.tools.perception.common.perception import validate_calibration

    depth = frame["depth"]
    k, rotation, center = validate_calibration(frame["metadata"]["calibration"], depth.shape)
    camera_points = (points - center) @ rotation
    camera_direction = direction @ rotation

    def project(delta):
        x, y, neg_z = (camera_points + delta * camera_direction).T
        z = -neg_z
        safe = np.where(z > 0.01, z, 1.0)
        u = np.floor(k[0, 0] * x / safe + k[0, 2]).astype(int)
        v = np.floor(k[1, 2] - k[1, 1] * y / safe).astype(int)
        valid = np.flatnonzero(
            (z > 0.01) & (u >= 2) & (v >= 2) & (u < depth.shape[1] - 2) & (v < depth.shape[0] - 2)
        )
        ids = valid[np.abs(depth[v[valid], u[valid]] - z[valid]) <= 0.003]
        _, unique = np.unique(v[ids] * depth.shape[1] + u[ids], return_index=True)
        return ids[unique], u, v

    static, _, _ = project(previous)
    guesses = expected + np.linspace(-0.008, 0.008, 17)
    scored = ((delta, *project(delta)) for delta in guesses)
    delta, ids, cols, rows = max(scored, key=lambda item: (len(item[1]), -abs(item[0] - expected)))
    if delta - previous < 0.004 or len(ids) < max(24, 2 * len(static)):
        return None
    local = points[ids] + delta * direction - eef
    near = ids[np.linalg.norm(local, axis=1) <= 0.039]
    if len(near) < 16:
        return None
    xs, ys = cols[near], rows[near]
    seed_index = np.argmin((xs - xs.mean()) ** 2 + (ys - ys.mean()) ** 2)
    return (
        float(delta),
        [int(xs.min()) - 2, int(ys.min()) - 2, int(xs.max()) + 3, int(ys.max()) + 3],
        [int(xs[seed_index]), int(ys[seed_index])],
        len(ids),
        len(static),
    )
